import hashlib
import ipaddress
import json
import re
import time

from app.site_config import (
    HostPolicy,
    POLICY_LIMITED,
    POLICY_MANAGED,
    POLICY_READONLY,
    SiteHost,
)


MANAGED_APP_HOST_SCHEMA_VERSION = 1
DEFAULT_STORAGE_ROOT = "/srv/pcc/apps"
SUPPORTED_RESOURCE_TYPES = frozenset({"lxc", "qemu"})
SUPPORTED_ARCHITECTURES = frozenset({"amd64", "x86_64", "arm64", "aarch64"})
SUPPORTED_GUEST_SYSTEMS = frozenset({"debian", "ubuntu"})
MIN_FREE_BYTES = 10 * 1024 ** 3
RESOLUTION_AUTOMATIC = "automatic"
RESOLUTION_MANUAL = "manual"
RESOLUTION_BLOCKER = "blocker"
RESOLUTION_READY = "ready"

_INTERNAL_INTERFACE_NAME = re.compile(
    r"^(?:docker\d*|br-[0-9a-f]+|veth.*|virbr\d*|cni\d*|flannel.*|"
    r"cali.*|tunl\d*|kube-ipvs\d*|podman\d*|lxcbr\d*)$",
    re.IGNORECASE,
)


class ManagedAppHostError(RuntimeError):
    pass


class HostPolicyDeniedError(ManagedAppHostError):
    pass


class PreparationBlockedError(ManagedAppHostError):
    pass


class ConfirmationRequiredError(ManagedAppHostError):
    pass


def resource_identity(resource):
    node = str(resource.get("node") or "").strip()
    resource_type = str(resource.get("type") or "").strip().lower()
    vmid = int(resource.get("vmid"))
    if not node or resource_type not in SUPPORTED_RESOURCE_TYPES:
        raise ValueError("Invalid Proxmox resource identity.")
    return f"proxmox:{node}:{resource_type}:{vmid}"




def resource_instance_fingerprint(resource, pve_config):
    """Stable-enough Proxmox guest incarnation fingerprint.

    VMIDs are reusable.  The NIC MACs are generated with the guest and survive
    normal DHCP/address changes, so they let PCC distinguish a registered guest
    from a later guest created with the same VMID without contacting the guest.
    """
    values = []
    for key in sorted(
        (key for key in (pve_config or {}) if re.fullmatch(r"net\d+", str(key))),
        key=lambda key: int(str(key)[3:]),
    ):
        raw = str((pve_config or {}).get(key) or "")
        match = re.search(r"(?:^|,)hwaddr=([^,]+)", raw, re.IGNORECASE)
        if not match:
            # QEMU commonly stores the MAC as virtio=AA:BB:... rather than hwaddr=.
            match = re.search(r"(?:^|,)(?:virtio|e1000|rtl8139|vmxnet3)=([^,]+)", raw, re.IGNORECASE)
        if match:
            mac = re.sub(r"[^0-9a-f]", "", match.group(1).lower())
            if mac:
                values.append(f"{key}:{mac}")
    if not values:
        return None
    identity = resource_identity(resource)
    payload = identity + "|" + "|".join(values)
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()

def suggested_ssh_addresses(pve_config, interfaces):
    """Return management addresses, preferring NICs declared by Proxmox.

    LXC's interfaces endpoint also exposes guest-created bridges such as
    docker0.  The netN definitions are the authoritative description of the
    guest NICs attached by Proxmox, so their runtime addresses come first and
    internal container-network interfaces are only considered by the guarded
    fallback when no configured NIC can be matched.
    """
    pve_config = dict(pve_config or {})
    interfaces = [dict(item or {}) for item in interfaces or []]

    def normalized_mac(value):
        return re.sub(r"[^0-9a-f]", "", str(value or "").lower())

    def usable_addresses(interface):
        addresses = []
        for key in ("inet", "inet6"):
            raw = str(interface.get(key) or "").split("/", 1)[0].strip()
            if not raw:
                continue
            try:
                parsed = ipaddress.ip_address(raw.split("%", 1)[0])
            except ValueError:
                continue
            if (
                parsed.is_loopback
                or parsed.is_link_local
                or parsed.is_multicast
                or parsed.is_unspecified
            ):
                continue
            addresses.append(raw)
        return addresses

    configured = []
    net_keys = sorted(
        (key for key in pve_config if re.fullmatch(r"net\d+", str(key))),
        key=lambda key: int(str(key)[3:]),
    )
    for key in net_keys:
        values = {}
        for part in str(pve_config.get(key) or "").split(","):
            name, separator, value = part.partition("=")
            if separator:
                values[name.strip().lower()] = value.strip()
        configured.append((
            values.get("name", "").lower(),
            normalized_mac(values.get("hwaddr")),
        ))

    preferred = []
    for configured_name, configured_mac in configured:
        for interface in interfaces:
            interface_name = str(interface.get("name") or "").strip().lower()
            interface_mac = normalized_mac(interface.get("hwaddr"))
            if not (
                (configured_name and interface_name == configured_name)
                or (configured_mac and interface_mac == configured_mac)
            ):
                continue
            preferred.extend(usable_addresses(interface))

    if preferred:
        return list(dict.fromkeys(preferred))

    fallback = []
    for interface in interfaces:
        name = str(interface.get("name") or "").strip()
        if name == "lo" or _INTERNAL_INTERFACE_NAME.fullmatch(name):
            continue
        fallback.extend(usable_addresses(interface))
    return list(dict.fromkeys(fallback))


