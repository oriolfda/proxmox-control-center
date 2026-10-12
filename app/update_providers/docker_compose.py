import re
import shlex
import subprocess
import httpx

CACHE_TTL = 900
_cache = {}

APPS = {
    "radarr": {
        "repository": "Radarr/Radarr",
        "image_contains": "/radarr:",
    },
}


def version_tuple(value):
    if not value:
        return None
    match = re.match(
        r"^v?(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?(?:[-+].*)?$",
        str(value).strip()
    )
    if not match:
        return None
    return tuple(int(x or 0) for x in match.groups())


def installed_version(item, config):
    versions = []
    for component in item.get("components", []):
        image = component.get("image", "")
        if config["image_contains"] not in image:
            continue
        tag = image.rsplit(":", 1)[-1]
        if version_tuple(tag):
            versions.append(tag)

    versions = sorted(set(versions))

    if len(versions) != 1:
        return None

    return versions[0]


async def latest_release(repository):
    url = f"https://api.github.com/repos/{repository}/releases/latest"

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(10.0),
        follow_redirects=True
    ) as client:
        response = await client.get(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "URIester-Control-Center"
            }
        )
        response.raise_for_status()
        release = response.json()

    return {
        "version": release.get("tag_name"),
        "name": release.get("name"),
        "published_at": release.get("published_at"),
        "url": release.get("html_url"),
        "notes": release.get("body") or "",
    }


async def assess(item):
    name = item.get("name")
    config = APPS.get(name)

    if not config:
        return {
            "supported": False,
            "provider": "docker-compose",
        }

    installed = installed_version(item, config)

    if not installed:
        return {
            "supported": True,
            "provider": "docker-compose",
            "status": "UNKNOWN",
            "installed": None,
            "latest": None,
            "update_available": None,
            "warnings": [
                "Unable to determine installed version from container image."
            ],
        }

    release = await latest_release(config["repository"])
    latest = release.get("version")

    installed_parsed = version_tuple(installed)
    latest_parsed = version_tuple(latest)

    update_available = None
    if installed_parsed and latest_parsed:
        update_available = latest_parsed > installed_parsed

    return {
        "supported": True,
        "provider": "docker-compose",
        "status": "UPDATE_AVAILABLE" if update_available else "CURRENT",
        "installed": installed,
        "latest": latest,
        "update_available": update_available,
        "direct_upgrade": None,
        "compose_dir": item.get("compose_dir"),
        "compose_file": item.get("compose_file"),
        "release": release,
        "warnings": [],
    }


def _run_remote(host, command, timeout=15):
    from app.main import SSH_KEY

    if not host:
        raise RuntimeError("Host metadata is unavailable.")

    if host.get("local"):
        cmd = ["sh", "-lc", command]
    else:
        cmd = [
            "ssh",
            "-i", SSH_KEY,
            "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=3",
            "-o", "StrictHostKeyChecking=yes",
            "-o", "UpdateHostKeys=no",
            f"controlcenter@{host['ip']}",
            command
        ]

    r = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout
    )

    if r.returncode != 0:
        raise RuntimeError(
            r.stderr.strip()
            or r.stdout.strip()
            or "Remote command failed"
        )

    return r.stdout.strip()


async def run_preflight(assessment, host=None):
    checks = []

    installed = assessment.get("installed")
    latest = assessment.get("latest")

    checks.append({
        "id": "installed-version",
        "label": "Installed version detected",
        "status": "OK" if installed else "BLOCKED",
        "detail": installed or "Installed version could not be determined.",
    })

    checks.append({
        "id": "latest-version",
        "label": "Latest release detected",
        "status": "OK" if latest else "BLOCKED",
        "detail": latest or "Latest release could not be determined.",
    })

    checks.append({
        "id": "compose-metadata",
        "label": "Docker Compose deployment discovered",
        "status": (
            "OK"
            if assessment.get("compose_dir")
            and assessment.get("compose_file")
            else "BLOCKED"
        ),
        "detail": assessment.get("compose_file")
        or "Compose metadata is incomplete.",
    })

    upgrade_status = "BLOCKED"
    upgrade_detail = "Upgrade path could not be verified."

    try:
        compose_file = assessment.get("compose_file")
        installed_parsed = version_tuple(installed)
        latest_parsed = version_tuple(latest)

        if not compose_file:
            raise RuntimeError("Compose file metadata is missing.")

        if not installed_parsed or not latest_parsed:
            raise RuntimeError("Version format could not be validated.")

        if latest_parsed <= installed_parsed:
            raise RuntimeError(
                "Latest release is not newer than the installed version."
            )

        command = (
            "docker compose -f "
            + shlex.quote(compose_file)
            + " config --images"
        )

        images = _run_remote(host, command).splitlines()

        matching = [
            image.strip()
            for image in images
            if "/radarr:" in image.lower()
        ]

        if len(matching) != 1:
            raise RuntimeError(
                "Expected exactly one Radarr image in Docker Compose."
            )

        compose_tag = matching[0].rsplit(":", 1)[-1]

        if compose_tag != installed:
            raise RuntimeError(
                "Compose image tag does not match the running version."
            )

        upgrade_status = "OK"
        upgrade_detail = (
            f"Explicit Docker image tag {installed} verified; "
            f"direct upgrade to {latest} is valid."
        )

    except Exception as exc:
        upgrade_detail = str(exc)

    checks.append({
        "id": "upgrade-policy",
        "label": "Upgrade path validation",
        "status": upgrade_status,
        "detail": upgrade_detail,
    })

    blocked = any(
        check["status"] in ("BLOCKED", "MANUAL")
        for check in checks
    )

    return {
        "status": "BLOCKED" if blocked else "READY",
        "checks": checks,
    }
