import shlex
import re
import json
import time
from app.image_variants import require_same_variant


def _run_remote(host,command,timeout=15):
    from app.remote import run
    return run(host,command,timeout)


def _phase(plan,phase_id):
    return next(
        (
            phase
            for phase in plan.get("phases",[])
            if phase.get("id")==phase_id
        ),
        None,
    )


def _check_compose_config(action,host):
    compose_file=action.get("compose_file")

    if not compose_file:
        raise RuntimeError("Compose file is unavailable.")

    command=(
        "sudo -n /usr/local/sbin/controlcenter-compose "
        "config-quiet "
        + shlex.quote(compose_file)
    )

    _run_remote(host,command)

    return {
        "id":"compose-config",
        "label":"Docker Compose configuration",
        "status":"OK",
        "detail":f"{compose_file} validated successfully.",
    }


def _check_version_match(action,host):
    compose_file=action.get("compose_file")
    installed=action.get("installed")
    target=action.get("target")
    expected=action.get("components") or []

    if not compose_file:
        raise RuntimeError("Compose file is unavailable.")

    if not installed or not target:
        raise RuntimeError("Version metadata is incomplete.")

    require_same_variant(installed, target)

    command=(
        "sudo -n /usr/local/sbin/controlcenter-compose "
        "config-images "
        + shlex.quote(compose_file)
    )

    images=[
        line.strip()
        for line in _run_remote(host,command).splitlines()
        if line.strip()
    ]

    expected_images=[
        component.get("image")
        for component in expected
        if component.get("image")
    ]

    if not expected_images:
        raise RuntimeError(
            "No versioned application image was identified."
        )

    missing=[
        image
        for image in expected_images
        if image not in images
    ]

    if missing:
        raise RuntimeError(
            "Configured image does not match running inventory: "
            + ", ".join(missing)
        )

    if target==installed:
        raise RuntimeError(
            "Target version is not newer than installed version."
        )

    for image in expected_images:
        candidate=image.rsplit(":",1)[0]+":"+target
        _run_remote(host, "docker manifest inspect "+shlex.quote(candidate)+" >/dev/null", timeout=60)

    return {
        "id":"version-match",
        "label":"Installed and target versions",
        "status":"OK",
        "detail":f"{installed} → {target}",
    }


def _update_compose_image_tag(action,host):
    compose_file=action.get("compose_file")
    components=action.get("components") or []
    old_version=action.get("from")
    new_version=action.get("to")

    if not compose_file:
        raise RuntimeError("Compose file is unavailable.")

    if not old_version or not new_version:
        raise RuntimeError("Version metadata is incomplete.")

    images=[
        component.get("image")
        for component in components
        if component.get("image")
    ]

    if not images:
        raise RuntimeError(
            "No versioned application image was identified."
        )

    require_same_variant(old_version, new_version)

    replacements=[]

    for image in images:
        if ":" not in image.rsplit("/",1)[-1]:
            raise RuntimeError(
                "Application image does not use an explicit tag."
            )

        current=image.rsplit(":",1)[-1]

        if current!=old_version:
            raise RuntimeError(
                f"Unexpected image tag in plan: {image}"
            )

        replacement=(
            image.rsplit(":",1)[0]
            + ":"
            + new_version
        )

        replacements.append(
            (image,replacement)
        )

    configured_before={
        line.strip()
        for line in _run_remote(
            host,
            "sudo -n /usr/local/sbin/controlcenter-compose "
            "config-images "
            + shlex.quote(compose_file),
        ).splitlines()
        if line.strip()
    }

    for old_image,new_image in replacements:
        if old_image not in configured_before:
            raise RuntimeError(
                "Original image is not configured: "
                + old_image
            )

        command=(
            "sudo /usr/local/sbin/controlcenter-compose-file "
            "replace-image "
            + shlex.quote(compose_file)
            + " "
            + shlex.quote(old_image)
            + " "
            + shlex.quote(new_image)
        )

        _run_remote(
            host,
            command,
            timeout=30,
        )

    _run_remote(
        host,
        "sudo -n /usr/local/sbin/controlcenter-compose "
        "config-quiet "
        + shlex.quote(compose_file),
        timeout=30,
    )

    configured_after={
        line.strip()
        for line in _run_remote(
            host,
            "sudo -n /usr/local/sbin/controlcenter-compose "
            "config-images "
            + shlex.quote(compose_file),
        ).splitlines()
        if line.strip()
    }

    missing=[
        new_image
        for _,new_image in replacements
        if new_image not in configured_after
    ]

    if missing:
        raise RuntimeError(
            "Updated image is not configured: "
            + ", ".join(missing)
        )

    stale=[
        old_image
        for old_image,_ in replacements
        if old_image in configured_after
    ]

    if stale:
        raise RuntimeError(
            "Original image remains configured after update: "
            + ", ".join(stale)
        )

    return {
        "type":"compose_image_tag",
        "status":"OK",
        "from":old_version,
        "to":new_version,
        "images":[
            {
                "from":old_image,
                "to":new_image,
            }
            for old_image,new_image in replacements
        ],
    }


