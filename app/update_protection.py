import os
import shlex
import time
from app.update_executor import _run_remote
from app.protection_capabilities import run_capability


def _compose_backup(action,host,session_id):
    import os
    import shlex

    compose_file=action.get("compose_file")

    if not compose_file:
        raise RuntimeError(
            "Compose file is unavailable."
        )

    backup_root="/home/controlcenter/update-backups"
    backup_dir=backup_root.rstrip("/")+"/"+str(session_id)

    filename=os.path.basename(compose_file)

    if not filename:
        raise RuntimeError(
            "Compose filename is unavailable."
        )

    backup_file=backup_dir.rstrip("/")+"/"+filename

    command=(
        "set -eu; "
        "mkdir -p "+shlex.quote(backup_dir)+"; "
        "test -r "+shlex.quote(compose_file)+"; "
        "cp -- "+shlex.quote(compose_file)+" "
        +shlex.quote(backup_file)+"; "
        "test -s "+shlex.quote(backup_file)+"; "
        "cmp -s -- "+shlex.quote(compose_file)+" "
        +shlex.quote(backup_file)+"; "
        "SIZE=$(stat -c '%s' "+shlex.quote(backup_file)+"); "
        "SHA256=$(sha256sum "+shlex.quote(backup_file)+" | awk '{print $1}'); "
        "printf '%s %s\\n' \"$SIZE\" \"$SHA256\""
    )

    output=_run_remote(host,command).strip().split()
    if len(output)!=2:
        raise RuntimeError(
            "Compose backup verification returned invalid metadata."
        )

    size=int(output[0])
    sha256=output[1]

    if size<=0:
        raise RuntimeError(
            "Compose backup is empty."
        )

    return {
        "type":"compose_backup",
        "status":"VERIFIED",
        "verified":True,
        "source":compose_file,
        "backup":backup_file,
        "size":size,
        "sha256":sha256,
    }

def _capability(action,host,session_id):
    capability=action.get("type")

    if not capability:
        raise RuntimeError(
            "Protection capability type is unavailable."
        )

    result=run_capability(
        capability,
        action,
        host,
        session_id,
    )

    if not isinstance(result,dict):
        raise RuntimeError(
            "Protection capability returned an invalid result."
        )

    result.setdefault("type",capability)

    return result


ACTIONS={
    "compose_backup":_compose_backup,
    "http_api_backup":_capability,
}


def run_protection(plan,host,session_id):
    phase=next(
        (p for p in plan.get("phases",[]) if p.get("id")=="protect"),
        None,
    )

    if not phase:
        return {
            "status":"BLOCKED",
            "actions":[],
            "error":"Protection phase is unavailable.",
        }

    results=[]

    for index,action in enumerate(phase.get("actions",[]),1):
        action_type=action.get("type")
        handler=ACTIONS.get(action_type)

        if not handler:
            return {
                "status":"BLOCKED",
                "actions":results,
                "error":f"No protection executor for {action_type}.",
            }

        try:
            result=handler(action,host,session_id)
            result["id"]=f"protection-{index}"
            results.append(result)
        except Exception as exc:
            return {
                "status":"BLOCKED",
                "actions":results,
                "error":str(exc),
            }

    if not results:
        return {
            "status":"BLOCKED",
            "actions":[],
            "error":"Protection plan contains no actions.",
        }

    if not all(x.get("verified") is True for x in results):
        return {
            "status":"BLOCKED",
            "actions":results,
            "error":"Protection verification failed.",
        }

    try:
        original_images=capture_image_identity(
            plan,
            host,
        )
    except Exception as exc:
        return {
            "status":"BLOCKED",
            "actions":results,
            "error":str(exc),
        }

    if not original_images:
        return {
            "status":"BLOCKED",
            "actions":results,
            "error":"No protected image identities were captured.",
        }

    if not all(
        image.get("verified") is True
        for image in original_images
    ):
        return {
            "status":"BLOCKED",
            "actions":results,
            "error":"Image identity verification failed.",
        }

    return {
        "status":"READY",
        "actions":results,
        "original_images":original_images,
        "verified":True,
    }


def capture_image_identity(plan,host):
    import json
    import shlex

    compose_file=plan.get("compose_file")
    components=plan.get("components") or []

    if not compose_file:
        raise RuntimeError(
            "Compose file is unavailable for image protection."
        )

    if not components:
        raise RuntimeError(
            "No components are available for image protection."
        )

    protected=[]

    for component in components:
        service=component.get("service")
        image=component.get("image")

        if not service or not image:
            raise RuntimeError(
                "Image protection metadata is incomplete."
            )

        command=(
            "set -eu; "
            "CID=$(sudo -n /usr/local/sbin/controlcenter-compose "
            "ps-q "
            + shlex.quote(compose_file)
            + " "
            + shlex.quote(service)
            + "); "
            "test -n \"$CID\"; "
            "IMAGE_ID=$(docker image inspect "
            + shlex.quote(image)
            + " --format '{{.Id}}'); "
            "CONTAINER_IMAGE_ID=$(docker inspect \"$CID\" --format '{{.Image}}'); "
            "test -n \"$IMAGE_ID\"; "
            "test -n \"$CONTAINER_IMAGE_ID\"; "
            "test \"$IMAGE_ID\" = \"$CONTAINER_IMAGE_ID\"; "
            "DIGESTS=$(docker image inspect "
            + shlex.quote(image)
            + " --format '{{json .RepoDigests}}'); "
            "printf '%s\\n%s\\n%s\\n' "
            "\"$IMAGE_ID\" \"$CONTAINER_IMAGE_ID\" \"$DIGESTS\""
        )

        lines=_run_remote(
            host,
            command,
        ).splitlines()

        if len(lines)!=3:
            raise RuntimeError(
                "Image identity returned invalid metadata."
            )

        image_id=lines[0].strip()
        container_image_id=lines[1].strip()

        if not image_id or not container_image_id:
            raise RuntimeError(
                "Image identity is empty."
            )

        if image_id!=container_image_id:
            raise RuntimeError(
                "Running container image does not match expected image."
            )

        repo_digests=json.loads(
            lines[2]
        )

        if not isinstance(repo_digests,list):
            raise RuntimeError(
                "Image RepoDigests metadata is invalid."
            )

        protected.append({
            "service":service,
            "image":image,
            "tag":component.get("tag"),
            "image_id":image_id,
            "repo_digests":repo_digests,
            "verified":True,
        })

    return protected