def _resource_document(resource):
    return {
        "provider": "proxmox",
        "node": str(resource.get("node") or "").strip(),
        "type": str(resource.get("type") or "").strip().lower(),
        "vmid": int(resource.get("vmid")),
    }


def _configured_host(resource, site_config):
    identity = resource_identity(resource)
    resource_name = str(resource.get("name") or f"{resource.get('type')} {resource.get('vmid')}")
    exact = next((host for host in site_config.hosts if host.id == identity), None)
    if exact:
        return exact

    # Backward-compatible hosts may not have the stable resource document yet.
    matches = [
        host for host in site_config.hosts
        if host.vmid == int(resource.get("vmid"))
        and host.host_type == str(resource.get("type") or "").lower()
    ]
    return matches[0] if len(matches) == 1 else None


def _effective_policy(resource, site_config, host=None):
    if host:
        return host.policy
    configured = site_config.resource_policy(resource_identity(resource))
    if configured:
        return configured
    tags = {
        value.strip().lower()
        for value in re.split(r"[;,]", str(resource.get("tags") or ""))
        if value.strip()
    }
    if "pcc-protected" in tags:
        return HostPolicy(POLICY_READONLY, reason="Protegit per tag Proxmox pcc-protected")
    if "pcc-readonly" in tags:
        return HostPolicy(POLICY_READONLY)
    if "pcc-limited" in tags:
        return HostPolicy(POLICY_LIMITED)
    return None


def _policy_class(host, policy):
    if policy is None:
        return "candidate"
    if policy.mode == POLICY_LIMITED:
        return "limited"
    if policy.mode == POLICY_READONLY:
        return "protected" if policy.reason else "readonly"
    if (
        host
        and policy.mode == POLICY_MANAGED
        and host.managed_app_host.get("schema_version") == MANAGED_APP_HOST_SCHEMA_VERSION
        and host.managed_app_host.get("readiness") == "ready"
        and bool(host.managed_app_host.get("validated_at"))
    ):
        # Adopted hosts deliberately lack managed_storage and therefore are not
        # install-placement targets, but they are still validated Managed App Hosts.
        return "managed"
    if host and host.install_placement_allowed:
        return "managed"
    return "candidate"


def managed_host_ip(host):
    """Return only the configured management IP, never connection metadata."""
    address = getattr(host, "primary_address", None)
    if not isinstance(address, str):
        return None
    try:
        return str(ipaddress.ip_address(address.strip()))
    except ValueError:
        return None


