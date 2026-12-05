import time

from app.image_retention import retain_images

from app.update_providers.immich_preflight import (
    _run_remote,
    _inspect_immich,
    _container_health,
    _image_version
)


def execute_update(host, target_version):
    if target_version != "v3.2.2":
        raise RuntimeError(
            "Unsupported Immich target version"
        )

    before = _inspect_immich(host)

    server_before = _image_version(
        before["immich-server-1"]
    )
    ml_before = _image_version(
        before["immich-machine-learning-1"]
    )

    if (
        server_before != "v3.1.0"
        or ml_before != "v3.1.0"
    ):
        raise RuntimeError(
            "Expected Immich v3.1.0 before update"
        )

    _run_remote(
        host,
        "sudo -n /usr/local/sbin/"
        "immich-controlled-update v3.2.2",
        timeout=900
    )

    deadline = time.time() + 300
    last_states = {}
    server_after = None
    ml_after = None

    while time.time() < deadline:
        try:
            after = _inspect_immich(host)

            server_after = _image_version(
                after["immich-server-1"]
            )
            ml_after = _image_version(
                after["immich-machine-learning-1"]
            )

            last_states = {
                name: _container_health(obj)
                for name, obj in after.items()
            }

            if (
                server_after == target_version
                and ml_after == target_version
                and last_states.get(
                    "immich-server-1"
                ) == "healthy"
                and last_states.get(
                    "immich-machine-learning-1"
                ) == "healthy"
            ):
                return {
                    "ok": True,
                    "from_version": server_before,
                    "to_version": server_after,
                    "machine_learning_version": ml_after,
                    "states": last_states,
                    "verified": True,
                    "image_retention": retain_images(host, [
                        (before[name]["Config"]["Image"], after[name]["Config"]["Image"])
                        for name in ("immich-server-1", "immich-machine-learning-1")
                    ])
                }

        except Exception:
            pass

        time.sleep(5)

    raise RuntimeError(
        "Post-update validation timeout. "
        f"server={server_after}, "
        f"machine_learning={ml_after}, "
        f"states={last_states}"
    )