def _update_compose_pull(action,host):
    compose_file=action.get("compose_file")
    services=action.get("services") or []

    if not compose_file:
        raise RuntimeError("Compose file is unavailable.")

    if not services:
        raise RuntimeError("No application services were identified.")

    command=(
        "sudo -n /usr/local/sbin/controlcenter-compose "
        "pull "
        + shlex.quote(compose_file)
        + " "
        + " ".join(shlex.quote(x) for x in services)
    )

    _run_remote(host,command,timeout=600)

    return {
        "type":"compose_pull",
        "status":"OK",
        "services":services,
    }


def _update_compose_up(action,host):
    compose_file=action.get("compose_file")
    services=action.get("services") or []

    if not compose_file:
        raise RuntimeError("Compose file is unavailable.")

    if not services:
        raise RuntimeError("No application services were identified.")

    command=(
        "sudo -n /usr/local/sbin/controlcenter-compose "
        "up "
        + shlex.quote(compose_file)
        + " "
        + " ".join(shlex.quote(x) for x in services)
    )

    _run_remote(host,command,timeout=180)

    return {
        "type":"compose_up",
        "status":"OK",
        "services":services,
    }


def _validate_container_running(action,host):
    compose_file=action.get("compose_file")
    services=action.get("services") or []

    if not compose_file:
        raise RuntimeError("Compose file is unavailable.")

    if not services:
        raise RuntimeError("No application services were identified.")

    results=[]

    for service in services:
        command=(
            "set -eu; "
            "CID=$(sudo -n /usr/local/sbin/controlcenter-compose "
            "ps-q "
            + shlex.quote(compose_file)
            + " "
            + shlex.quote(service)
            + "); "
            "test -n \"$CID\"; "
            "docker inspect -f "
            + shlex.quote("{{.State.Running}}")
            + " \"$CID\""
        )

        output=_run_remote(host,command,timeout=15).strip()

        if output.lower()!="true":
            raise RuntimeError(
                f"Container is not running: {service}"
            )

        results.append(service)

    return {
        "type":"container_running",
        "status":"OK",
        "services":results,
    }

def _validate_target_version(action,host):
    compose_file=action.get("compose_file")
    target=action.get("target")
    components=action.get("components") or []

    if not compose_file:
        raise RuntimeError("Compose file is unavailable.")

    if not target:
        raise RuntimeError("Target version is unavailable.")

    expected=[]

    for component in components:
        image=component.get("image")

        if not image or ":" not in image.rsplit("/",1)[-1]:
            continue

        expected.append(
            image.rsplit(":",1)[0]
            + ":"
            + target
        )

    if not expected:
        raise RuntimeError(
            "No target application image could be determined."
        )

    command=(
        "sudo -n /usr/local/sbin/controlcenter-compose "
        "config-images "
        + shlex.quote(compose_file)
    )

    configured=[
        line.strip()
        for line in _run_remote(host,command).splitlines()
        if line.strip()
    ]

    missing=[
        image
        for image in expected
        if image not in configured
    ]

    if missing:
        raise RuntimeError(
            "Target image is not configured: "
            + ", ".join(missing)
        )

    return {
        "type":"version_match",
        "status":"OK",
        "target":target,
        "images":expected,
    }


