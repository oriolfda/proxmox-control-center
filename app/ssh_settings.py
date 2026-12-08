"""Shared SSH identity inventory and verified connection setup."""
import re
import uuid
import subprocess
import base64
import hashlib
import shlex
import tempfile
import threading
from urllib.parse import urlsplit
from app.proxmox_provider import public_proxmox_status
from pathlib import Path
from app import site_config as site
from app.credential_store import credential_root, load_credential_secret, set_credential, load_credential_metadata
from app.managed_host_runtime import generate_ssh_keypair
from app.remote import run

def inventory():
    identities = []
    for path in Path(credential_root()).glob("*/*/metadata.json"):
        ref = "credential:" + "/".join(path.parts[-3:-1])
        try:
            secret = load_credential_secret(ref)
            if secret.get("private_key") and ref.startswith("credential:ssh/"):
                public = secret.get("public_key", "")
                identities.append({"ref": ref, "public_key": public, "label": load_credential_metadata(ref).get("label"), "fingerprint": identity_fingerprint(public)})
        except (ValueError, RuntimeError, OSError):
            continue
    connections = []
    for host in site.SITE_CONFIG.hosts:
        endpoint = host.endpoints.get("ssh") or {}
        if host.credential_refs.get("ssh"):
            connections.append({"host": host.primary_address, "user": endpoint.get("user"), "ref": host.credential_refs["ssh"], "module": "Apps"})
    network = site.SITE_CONFIG.provider_config("proxmox").get("network_ssh") or {}
    if network.get("host"):
        connections.append({"host": network["host"], "user": network.get("user"), "ref": network.get("credential_ref"), "module": "Xarxa"})
    tn = site.SITE_CONFIG.provider_config("truenas")
    if tn.get("host"):
        connections.append({"host": tn["host"], "user": tn.get("user") or tn.get("ssh_user"), "ref": tn.get("credential_ref"), "module": "TrueNAS / Discos"})
    for identity in identities:
        usages = [c for c in connections if c["ref"] == identity["ref"]]
        identity["label"] = identity["label"] or (", ".join(f"{c['user']}@{c['host']}" for c in usages) if usages else "SSH " + identity["ref"].split("/")[-1][:8])
    return {"identities": identities, "connections": connections, "proxmox_host": urlsplit(public_proxmox_status(site.SITE_CONFIG).get("url") or "").hostname or ""}

def generate(label=None):
    private, public = generate_ssh_keypair()
    ref = "credential:ssh/" + uuid.uuid4().hex
    set_credential(ref, {"private_key": private, "public_key": public}, kind="ssh", label=clean_label(label))
    return {"ok": True, "ref": ref, "public_key": public, "label": clean_label(label) or "SSH " + ref.split("/")[-1][:8]}

def fingerprint(record):
    fields = record.split()
    if len(fields) != 3 or fields[1] != "ssh-ed25519":
        raise ValueError("Clau ED25519 no vàlida")
    return "SHA256:" + base64.b64encode(hashlib.sha256(base64.b64decode(fields[2], validate=True)).digest()).decode().rstrip("=")

def target_provider(data):
    target = data.get("target", "proxmox")
    if target not in ("proxmox", "truenas"):
        raise ValueError("Tipus de servidor no vàlid")
    return target

def valid_target(data, host):
    return bool(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]*", host)) and (target_provider(data) == "truenas" or host == inventory()["proxmox_host"])

def prepare(data):
    host, user, ref = (str(data.get(k, "")).strip() for k in ("host", "user", "ref"))
    if not valid_target(data, host) or not re.fullmatch(r"[a-z_][a-z0-9_-]*", user):
        raise ValueError("Host o usuari no vàlid")
    if not ref.startswith("credential:ssh/"):
        raise ValueError("Identitat no vàlida")
    public = load_credential_secret(ref).get("public_key", "").strip()
    if not public or "\n" in public:
        raise ValueError("Clau pública no disponible")
    try:
        scan = subprocess.run(["ssh-keyscan", "-T", "5", "-t", "ed25519", host], capture_output=True, text=True, timeout=10)
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise ValueError("No s'ha pogut detectar la clau del servidor") from exc
    records = [line.strip() for line in scan.stdout.splitlines() if line.startswith(host + " ")]
    if not records:
        raise ValueError("No s'ha pogut detectar la clau del servidor")
    record = records[0]
    key = shlex.quote(public)
    command = 'test "$(id -un)" = ' + shlex.quote(user) + " && (umask 077; mkdir -p ~/.ssh && touch ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys && (grep -qxF -- " + key + " ~/.ssh/authorized_keys || printf '%s\\n' " + key + " >> ~/.ssh/authorized_keys) && ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub)"
    return {"ok": True, "record": record, "fingerprint": fingerprint(record), "command": command}

