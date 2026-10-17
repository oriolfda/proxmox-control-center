DOCKER_CAPABILITY_REQUIREMENTS = {
    "NET_ADMIN": "docker_net_admin",
    "NET_RAW": "docker_net_raw",
    "SYS_MODULE": "kernel_modules",
}


HOST_MOUNT_REQUIREMENTS = {
    "/lib/modules": "kernel_modules",
}

DEFAULT_MANAGED_STORAGE_ROOT = "/srv/pcc/apps"


def _host_profile(host):
    vmid = int(host["ct"])
    policy = str(host.get("policy") or "managed").strip().lower()
    protected = bool(host.get("protected")) or policy != "managed"
    capabilities = set(host.get("capabilities") or [])
    managed_storage_root = host.get("managed_storage_root")

    # Adopted hosts intentionally preserve their existing layout, but that must
    # not make them ineligible for *new* PCC-managed applications.  A ready
    # Managed App Host already has the restricted controlcenter-install helper;
    # it creates /srv/pcc/apps lazily only when the user actually installs an
    # app.  Treat that safe PCC namespace as an install capability without
    # remodeling any existing Compose project or storage.
    managed_host = host.get("managed_app_host") or {}
    ready_managed_host = (
        policy == "managed"
        and managed_host.get("readiness") == "ready"
        and bool(managed_host.get("validated_at"))
        and "docker" in capabilities
        and "pcc_lifecycle" in capabilities
    )
    if ready_managed_host and not managed_storage_root:
        managed_storage_root = DEFAULT_MANAGED_STORAGE_ROOT
        capabilities.add("managed_storage")

    return {
        **host,
        "vmid": vmid,
        "role": host.get("role") or host.get("name") or f"ct{vmid}",
        "protected": protected,
        "protected_reason": host.get("protected_reason"),
        "managed_storage_root": managed_storage_root,
        "capabilities": sorted(capabilities),
        "preferred_categories": sorted(
            host.get("preferred_categories") or []
        ),
    }


def _score_host(app, host):
    categories = {
        str(value).strip().lower()
        for value in app.get("categories", [])
        if str(value).strip()
    }
    preferred = set(host.get("preferred_categories") or [])

    score = 50
    reasons = []

    matching = sorted(categories & preferred)
    if matching:
        score += 40
        reasons.append(
            "Perfil adequat per: " + ", ".join(matching)
        )

    role = host.get("role")
    if role == "webapps" and not matching:
        score += 10
        reasons.append("Host general per aplicacions")

    if role == "media" and "media" not in categories:
        score -= 15
        reasons.append("Host especialitzat en media")

    if not reasons:
        reasons.append("Host Docker")

    return score, reasons


def _required_platform_capabilities(requirements):
    required = set()
    sources = {}

    for item in requirements.get("capabilities") or []:
        name = str(item.get("name") or "").strip().upper()
        platform_capability = DOCKER_CAPABILITY_REQUIREMENTS.get(name)

        if platform_capability:
            required.add(platform_capability)
            sources.setdefault(platform_capability, []).append(
                f"Docker capability {name}"
            )

    for item in requirements.get("host_mounts") or []:
        path = str(item.get("host_path") or "").strip()
        platform_capability = HOST_MOUNT_REQUIREMENTS.get(path)

        if platform_capability:
            required.add(platform_capability)
            sources.setdefault(platform_capability, []).append(
                f"Host mount {path}"
            )

    return required, sources


def _compatibility(requirements, host):
    available = set(host.get("capabilities") or [])
    required, sources = _required_platform_capabilities(requirements)

    if host.get("managed_storage_root"):
        available.add("managed_storage")

    for field in requirements.get("configuration") or []:
        path = str(field.get("path") or "")
        if (
            path.startswith("storage.")
            and path.endswith(".type")
            and field.get("default") == "ix_volume"
        ):
            required.add("managed_storage")
            sources.setdefault("managed_storage", []).append(
                f"Managed storage {path[:-5]}"
            )

    checks = []
    missing = []

    for capability in sorted(required):
        supported = capability in available

        checks.append({
            "capability": capability,
            "supported": supported,
            "required_by": sources.get(capability) or [],
        })

        if not supported:
            missing.append(capability)

    if missing:
        status = "NEEDS_DEDICATED_HOST"
    else:
        status = "COMPATIBLE"

    return {
        "status": status,
        "compatible": not missing,
        "required_platform_capabilities": sorted(required),
        "missing_platform_capabilities": sorted(missing),
        "checks": checks,
    }