def build_candidates(resources, site_config):
    candidates = []
    for resource in resources or []:
        try:
            identity = resource_identity(resource)
        except (TypeError, ValueError):
            continue

        host = _configured_host(resource, site_config)
        policy = _effective_policy(resource, site_config, host)
        classification = _policy_class(host, policy)
        reasons = []
        selectable = True

        if resource.get("status") != "running":
            classification = "incompatible"
            selectable = False
            reasons.append("El recurs ha d'estar en execució.")
        elif classification in {"limited", "readonly", "protected"}:
            selectable = False
            reasons.append(
                policy.reason
                or f"La policy {policy.mode} no permet preparar ni usar placement."
            )
        elif classification == "managed":
            reasons.append("Ja gestionat · disponible per comprovar i reparar.")

        score = 0
        if selectable:
            tags = {
                value.strip().lower()
                for value in re.split(r"[;,]", str(resource.get("tags") or ""))
                if value.strip()
            }
            if classification != "managed" and "pcc-app-host-candidate" in tags:
                score += 100
            score += 20 if resource.get("type") == "lxc" else 10
            score += 10 if int(resource.get("maxmem") or 0) >= 4 * 1024 ** 3 else 0
            score += 5 if int(resource.get("maxdisk") or 0) >= 20 * 1024 ** 3 else 0

        candidates.append({
            "id": identity,
            "resource": _resource_document(resource),
            "name": resource.get("name") or f"{resource.get('type')} {resource.get('vmid')}",
            "status": resource.get("status"),
            "classification": classification,
            **({"management_ip": managed_host_ip(host)} if host else {}),
            "selectable": selectable,
            "recommended_score": score,
            "reasons": reasons,
            "policy": policy.to_dict() if policy else None,
        })

    eligible = [item for item in candidates if item["selectable"]]
    eligible.sort(key=lambda item: (-item["recommended_score"], item["id"]))
    recommended = (
        eligible[0]["id"]
        if eligible and eligible[0]["recommended_score"] >= 100
        else None
    )
    for item in candidates:
        item["recommended"] = item["id"] == recommended
    return candidates


def _check(
    check_id,
    label,
    status,
    detail,
    scope="guest",
    preparable=False,
    *,
    resolution=None,
    technical_detail=None,
    instructions=None,
    action=None,
    assisted_action=None,
    depends_on=None,
    blocked_by=None,
):
    if resolution is None:
        resolution = (
            RESOLUTION_READY if status == "ok"
            else RESOLUTION_BLOCKER if status == "blocker"
            else RESOLUTION_AUTOMATIC if preparable
            else None
        )
    return {
        "id": check_id,
        "label": label,
        "status": status,
        "detail": detail,
        "scope": scope,
        "preparable": bool(preparable),
        "resolution": resolution,
        "technical_detail": technical_detail,
        "instructions": list(instructions or []),
        "action": dict(action or {}),
        "assisted_action": dict(assisted_action or {}),
        "depends_on": list(depends_on or []),
        "blocked_by": list(blocked_by or []),
    }


def _feature_map(value):
    features = {}
    for item in str(value or "").split(","):
        key, separator, raw = item.strip().partition("=")
        if key:
            features[key] = raw if separator else "1"
    return features


def merged_lxc_features(value, *, unprivileged=False):
    features = _feature_map(value)
    features["nesting"] = "1"
    if unprivileged:
        features["keyctl"] = "1"
    return ",".join(f"{key}={features[key]}" for key in sorted(features))


def lxc_features_assisted_command(resource, *, require_keyctl=False):
    vmid = int(resource.get("vmid"))
    required = ["nesting"] + (["keyctl"] if require_keyctl else [])
    merge_lines = "\n".join(f"merge_feature {name}" for name in required)
    verify_lines = "\n".join(
        f"printf ',%s,' \"$updated\" | grep -q ',{name}=1,'"
        for name in required
    )
    return f"""set -eu
vmid={vmid}
current=\"$(pct config \"$vmid\" | sed -n 's/^features:[[:space:]]*//p')\"
merge_feature() {{
  name=\"$1\"
  if printf ',%s,' \"$current\" | grep -Eq \",${{name}}(=[^,]*)?,\"; then
    current=\"$(printf '%s\\n' \"$current\" | sed -E \"s/(^|,)${{name}}(=[^,]*)?/\\1${{name}}=1/\")\"
  elif [ -n \"$current\" ]; then
    current=\"$current,${{name}}=1\"
  else
    current=\"${{name}}=1\"
  fi
}}
{merge_lines}
pct set \"$vmid\" -features \"$current\"
updated=\"$(pct config \"$vmid\" | sed -n 's/^features:[[:space:]]*//p')\"
{verify_lines}
printf 'Features LXC verificades: %s\\n' \"$updated\""""