def configure(data):
    host, user, ref = (str(data.get(k, "")).strip() for k in ("host", "user", "ref"))
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.:-]*", host) or not re.fullmatch(r"[a-z_][a-z0-9_-]*", user):
        raise ValueError("Host o usuari no vàlid")
    if not load_credential_secret(ref).get("private_key"):
        raise ValueError("Identitat no vàlida")
    records = str(data.get("host_key_records", "")).strip()
    if not records or "\n" in records or not records.startswith(host + " "):
        raise ValueError("Cal la clau pública del servidor, verificada independentment")
    if not valid_target(data, host) or not ref.startswith("credential:ssh/") or fingerprint(records) != str(data.get("confirmed_fingerprint", "")).strip():
        raise ValueError("El fingerprint confirmat no coincideix")
    endpoint = {"user": user, "host_key_records": records}
    target = target_provider(data)
    probe = "midclt call pool.query >/dev/null && midclt call disk.query >/dev/null" if target == "truenas" else "test -d /sys/class/net && command -v ip && command -v pveversion"
    try:
        run({"ip": host, "endpoints": {"ssh": endpoint}, "credential_refs": {"ssh": ref}}, probe, timeout=15)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("SSH connection unavailable") from exc
    except RuntimeError as exc:
        detail = str(exc).lower()
        if "host key verification failed" in detail or "remote host identification has changed" in detail:
            raise ValueError("SSH host key changed or not trusted") from exc
        if "permission denied" in detail:
            raise ValueError("SSH authentication rejected") from exc
        if any(reason in detail for reason in ("connection refused", "connection timed out", "no route to host", "network is unreachable", "could not resolve hostname", "connection reset", "connection closed")):
            raise ValueError("SSH connection unavailable") from exc
        raise
    if target == "truenas":
        config = site.SITE_CONFIG.provider_config("truenas")
        updated = site.SITE_CONFIG.with_provider_config("truenas", {**config, "host": host, "user": user, "ssh_user": user, "credential_ref": ref, "host_key_records": records})
        path = site.save_site_config(updated)
        site.activate_site_config(updated, path=path)
        return {"ok": True}
    config = site.SITE_CONFIG.provider_config("proxmox")
    updated = site.SITE_CONFIG.with_provider_config("proxmox", {**config, "network_ssh": {"host": host, "user": user, "credential_ref": ref, "host_key_records": records}})
    path = site.save_site_config(updated)
    site.activate_site_config(updated, path=path)
    return {"ok": True}

def network_host(config):
    return {"ip": config["host"], "endpoints": {"ssh": {"user": config["user"], "host_key_records": config.get("host_key_records", "")}}, "credential_refs": {"ssh": config["credential_ref"]}}

_import_lock = threading.Lock()

def clean_label(value):
    return str(value or "").strip()[:100] or None

def identity_fingerprint(public):
    try:
        fields = public.split()
        return "SHA256:" + base64.b64encode(hashlib.sha256(base64.b64decode(fields[1], validate=True)).digest()).decode().rstrip("=")
    except (ValueError, IndexError, TypeError):
        return None

def import_identity(data):
    private = str(data.get("private_key") or "").strip() + "\n"
    if len(private) > 65536 or not private.startswith("-----BEGIN "):
        raise ValueError("Clau privada no vàlida")
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "key"
        path.write_text(private)
        path.chmod(0o600)
        result = subprocess.run(["ssh-keygen", "-y", "-P", "", "-f", str(path)], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
        if result.returncode:
            raise ValueError("Clau no vàlida o protegida amb contrasenya")
        public = result.stdout.strip()
    fp = identity_fingerprint(public)
    if not fp:
        raise ValueError("Clau pública no vàlida")
    with _import_lock:
        for identity in inventory()["identities"]:
            if identity["fingerprint"] == fp:
                return {**identity, "ok": True, "reused": True}
        ref = "credential:ssh/" + uuid.uuid4().hex
        label = clean_label(data.get("label")) or "SSH " + ref.split("/")[-1][:8]
        set_credential(ref, {"private_key": private, "public_key": public}, kind="ssh", label=label)
        return {"ok": True, "ref": ref, "label": label, "fingerprint": fp}

def reuse_network(data):
    host, user, ref = (str(data.get(k, "")).strip() for k in ("host", "user", "ref"))
    if not valid_target(data, host):
        raise ValueError("Host no vàlid")
    config = site.SITE_CONFIG.provider_config("proxmox")
    existing = site.SITE_CONFIG.provider_config("truenas") if target_provider(data) == "truenas" else config.get("network_ssh") or {}
    candidates = []
    if (existing.get("host"), existing.get("user"), existing.get("credential_ref")) == (host, user, ref):
        candidates.append(existing.get("host_key_records"))
    for entry in site.SITE_CONFIG.hosts:
        endpoint = entry.endpoints.get("ssh") or {}
        if (entry.primary_address, endpoint.get("user"), entry.credential_refs.get("ssh")) == (host, user, ref):
            candidates.append(endpoint.get("host_key_records"))
    for records in candidates:
        if records:
            return {**configure({**data, "host_key_records": records, "confirmed_fingerprint": fingerprint(records)}), "reused": True}
    return {"ok": True, "reused": False}