def _managed_storage_plan(app, requirements, target):
    root = target.get("managed_storage_root") if target else None
    if not root:
        return {
            "available": False,
            "root": None,
            "app_root": None,
            "volumes": [],
        }

    app_slug = str(
        app.get("catalog_name")
        or app.get("name")
        or app.get("id")
        or "app"
    ).strip().lower()

    app_root = f"{root.rstrip('/')}/{app_slug}"
    fields = requirements.get("configuration") or []
    by_path = {
        str(field.get("path") or ""): field
        for field in fields
    }

    volumes = []

    for field in fields:
        path = str(field.get("path") or "")

        if not (
            path.startswith("storage.")
            and path.endswith(".type")
            and field.get("default") == "ix_volume"
        ):
            continue

        storage_path = path[:-5]
        dataset_field = by_path.get(
            f"{storage_path}.ix_volume_config.dataset_name"
        ) or {}

        dataset_name = str(
            dataset_field.get("default")
            or storage_path.rsplit(".", 1)[-1]
        ).strip()

        if not dataset_name:
            continue

        volumes.append({
            "storage_path": storage_path,
            "dataset_name": dataset_name,
            "mode": "managed",
            "catalog_type": "ix_volume",
            "host_path": f"{app_root}/data/{dataset_name}",
            "create_on_install": True,
        })

    return {
        "available": True,
        "root": root,
        "app_root": app_root,
        "volumes": volumes,
    }


def build_install_plan(app, docker_hosts, requirements=None, preferred_vmid=None):
    requirements = requirements or {}

    candidates = []
    excluded = []

    for raw_host in docker_hosts:
        host = _host_profile(raw_host)

        if host["protected"]:
            excluded.append({
                "vmid": host["vmid"],
                "name": host["name"],
                "role": host["role"],
                "reason": host["protected_reason"],
            })
            continue

        score, reasons = _score_host(app, host)
        compatibility = _compatibility(requirements, host)

        candidates.append({
            "vmid": host["vmid"],
            "name": host["name"],
            "ip": host.get("ip"),
            "type": "lxc",
            "score": score,
            "managed_storage_root": host.get("managed_storage_root"),
            "platform_capabilities": host.get("capabilities") or [],
            "reasons": reasons,
            "compatibility": compatibility,
        })

    candidates.sort(
        key=lambda item: (
            not item["compatibility"]["compatible"],
            -item["score"],
            item["vmid"],
        )
    )

    compatible_candidates = [
        item
        for item in candidates
        if item["compatibility"]["compatible"]
    ]

    recommended = next(
        (item for item in compatible_candidates if preferred_vmid is not None and int(item["vmid"]) == int(preferred_vmid)),
        compatible_candidates[0] if compatible_candidates else None,
    )

    overall_status = (
        "READY"
        if recommended
        else "DEDICATED_HOST_REQUIRED"
    )

    managed_storage = _managed_storage_plan(
        app,
        requirements,
        recommended,
    )

    return {
        "status": overall_status,
        "app": {
            "id": app.get("id"),
            "catalog_name": app.get("catalog_name"),
            "name": app.get("name"),
            "title": app.get("title"),
            "train": app.get("train"),
            "app_version": app.get("app_version"),
            "catalog_version": app.get("catalog_version"),
            "human_version": app.get("human_version"),
            "categories": app.get("categories") or [],
            "capabilities": app.get("capabilities") or [],
            "run_as_context": app.get("run_as_context") or [],
        },
        "requirements": requirements,
        "recommended_target": recommended,
        "managed_storage": managed_storage,
        "placement_candidates": candidates,
        "excluded_targets": excluded,
        "advanced_targets": {
            "existing_vm": False,
            "new_lxc": False,
            "new_vm": False,
        },
    }