def build_preflight(
    resource,
    site_config,
    *,
    guest=None,
    pve_config=None,
    provider_capabilities=None,
):
    guest = dict(guest or {})
    pve_config = dict(pve_config or {})
    provider_capabilities = dict(provider_capabilities or {})
    identity = resource_identity(resource)
    resource_name = str(
        resource.get("name")
        or f"{resource.get('type')} {resource.get('vmid')}"
    )
    host = _configured_host(resource, site_config)
    policy = _effective_policy(resource, site_config, host)

    if policy and policy.mode != POLICY_MANAGED:
        raise HostPolicyDeniedError(
            policy.reason
            or f"Host policy {policy.mode} forbids preparation."
        )

    if host and _policy_class(host, policy) == "managed":
        return build_managed_review(resource, guest)

    checks = []
    running = resource.get("status") == "running"
    checks.append(_check(
        "resource_state", "Recurs accessible i en execució",
        "ok" if running else "blocker",
        "Proxmox informa que el recurs està running."
        if running else "El recurs no està en execució.",
        scope="proxmox",
    ))

    resource_type = str(resource.get("type") or "").lower()
    checks.append(_check(
        "resource_type", "Tipus de recurs",
        "ok" if resource_type in SUPPORTED_RESOURCE_TYPES else "blocker",
        "LXC" if resource_type == "lxc" else "VM" if resource_type == "qemu" else "Tipus no suportat",
        scope="proxmox",
    ))

    existing_runtime = bool(guest.get("docker") and guest.get("compose_v2"))
    host_mode = str(guest.get("host_mode") or "").strip()
    adoption_mode = (
        host_mode == "adopt_existing_runtime"
        or (
            existing_runtime
            and not host_mode
            and (not bool(guest.get("storage_ready")) or bool(guest.get("storage_empty")))
        )
    )

    if resource_type == "lxc":
        features = str(pve_config.get("features") or "")
        feature_values = _feature_map(features)
        unprivileged = str(pve_config.get("unprivileged") or "0") in {"1", "true", "True"}
        missing = ["nesting"] if feature_values.get("nesting") != "1" else []
        if unprivileged and feature_values.get("keyctl") != "1":
            missing.append("keyctl")
        can_configure = bool(
            provider_capabilities.get("configure_lxc_features")
            and (not running or provider_capabilities.get("power_management"))
        )
        ready = not missing
        if adoption_mode and missing:
            # Existing Docker hosts are adopted, not reshaped. If Docker/Compose
            # already run, PCC must not change LXC features merely to enrol them.
            ready = True
        human_missing = " i ".join(missing)
        after = merged_lxc_features(features, unprivileged=unprivileged)
        checks.append(_check(
            "lxc_features", "Contenidor preparat per executar aplicacions",
            "ok" if ready else "needs_prepare",
            "Docker/Compose ja funcionen; PCC preservarà les features LXC existents."
            if adoption_mode and missing else
            "Les capacitats LXC necessàries ja estan disponibles."
            if ready else
            "PCC pot preparar aquestes capacitats de manera segura des del pla."
            if can_configure else
            "La identitat Proxmox actual no pot canviar aquesta opció; segueix el pas assistit i torna a comprovar.",
            scope="proxmox",
            preparable=not ready and can_configure and not adoption_mode,
            resolution=(
                RESOLUTION_READY if ready
                else RESOLUTION_AUTOMATIC if can_configure and not adoption_mode
                else RESOLUTION_MANUAL
            ),
            technical_detail=(
                "LXC Docker requereix nesting=1"
                + (" i keyctl=1 en contenidors unprivileged" if unprivileged else "")
                + f". Falta: {human_missing}."
                + (
                    " El token PCC pot aplicar-ho amb VM.Config.Options i reiniciar amb VM.PowerMgmt."
                    if can_configure else
                    " El token PCC necessita VM.Config.Options i, si el contenidor està running, VM.PowerMgmt."
                )
                if missing else
                "La configuració features compleix els requisits LXC."
            ),
            instructions=[] if ready or can_configure else [
                "A Proxmox, obre el contenidor i activa Nesting a Options → Features.",
                "Si és un LXC unprivileged, activa també Keyctl.",
                "Torna a PCC i prem Torna a comprovar.",
            ],
            assisted_action={
                "kind": "copy_paste",
                "check_id": "lxc_features",
                "title": f"Acció necessària abans de preparar {resource_name}",
                "detail": (
                    "Cal habilitar Nesting"
                    + (" i Keyctl" if unprivileged else "")
                    + ". PCC no té actualment VM.Config.Options, però pot preparar l'ordre exacta."
                ),
                "node": str(resource.get("node") or ""),
                "vmid": int(resource.get("vmid")),
                "command": lxc_features_assisted_command(
                    resource,
                    require_keyctl=unprivileged,
                ),
                "restart_required": bool(running),
                "can_restart": bool(provider_capabilities.get("power_management")),
                "manual_alternative": [
                    "A Proxmox, obre el contenidor i activa Nesting a Options → Features.",
                    "Si és un LXC unprivileged, activa també Keyctl.",
                ],
            } if not ready and not can_configure else None,
            action={
                "type": "proxmox_lxc_features",
                "before": features,
                "after": after,
                "digest": pve_config.get("digest"),
                "restart_required": bool(running),
            } if not ready and can_configure else None,
        ))

    accessible = bool(guest.get("accessible"))
    checks.append(_check(
        "restricted_access", "Accés remot restringit PCC",
        "ok" if guest.get("restricted_access") else "needs_prepare",
        "L'accés restringit de PCC respon."
        if guest.get("restricted_access") else
        "Es crearà l'usuari controlcenter amb clau dedicada i sudo limitat."
        if accessible else
        "Cal establir un accés inicial al sistema convidat; després PCC el substituirà pel canal restringit permanent.",
        preparable=accessible,
        resolution=(
            RESOLUTION_READY if guest.get("restricted_access")
            else RESOLUTION_AUTOMATIC if accessible
            else RESOLUTION_MANUAL
        ),
        technical_detail=(
            "L'API de Proxmox no ofereix guest-exec per LXC; pct exec només existeix al node."
            if resource_type == "lxc" and not accessible else
            "Una VM només es pot automatitzar via QEMU Guest Agent quan està instal·lat, actiu i autoritzat."
            if resource_type == "qemu" and not accessible else
            "PCC usarà l'accés administratiu temporal només durant la preparació."
        ),
        instructions=(
            [
                f"Obre Shell al node Proxmox {resource.get('node')}.",
                f"Prepara SSH dins del contenidor {resource.get('vmid')} amb la comanda avançada mostrada per PCC.",
                "Torna a PCC, indica l'adreça del contenidor i completa la inspecció temporal.",
            ]
            if resource_type == "lxc" and not accessible else
            [
                "Habilita un canal administratiu temporal al guest o configura QEMU Guest Agent amb permisos específics.",
                "Torna a PCC i completa la inspecció.",
            ]
            if not accessible else []
        ),
    ))

    architecture = str(guest.get("architecture") or "").lower()
    checks.append(_check(
        "architecture", "Arquitectura compatible",
        "ok" if architecture in SUPPORTED_ARCHITECTURES else "blocker" if accessible else "deferred",
        architecture or "No s'ha pogut determinar sense accés al guest.",
        depends_on=["restricted_access"],
        blocked_by=[] if accessible else ["restricted_access"],
    ))

    os_id = str(guest.get("os_id") or "").lower()
    checks.append(_check(
        "guest_system", "Sistema operatiu suportat",
        "ok" if os_id in SUPPORTED_GUEST_SYSTEMS else "blocker" if accessible else "deferred",
        f"{os_id} {guest.get('os_version') or ''}".strip()
        if os_id else "Pendent d'inspecció del guest.",
        depends_on=["restricted_access"],
        blocked_by=[] if accessible else ["restricted_access"],
    ))

    for check_id, label, key, prepare_detail in (
        ("docker", "Docker Engine", "docker", "S'instal·larà Docker Engine des dels paquets de la distribució."),
        ("compose", "Docker Compose v2", "compose_v2", "S'instal·larà el plugin Docker Compose v2."),
        ("lifecycle_wrapper", "Lifecycle restringit PCC", "lifecycle_wrapper", "S'instal·laran els wrappers PCC i una regla sudo limitada."),
        ("storage", "Directori d'apps", "storage_ready", f"Es crearà {guest.get('storage_root') or DEFAULT_STORAGE_ROOT} amb permisos restringits."),
    ):
        ready = bool(guest.get(key))
        adopting_storage = check_id == "storage" and adoption_mode and not ready
        checks.append(_check(
            check_id, label,
            "warning" if adopting_storage else "ok" if ready else "needs_prepare" if accessible else "deferred",
            "Host Docker existent: PCC preservarà l'emmagatzematge actual i no crearà cap directori gestionat."
            if adopting_storage else
            "Disponible i validat." if ready else prepare_detail if accessible else "Pendent d'inspecció del guest.",
            preparable=accessible and not ready and not adopting_storage,
            resolution=RESOLUTION_READY if adopting_storage else None,
            technical_detail=(
                "Mode adopció: PCC conserva el runtime i l'emmagatzematge existents."
                if adoption_mode and check_id in {"docker", "compose"} else
                "Mode adopció: l'host serveix per inventariar i actualitzar apps existents, però no per instal·lar-hi apps noves des de PCC."
                if adopting_storage else prepare_detail
            ),
            depends_on=["restricted_access"],
            blocked_by=[] if accessible else ["restricted_access"],
        ))

    permissions = bool(guest.get("permissions_ready"))
    checks.append(_check(
        "permissions", "Permisos de gestió",
        "ok" if permissions else "needs_prepare" if accessible else "deferred",
        "Els permisos restringits són correctes."
        if permissions else "Es limitarà sudo als wrappers PCC; no es concedirà accés root general."
        if accessible else "Pendent d'inspecció del guest.",
        preparable=accessible and not permissions,
        technical_detail="PCC valida sudoers i limita les ordres als wrappers de lifecycle i storage gestionats.",
        depends_on=["restricted_access"],
        blocked_by=[] if accessible else ["restricted_access"],
    ))

    free_bytes = guest.get("free_bytes")
    storage_ok = isinstance(free_bytes, int) and free_bytes >= MIN_FREE_BYTES
    # Re-enrolling a prepared host must retain its managed storage configuration.
    prepared_runtime = (
        host_mode == "prepare_host" and existing_runtime and bool(guest.get("storage_ready"))
    )
    low_space_adoption = (
        (adoption_mode or prepared_runtime) and isinstance(free_bytes, int) and not storage_ok
    )
    checks.append(_check(
        "free_space", "Espai disponible",
        "warning" if low_space_adoption else "ok" if storage_ok else "blocker" if isinstance(free_bytes, int) else "deferred",
        (f"{free_bytes // 1024 ** 3} GiB lliures · avís; no bloqueja l'adopció d'un host Docker existent."
         if low_space_adoption else f"{free_bytes // 1024 ** 3} GiB lliures.")
        if isinstance(free_bytes, int) else "Pendent d'inspecció del guest.",
        resolution=RESOLUTION_READY if low_space_adoption else None,
        technical_detail=(
            "Mode adopció: PCC no instal·larà runtime ni crearà storage. L'espai es tornarà a validar quan una actualització concreta ho necessiti."
            if low_space_adoption else f"PCC exigeix almenys {MIN_FREE_BYTES // 1024 ** 3} GiB lliures al directori gestionat."
        ),
        depends_on=["restricted_access"],
        blocked_by=[] if accessible else ["restricted_access"],
    ))

    blockers = [item for item in checks if item["resolution"] == RESOLUTION_BLOCKER]
    needs_prepare = [item for item in checks if item["status"] == "needs_prepare"]
    automatic = [item for item in checks if item["resolution"] == RESOLUTION_AUTOMATIC]
    manual = [item for item in checks if item["resolution"] == RESOLUTION_MANUAL]
    deferred = [item for item in checks if item["status"] == "deferred"]
    ready = not blockers and not needs_prepare and accessible
    access_check = next(item for item in checks if item["id"] == "restricted_access")
    assisted_manual = next(
        (item for item in manual if item.get("assisted_action")),
        None,
    )
    ui_manual = next(
        (
            item for item in manual
            if item["id"] != "restricted_access" and not item.get("assisted_action")
        ),
        None,
    )
    if access_check["resolution"] == RESOLUTION_MANUAL:
        next_action = {
            "id": "temporary_access",
            "title": "Cal habilitar un accés temporal",
            "detail": (
                "PCC necessita inspeccionar el guest abans de preparar-lo. Per a aquest "
                "LXC cal executar una única ordre al Shell del node Proxmox."
            ),
            "primary_label": "Generar instruccions",
            "secondary_label": "Ja tinc accés administratiu",
            "tone": "attention",
            "actor": "user",
        }
    elif assisted_manual:
        assisted = dict(assisted_manual["assisted_action"])
        next_action = {
            "id": "assisted_step",
            "title": assisted["title"],
            "detail": assisted["detail"],
            "primary_label": "Ja he executat l'ordre · Verificar i continuar",
            "secondary_label": "Copiar ordre",
            "tone": "attention",
            "actor": "user",
            "check_id": assisted_manual["id"],
            "assisted_action": assisted,
        }
    elif ui_manual:
        next_action = {
            "id": "manual_step",
            "title": "Cal completar un pas manual",
            "detail": ui_manual["detail"],
            "primary_label": "Tornar a comprovar",
            "tone": "attention",
            "actor": "user",
            "check_id": ui_manual["id"],
        }
    elif blockers:
        next_action = {
            "id": "resolve_incompatibility",
            "title": "Cal resoldre una incompatibilitat real",
            "detail": "PCC no prepararà el host mentre existeixi un requisit incompatible.",
            "primary_label": "Revisar incompatibilitats",
            "tone": "danger",
        }
    elif needs_prepare:
        next_action = {
            "id": "review_plan",
            "title": "Inspecció completada",
            "detail": "PCC ja pot resumir els canvis preparables abans de demanar confirmació.",
            "primary_label": "Revisar pla de preparació →",
            "tone": "success",
        }
    else:
        next_action = {
            "id": "complete",
            "title": "Host preparat i validat",
            "detail": "Totes les comprovacions necessàries han estat superades.",
            "primary_label": "Finalitzar",
            "tone": "success",
        }
    return {
        "schema_version": MANAGED_APP_HOST_SCHEMA_VERSION,
        "resource_id": identity,
        "resource": _resource_document(resource),
        "read_only": True,
        "mode": "adopt_existing_runtime" if adoption_mode else "prepare_host",
        "status": "ready" if ready else "blocked" if blockers else "needs_prepare",
        "ready": ready,
        "checks": checks,
        "next_action": next_action,
        "summary": {
            "ok": sum(item["status"] == "ok" for item in checks),
            "needs_prepare": len(needs_prepare),
            "automatic": len(automatic),
            "manual": len(manual),
            "warning": sum(item["status"] == "warning" for item in checks),
            "deferred": len(deferred),
            "blocker": len(blockers),
        },
    }


