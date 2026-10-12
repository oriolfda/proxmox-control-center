import time
import httpx

REPO_RAW = "https://raw.githubusercontent.com/truenas/apps/master"
CACHE_TTL = 900

_cache = {}


def _artifact_base(entry):
    train = str(entry.get("train") or "").strip()
    name = str(entry.get("catalog_name") or "").strip()
    version = str(
        entry.get("latest_version")
        or entry.get("catalog_version")
        or entry.get("version")
        or ""
    ).strip()

    if not train or not name or not version:
        raise ValueError("Catalog entry without train, catalog_name or version")

    return f"{REPO_RAW}/trains/{train}/{name}/{version}"


async def load_install_artifacts(entry, force=False):
    train = str(entry.get("train") or "").strip()
    name = str(entry.get("catalog_name") or "").strip()
    version = str(
        entry.get("latest_version")
        or entry.get("catalog_version")
        or entry.get("version")
        or ""
    ).strip()

    cache_key = f"{train}:{name}:{version}"
    now = time.time()

    cached = _cache.get(cache_key)
    if (
        not force
        and cached
        and now - cached["loaded_at"] < CACHE_TTL
    ):
        return cached["data"]

    base = _artifact_base(entry)

    files = {
        "app_yaml": "app.yaml",
        "questions_yaml": "questions.yaml",
        "ix_values_yaml": "ix_values.yaml",
        "compose_template": "templates/docker-compose.yaml",
    }

    result = {
        "source": "truenas-apps",
        "train": train,
        "catalog_name": name,
        "version": version,
        "base": base,
        "files": {},
    }

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(15.0),
        follow_redirects=True,
        headers={"User-Agent": "URIester-Control-Center"},
    ) as client:
        for key, relative_path in files.items():
            response = await client.get(f"{base}/{relative_path}")

            if response.status_code == 404:
                result["files"][key] = {
                    "path": relative_path,
                    "available": False,
                    "content": None,
                }
                continue

            response.raise_for_status()

            result["files"][key] = {
                "path": relative_path,
                "available": True,
                "content": response.text,
            }

    _cache[cache_key] = {
        "loaded_at": now,
        "data": result,
    }

    return result


async def load_install_bundle(entry):
    train = str(entry.get("train") or "").strip()
    name = str(entry.get("catalog_name") or "").strip()
    version = str(
        entry.get("latest_version")
        or entry.get("catalog_version")
        or entry.get("version")
        or ""
    ).strip()

    if not train or not name or not version:
        raise ValueError("Catalog entry without train, catalog_name or version")

    api_url = (
        "https://api.github.com/repos/truenas/apps/contents/"
        f"trains/{train}/{name}/{version}"
    )

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(30.0),
        follow_redirects=True,
        headers={
            "User-Agent": "URIester-Control-Center",
            "Accept": "application/vnd.github+json",
        },
    ) as client:
        response = await client.get(api_url)
        response.raise_for_status()
        root = response.json()

        if not isinstance(root, list):
            raise ValueError("Unexpected TrueNAS application bundle response")

        files = {}

        async def walk(items, prefix=""):
            for item in items:
                item_type = item.get("type")
                item_name = str(item.get("name") or "")
                relative = f"{prefix}/{item_name}".lstrip("/")

                if item_type == "dir":
                    child = await client.get(item["url"])
                    child.raise_for_status()
                    await walk(child.json(), relative)
                    continue

                if item_type != "file":
                    continue

                download_url = item.get("download_url")
                if not download_url:
                    continue

                content = await client.get(download_url)
                content.raise_for_status()
                files[relative] = content.text

        await walk(root)

    return {
        "source": "truenas-apps",
        "train": train,
        "catalog_name": name,
        "version": version,
        "files": files,
    }
