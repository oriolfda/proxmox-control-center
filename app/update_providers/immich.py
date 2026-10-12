import re
import time
import httpx
from app.update_providers.immich_rules import evaluate_official_rules
from app.update_providers.immich_issues import find_known_issues

TRUENAS_VERSIONS = (
    "https://raw.githubusercontent.com/truenas/apps/master/"
    "trains/community/immich/app_versions.json"
)

IMMICH_RELEASES = (
    "https://api.github.com/repos/immich-app/immich/releases"
)

CACHE_TTL = 900
_cache = {}


def version_tuple(value):
    if not value:
        return None

    match = re.match(
        r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$",
        str(value).strip()
    )

    if not match:
        return None

    return tuple(int(x) for x in match.groups())


def component_version(item):
    versions = []

    for component in item.get("components", []):
        image = component.get("image", "")

        if (
            "immich-server:" in image
            or "immich-machine-learning:" in image
        ):
            tag = image.rsplit(":", 1)[-1]
            parsed = version_tuple(tag)

            if parsed:
                versions.append(tag)

    if not versions:
        return None

    unique = sorted(set(versions))

    if len(unique) != 1:
        return {
            "version": None,
            "consistent": False,
            "versions": unique
        }

    return {
        "version": unique[0],
        "consistent": True,
        "versions": unique
    }


async def fetch_json(url):
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(10.0),
        follow_redirects=True
    ) as client:
        response = await client.get(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "URIester-Control-Center"
            }
        )
        response.raise_for_status()
        return response.json()


async def truenas_latest():
    data = await fetch_json(TRUENAS_VERSIONS)

    rows = []

    for package in data.values():
        metadata = package.get("app_metadata", {})
        app_version = metadata.get("app_version")
        parsed = version_tuple(app_version)

        if parsed:
            rows.append((parsed, package))

    if not rows:
        return None

    _, package = max(rows, key=lambda x: x[0])
    metadata = package.get("app_metadata", {})

    return {
        "package_version": package.get("version"),
        "app_version": metadata.get("app_version"),
        "human_version": package.get("human_version"),
        "supported": package.get("supported"),
        "healthy": package.get("healthy"),
        "last_update": package.get("last_update"),
        "changelog_url": metadata.get("changelog_url")
    }


async def upstream_releases():
    data = await fetch_json(IMMICH_RELEASES)

    releases = []

    for release in data:
        if release.get("draft") or release.get("prerelease"):
            continue

        tag = release.get("tag_name")
        parsed = version_tuple(tag)

        if not parsed:
            continue

        releases.append({
            "version": tag,
            "parsed": parsed,
            "name": release.get("name"),
            "published_at": release.get("published_at"),
            "url": release.get("html_url"),
            "notes": release.get("body") or ""
        })

    releases.sort(key=lambda x: x["parsed"])

    return releases


def analyse_release(release):
    notes = release.get("notes") or ""
    lower = notes.lower()

    signals = []

    keywords = {
        "breaking": [
            "breaking change",
            "breaking changes"
        ],
        "migration": [
            "migration",
            "migrate"
        ],
        "database": [
            "database",
            "postgres",
            "postgresql"
        ],
        "deprecation": [
            "deprecated",
            "deprecation"
        ],
        "warning": [
            "warning",
            "important"
        ],
        "upgrade": [
            "upgrade",
            "upgrading"
        ]
    }

    for kind, words in keywords.items():
        if any(word in lower for word in words):
            signals.append(kind)

    # Detectem frases que poden indicar un salt intermedi obligatori.
    #
    # IMPORTANT:
    # això és detecció conservadora, no una autorització automàtica
    # de cap upgrade.
    required_patterns = [
        r"(?:must|need to|required to)\s+(?:first\s+)?"
        r"(?:upgrade|update)\s+to\s+(v?\d+\.\d+(?:\.\d+)?)",

        r"(?:upgrade|update)\s+to\s+"
        r"(v?\d+\.\d+(?:\.\d+)?)\s+first",

        r"(?:must|need to|required to)\s+(?:be|run|have run)\s+"
        r"(v?\d+\.\d+(?:\.\d+)?)"
    ]

    required_version = None

    for pattern in required_patterns:
        match = re.search(pattern, lower, re.IGNORECASE)

        if match:
            required_version = match.group(1)

            if not required_version.startswith("v"):
                required_version = "v" + required_version

            break

    return {
        "signals": sorted(set(signals)),
        "requires_review": bool(signals),
        "required_intermediate_version": required_version
    }