def build_preparation_plan(preflight, *, address=None, port=22, storage_root=None):
    mode = str(preflight.get("mode") or "prepare_host")
    storage_root = str(storage_root or DEFAULT_STORAGE_ROOT).strip()
    if (
        not storage_root.startswith("/")
        or ".." in storage_root.split("/")
        or not re.fullmatch(r"/[A-Za-z0-9_./-]+", storage_root)
    ):
        raise ValueError("Managed storage root must be a safe absolute path.")
    if preflight.get("ready"):
        actions = []
    else:
        actions = [
            {
                "id": item["id"],
                "label": item["label"],
                "scope": item["scope"],
                "detail": item["detail"],
                "technical_detail": item.get("technical_detail"),
                "action": dict(item.get("action") or {}),
            }
            for item in preflight.get("checks") or []
            if item.get("resolution") == RESOLUTION_AUTOMATIC and item.get("preparable")
        ]
        if mode != "adopt_existing_runtime" and any(item.get("scope") == "guest" for item in actions):
            first_guest = next(
                (index for index, item in enumerate(actions) if item.get("scope") == "guest"),
                len(actions),
            )
            actions.insert(first_guest, {
                "id": "runtime_dependencies",
                "label": "Dependències del runtime PCC",
                "scope": "guest",
                "detail": (
                    "S'actualitzarà APT; s'instal·laran sudo, Python YAML/cryptography "
                    "i, si falta Compose v2, el repositori oficial Docker amb fingerprint "
                    "verificada i els paquets Docker Engine/Compose."
                ),
                "technical_detail": "Execució idempotent dins del guest mitjançant el canal temporal verificat.",
                "action": {"type": "guest_runtime"},
            })

    blockers = [
        item for item in preflight.get("checks") or []
        if item.get("resolution") == RESOLUTION_BLOCKER
    ]
    manual_steps = [
        {
            "id": item["id"],
            "label": item["label"],
            "detail": item["detail"],
            "technical_detail": item.get("technical_detail"),
            "instructions": list(item.get("instructions") or []),
        }
        for item in preflight.get("checks") or []
        if item.get("resolution") == RESOLUTION_MANUAL
    ]
    payload = {
        "schema_version": MANAGED_APP_HOST_SCHEMA_VERSION,
        "mode": mode,
        "resource_id": preflight.get("resource_id"),
        "address": str(address or "").strip() or None,
        "port": int(port or 22),
        "storage_root": storage_root,
        "actions": actions,
        "blockers": blockers,
        "manual_steps": manual_steps,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return {
        **payload,
        "plan_id": hashlib.sha256(encoded).hexdigest()[:24],
        "executable": bool(actions) and not blockers and not manual_steps,
        "requires_confirmation": bool(actions),
        "rollback": [
            "Retirar l'entrada sudoers i els wrappers PCC.",
            "Retirar la clau PCC de l'usuari controlcenter.",
            "Conservar Docker, els paquets/repositori verificat i les dades existents; eliminar només directoris PCC buits.",
            "Restaurar la configuració LXC anterior si PCC l'ha modificat i la validació falla.",
        ],
    }


def assert_preparation_authorized(resource, site_config, plan, confirmation):
    host = _configured_host(resource, site_config)
    policy = _effective_policy(resource, site_config, host)
    if policy and policy.mode != POLICY_MANAGED:
        raise HostPolicyDeniedError("Host policy forbids preparation.")
    if plan.get("blockers") or not plan.get("executable"):
        raise PreparationBlockedError("Preparation plan is not executable.")
    if confirmation != plan.get("plan_id"):
        raise ConfirmationRequiredError("Exact preparation plan confirmation is required.")
    return True


def managed_site_host(
    resource,
    preflight,
    *,
    address,
    credential_ref,
    port=22,
    host_key_records=None,
    storage_root=None,
    now=None,
    instance_fingerprint=None,
):
    if not preflight.get("ready"):
        raise PreparationBlockedError("Post-preparation validation did not pass.")
    now = int(now or time.time())
    identity = resource_identity(resource)
    adoption = preflight.get("mode") == "adopt_existing_runtime"
    return SiteHost(
        id=identity,
        provider="docker",
        host_type=str(resource.get("type") or "").lower(),
        display_name=resource.get("name") or identity,
        vmid=int(resource.get("vmid")),
        addresses=(address,),
        endpoints={
            "ssh": {
                "user": "controlcenter",
                "port": int(port or 22),
                "host_key_records": str(host_key_records or ""),
            },
            "proxmox_resource": _resource_document(resource),
        },
        storage_roots={} if adoption else {"managed_apps": storage_root or DEFAULT_STORAGE_ROOT},
        capabilities=("docker", "docker_compose_v2", "pcc_lifecycle") if adoption else ("docker", "docker_compose_v2", "managed_storage", "pcc_lifecycle"),
        policy=HostPolicy(POLICY_MANAGED),
        credential_refs={"ssh": credential_ref},
        managed_app_host={
            "schema_version": MANAGED_APP_HOST_SCHEMA_VERSION,
            "readiness": "ready",
            "mode": "adopt_existing_runtime" if adoption else "prepare_host",
            "validated_at": now,
            "resource": _resource_document(resource),
            "instance_fingerprint": instance_fingerprint,
        },
    )

def build_managed_review(resource, guest):
    """Review existing registration without re-enrolment or credential rotation."""
    import shlex
    identity = resource_identity(resource)
    accessible = bool(guest.get("accessible"))
    permissions = guest.get("update_permissions") == "yes"
    wrappers = bool(guest.get("permissions_ready") and guest.get("lifecycle_wrapper"))
    ready = accessible and permissions and wrappers
    checks = [
        _check("restricted_access", "Accés SSH existent", "ok" if accessible else "blocker", "Identitat PCC existent; no es modifica."),
        _check("lifecycle_wrapper", "Wrappers PCC", "ok" if wrappers else "blocker", "Cal recuperar el runtime PCC si no respon."),
    ]
    assisted = {}
    if accessible and wrappers and not permissions and resource.get("type") == "lxc":
        from app.managed_host_repair import repair_command
        assisted = {"kind": "copy_paste", "check_id": "update_permissions",
                    "title": "Reparar permisos d’actualització",
                    "detail": "Autoritza accés Docker (equivalent a root) i lectura ACL dels Compose descoberts. No reinicia apps ni modifica credencials.",
                    "node": resource.get("node"), "vmid": int(resource["vmid"]),
                    "command": repair_command(resource["vmid"]), "restart_required": False}
    checks.append(_check("update_permissions", "Accés Docker i lectura Compose",
        "ok" if permissions else "needs_prepare" if assisted else "blocker",
        "Permisos efectius verificats." if permissions else "Falta accés Docker o lectura d’un Compose descobert.",
        resolution=RESOLUTION_READY if permissions else RESOLUTION_MANUAL if assisted else RESOLUTION_BLOCKER,
        assisted_action=assisted))
    next_action = ({"id":"complete","title":"Host verificat","detail":"No cal fer canvis."}
        if ready else {"id":"assisted_step","tone":"attention","actor":"user","title":assisted["title"],"detail":assisted["detail"],"check_id":"update_permissions","assisted_action":assisted}
        if assisted else {"id":"resolve_incompatibility","title":"Revisió bloquejada","detail":"Cal recuperar l’accés o runtime existent abans de reparar."})
    return {"schema_version":MANAGED_APP_HOST_SCHEMA_VERSION,"resource_id":identity,
        "resource":_resource_document(resource),"read_only":True,"mode":"review_managed",
        "ready":ready,"status":"ready" if ready else "needs_prepare" if assisted else "blocked",
        "checks":checks,"next_action":next_action,
        "summary":{"ok":sum(c["status"]=="ok" for c in checks),"manual":int(bool(assisted)),"blocker":sum(c["status"]=="blocker" for c in checks),"automatic":0,"deferred":0,"warning":0}}