def _validate_forgejo_api(action,host):
    target=action.get("target")
    expected=re.match(r"^v?(\d+\.\d+\.\d+)", str(target or ""))
    if not expected:
        raise RuntimeError("Forgejo target version unavailable")
    service=action["services"][0]
    compose=shlex.quote(action["compose_file"])
    command=("CID=$(sudo -n /usr/local/sbin/controlcenter-compose ps-q "+compose+" "+shlex.quote(service)+"); "
             "test -n \"$CID\" && docker exec \"$CID\" wget -q -O - -T 5 http://127.0.0.1:3000/api/v1/version")
    deadline=time.monotonic()+90
    while True:
        try:
            version=str(json.loads(_run_remote(host,command,timeout=10)).get("version",""))
            if version.split("+",1)[0]==expected.group(1):
                return {"type":"forgejo_api","status":"OK","version":version}
        except Exception:
            pass
        if time.monotonic()>=deadline:
            raise RuntimeError("Forgejo API did not return expected version "+expected.group(1))
        time.sleep(3)


VERIFY_ACTIONS={
    "compose_config":_check_compose_config,
    "version_match":_check_version_match,
}


UPDATE_ACTIONS={
    "compose_image_tag":_update_compose_image_tag,
    "compose_pull":_update_compose_pull,
    "compose_up":_update_compose_up,
}


VALIDATE_ACTIONS={
    "forgejo_api":_validate_forgejo_api,
    "container_running":_validate_container_running,
    "version_match":_validate_target_version,
}


def run_verify(plan,host):
    phase=_phase(plan,"verify")

    if not phase:
        return {
            "status":"BLOCKED",
            "checks":[{
                "id":"verify-phase",
                "label":"Verification plan",
                "status":"BLOCKED",
                "detail":"Verify phase is unavailable.",
            }],
        }

    checks=[]

    for index,action in enumerate(phase.get("actions",[]),1):
        action_type=action.get("type")
        handler=VERIFY_ACTIONS.get(action_type)

        if not handler:
            checks.append({
                "id":f"verify-{index}",
                "label":action_type or "Unknown verification",
                "status":"BLOCKED",
                "detail":"No executor exists for this verification action.",
            })
            continue

        try:
            checks.append(handler(action,host))
        except Exception as exc:
            checks.append({
                "id":action_type,
                "label":(
                    action_type.replace("_"," ").title()
                    if action_type
                    else "Unknown verification"
                ),
                "status":"BLOCKED",
                "detail":str(exc),
            })

    blocked=any(
        check.get("status")!="OK"
        for check in checks
    )

    return {
        "status":"BLOCKED" if blocked else "READY",
        "checks":checks,
    }


def run_update(plan,host):
    phase=_phase(plan,"update")

    if not phase:
        return {
            "status":"FAILED",
            "actions":[],
            "error":"Update phase is unavailable.",
        }

    results=[]

    for index,action in enumerate(phase.get("actions",[]),1):
        action_type=action.get("type")
        handler=UPDATE_ACTIONS.get(action_type)

        if not handler:
            return {
                "status":"FAILED",
                "actions":results,
                "error":f"No update executor for {action_type}.",
            }

        try:
            result=handler(action,host)
            result["id"]=f"update-{index}"
            results.append(result)
        except Exception as exc:
            return {
                "status":"FAILED",
                "actions":results,
                "error":str(exc),
            }

    if not results:
        return {
            "status":"FAILED",
            "actions":[],
            "error":"Update plan contains no actions.",
        }

    return {
        "status":"UPDATED",
        "actions":results,
    }


def run_validate(plan,host):
    phase=_phase(plan,"validate")

    if not phase:
        return {
            "status":"FAILED",
            "checks":[],
            "error":"Validation phase is unavailable.",
        }

    results=[]

    for index,action in enumerate(phase.get("actions",[]),1):
        action_type=action.get("type")
        handler=VALIDATE_ACTIONS.get(action_type)

        if not handler:
            return {
                "status":"FAILED",
                "checks":results,
                "error":f"No validation executor for {action_type}.",
            }

        try:
            result=handler(action,host)
            result["id"]=f"validate-{index}"
            results.append(result)
        except Exception as exc:
            return {
                "status":"FAILED",
                "checks":results,
                "error":str(exc),
            }

    if not results:
        return {
            "status":"FAILED",
            "checks":[],
            "error":"Validation plan contains no actions.",
        }

    return {
        "status":"VALIDATED",
        "checks":results,
    }