def analyse_path(installed, releases):
    current = version_tuple(installed)

    if not current:
        return {
            "latest": None,
            "path": [],
            "direct_upgrade": "unknown",
            "next_safe_version": None
        }

    newer = [
        release for release in releases
        if release["parsed"] > current
    ]

    if not newer:
        return {
            "latest": installed,
            "path": [],
            "direct_upgrade": True,
            "next_safe_version": installed
        }

    path = []
    required_stops = []

    for release in newer:
        analysis = analyse_release(release)
        required = analysis["required_intermediate_version"]

        if required:
            required_parsed = version_tuple(required)

            if (
                required_parsed
                and required_parsed > current
                and required_parsed <= newer[-1]["parsed"]
            ):
                required_stops.append(required)

        path.append({
            "version": release["version"],
            "name": release["name"],
            "published_at": release["published_at"],
            "url": release["url"],
            "notes": release.get("notes", ""),
            "signals": analysis["signals"],
            "requires_review": analysis["requires_review"],
            "required_stop": required
        })

    # Una obligació explícita trobada a les notes BLOQUEJA
    # el salt directe.
    #
    # L'absència d'una obligació NO demostra que sigui segur.
    if required_stops:
        required_stops.sort(key=version_tuple)

        return {
            "latest": newer[-1]["version"],
            "path": path,
            "direct_upgrade": False,
            "next_safe_version": required_stops[0]
        }

    return {
        "latest": newer[-1]["version"],
        "path": path,
        "direct_upgrade": "unknown",
        "next_safe_version": None
    }


async def assess(item):
    cache_key = (
        item.get("ct"),
        item.get("name"),
        tuple(
            c.get("image", "")
            for c in item.get("components", [])
        )
    )

    cached = _cache.get(cache_key)

    if cached and time.time() - cached["time"] < CACHE_TTL:
        return cached["data"]

    installed = component_version(item)

    if not installed:
        return {
            "provider": "immich",
            "status": "unknown",
            "reason": "No s'ha pogut determinar la versió instal·lada."
        }

    if not installed["consistent"]:
        return {
            "provider": "immich",
            "status": "warning",
            "installed": installed,
            "reason": (
                "Els components d'Immich no utilitzen "
                "la mateixa versió."
            )
        }

    truenas = await truenas_latest()
    releases = await upstream_releases()

    path = analyse_path(
        installed["version"],
        releases
    )

    known_issues = await find_known_issues(
        installed["version"],
        path["path"]
    )

    official_rules = evaluate_official_rules(
        installed["version"],
        path["latest"]
    )

    direct_upgrade = path["direct_upgrade"]
    next_safe_version = path["next_safe_version"]

    # Les regles oficials tenen prioritat sobre les heurístiques
    # extretes de les release notes.
    blocking_rules = [
        rule for rule in official_rules
        if rule.get("type") == "required_intermediate"
    ]

    if blocking_rules:
        direct_upgrade = False

        required_versions = [
            rule.get("required_version")
            for rule in blocking_rules
            if version_tuple(rule.get("required_version"))
        ]

        if required_versions:
            required_versions.sort(key=version_tuple)
            next_safe_version = required_versions[0]

    result = {
        "provider": "immich",
        "status": "ok",
        "installed": installed["version"],
        "latest": path["latest"],
        "update_available": (
            version_tuple(path["latest"])
            > version_tuple(installed["version"])
        ),
        "next_safe_version": next_safe_version,
        "direct_upgrade": direct_upgrade,
        "official_rules": official_rules,
        "known_issues": known_issues,
        "path": path["path"],
        "truenas": truenas,
        "warnings": [],
        "preflight": {
            "status": "not_run"
        }
    }

    for rule in blocking_rules:
        result["warnings"].append({
            "severity": rule.get("severity", "critical"),
            "code": rule.get("id", "OFFICIAL_UPGRADE_RULE"),
            "authority": rule.get("authority", "official"),
            "message": rule.get("message"),
            "source_url": rule.get("source_url"),
            "required_version": rule.get("required_version")
        })

    for issue in known_issues:
        if issue.get("state") != "open":
            continue

        result["warnings"].append({
            "severity": issue.get("severity", "warning"),
            "code": "UPSTREAM_UPGRADE_ISSUE",
            "authority": "upstream_issue",
            "message": issue.get("title"),
            "source_url": issue.get("url"),
            "issue_number": issue.get("number"),
            "relevance": issue.get("relevance"),
            "blocks_upgrade": False
        })

    if (
        result["update_available"]
        and result["direct_upgrade"] == "unknown"
    ):
        result["warnings"].append({
            "severity": "review",
            "code": "UPGRADE_PATH_UNVERIFIED",
            "authority": "system",
            "message": (
                "Existeix una versió més nova, però encara "
                "no s'ha verificat que el salt directe sigui segur."
            )
        })

    _cache[cache_key] = {
        "time": time.time(),
        "data": result
    }

    return result
