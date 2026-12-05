import json
import shlex

from app.image_retention import retain_images

from app.update_providers.immich_preflight import _run_remote


RADARR_COMPOSE = "/opt/media/radarr/docker-compose.yml"
RADARR_SERVICE = "radarr"
RADARR_IMAGE = "ghcr.io/home-operations/radarr"
RADARR_BEFORE = "6.4.1.10545"
RADARR_TARGET = "6.4.4.10685"
RADARR_WRAPPER = "/usr/local/sbin/radarr-controlled-tag-update"


def execute_radarr_update(host, compose_backup):
    compose = shlex.quote(RADARR_COMPOSE)
    service = shlex.quote(RADARR_SERVICE)
    old_image = f"{RADARR_IMAGE}:{RADARR_BEFORE}"
    new_image = f"{RADARR_IMAGE}:{RADARR_TARGET}"

    images = _run_remote(
        host,
        f"docker compose -f {compose} config --images",
        timeout=30
    ).splitlines()

    if images.count(old_image) != 1:
        raise RuntimeError(
            "Current Radarr image does not match expected version"
        )

    _run_remote(
        host,
        f"docker manifest inspect {shlex.quote(new_image)} >/dev/null",
        timeout=60
    )

    _run_remote(
        host,
        f"sudo -n {RADARR_WRAPPER} apply",
        timeout=30
    )

    try:
        _run_remote(
            host,
            f"docker compose -f {compose} pull {service}",
            timeout=600
        )

        _run_remote(
            host,
            f"docker compose -f {compose} up -d --no-deps {service}",
            timeout=180
        )
    except Exception:
        _run_remote(
            host,
            f"sudo -n {RADARR_WRAPPER} restore "
            f"{shlex.quote(compose_backup)}",
            timeout=30
        )
        raise

    validation_script = r'''
import json
import time
import urllib.request
import xml.etree.ElementTree as ET

key=ET.parse(
    "/opt/media/radarr/config/config.xml"
).getroot().findtext("ApiKey")

if not key:
    raise SystemExit("ApiKey not found")

deadline=time.time()+120
last_error=None

while time.time() < deadline:
    try:
        req=urllib.request.Request(
            "http://127.0.0.1:30025/api/v3/system/status",
            headers={"X-Api-Key":key}
        )
        with urllib.request.urlopen(req,timeout=5) as r:
            data=json.load(r)

        version=str(data.get("version",""))
        if version=="6.4.4.10685":
            print(json.dumps({
                "version":version,
                "appName":data.get("appName","Radarr")
            }))
            break

        last_error="Unexpected version: "+version
    except Exception as e:
        last_error=type(e).__name__

    time.sleep(2)
else:
    raise SystemExit(
        "Post-update validation failed: "+str(last_error)
    )
'''

    output = _run_remote(
        host,
        "python3 - <<'PY'\n" + validation_script + "\nPY",
        timeout=150
    )

    result=json.loads(output.strip())

    return {
        "ok": True,
        "provider": "docker-compose",
        "app": "radarr",
        "before": RADARR_BEFORE,
        "after": result["version"],
        "verified": True,
        "image_retention": retain_images(host, [(old_image, new_image)])
    }
