import time


def build_protection_manifest(session):
    session_id=session.get("id")
    plan=session.get("plan") or {}
    protection=session.get("protection") or {}

    if not session_id:
        raise RuntimeError("Session id is unavailable.")

    if protection.get("status")!="READY":
        raise RuntimeError("Protection is not READY.")

    if protection.get("verified") is not True:
        raise RuntimeError("Protection is not verified.")

    actions=protection.get("actions") or []

    if not actions:
        raise RuntimeError(
            "Protection contains no verified actions."
        )

    if not all(
        action.get("verified") is True
        for action in actions
    ):
        raise RuntimeError(
            "Not all protection actions are verified."
        )

    original_images=protection.get(
        "original_images"
    ) or []

    if not original_images:
        raise RuntimeError(
            "Protection contains no original image identities."
        )

    for component in original_images:
        service=component.get("service")
        image=component.get("image")
        image_id=component.get("image_id")
        repo_digests=component.get("repo_digests")

        if not service or not image or not image_id:
            raise RuntimeError(
                "Protected image identity is incomplete."
            )

        if not image_id.startswith("sha256:"):
            raise RuntimeError(
                "Protected image ID is invalid."
            )

        if not isinstance(repo_digests,list):
            raise RuntimeError(
                "Protected image RepoDigests are invalid."
            )

        if component.get("verified") is not True:
            raise RuntimeError(
                "Protected image identity is not verified."
            )

    compose_file=plan.get("compose_file")

    if not compose_file:
        raise RuntimeError(
            "Compose file is unavailable."
        )

    return {
        "schema_version":2,
        "session_id":session_id,
        "created_at":int(time.time()),
        "vmid":session.get("vmid"),
        "app":session.get("app"),
        "installed":session.get("installed"),
        "target":session.get("target"),
        "compose":{
            "file":compose_file,
            "directory":plan.get("compose_dir"),
        },
        "original_images":original_images,
        "protection_actions":actions,
        "verified":True,
    }
