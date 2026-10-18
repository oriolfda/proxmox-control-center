import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from fastapi import Request

CONFIG_PATH = Path(os.environ.get("PCC_UPDATE_CONFIG", "/app/data/site/pcc-update.json"))
TOKEN_PATH = Path(os.environ.get("PCC_UPDATE_TOKEN", "/app/data/secrets/pcc-update-token"))
VERSION_PATH = Path(os.environ.get("PCC_VERSION_FILE", "/app/VERSION"))
HELPER_SOCKET = os.environ.get("PCC_UPDATER_SOCKET", "/run/pcc-updater/updater.sock")
UPDATE_STATE = Path("/app/data/pcc-update/last-update.json")
DEFAULT_REPO = "https://git.uriester.cat/Uriester/proxmox-control-center"


def current_version():
    try:
        return VERSION_PATH.read_text(encoding="utf-8").strip()
    except OSError:
        return "unknown"


def _config():
    data = {"repository": DEFAULT_REPO, "private": False, "auto_check": True}
    try:
        loaded = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            data.update(loaded)
    except (OSError, ValueError):
        pass
    data["token_configured"] = TOKEN_PATH.exists() and TOKEN_PATH.stat().st_size > 0
    return data


def _save_config(data, token_marker=None):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    public = {
        "repository": str(data.get("repository") or DEFAULT_REPO).rstrip("/"),
        "private": bool(data.get("private")),
        "auto_check": bool(data.get("auto_check", True)),
    }
    tmp = CONFIG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(public, indent=2) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, CONFIG_PATH)
    if token_marker is not None:
        TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
        if token_marker:
            tmp_token = TOKEN_PATH.with_suffix(".tmp")
            tmp_token.write_text(token_marker.strip() + "\n", encoding="utf-8")
            os.chmod(tmp_token, 0o600)
            os.replace(tmp_token, TOKEN_PATH)
        else:
            TOKEN_PATH.unlink(missing_ok=True)
    return _config()


def _repo_parts(url):
    match = re.match(r"^(https?://[^/]+)/([^/]+)/([^/]+?)(?:\.git)?/?$", str(url or "").strip())
    if not match:
        raise ValueError("URL de repositori no vàlida. Usa https://servidor/owner/repo.")
    return match.group(1), match.group(2), match.group(3)


def _request_json(url, token=None, timeout=8):
    headers = {"Accept": "application/json", "User-Agent": "Proxmox-Control-Center"}
    if token:
        headers["Authorization"] = f"token {token}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _latest_release(config):
    base, owner, repo = _repo_parts(config.get("repository"))
    token = TOKEN_PATH.read_text(encoding="utf-8").strip() if config.get("private") and TOKEN_PATH.exists() else None
    release = _request_json(f"{base}/api/v1/repos/{owner}/{repo}/releases/latest", token)
    version = str(release.get("tag_name") or "").strip()
    if not version:
        raise ValueError("La release més recent no té tag.")
    assets = release.get("assets") or []
    archive = next((a.get("browser_download_url") for a in assets if str(a.get("name") or "").endswith((".tar.gz", ".tgz"))), None)
    archive = archive or release.get("tarball_url")
    if not archive:
        archive = f"{base}/api/v1/repos/{owner}/{repo}/archive/{version}.tar.gz"
    return {"version": version, "url": archive, "name": release.get("name") or version, "published_at": release.get("published_at")}


def _version_key(value):
    nums = [int(x) for x in re.findall(r"\d+", str(value or ""))]
    return tuple(nums + [0] * (4 - len(nums)))[:4]


def _last_update():
    try:
        return json.loads(UPDATE_STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _helper_post(payload):
    import httpx
    transport = httpx.HTTPTransport(uds=HELPER_SOCKET)
    with httpx.Client(transport=transport, base_url="http://updater", timeout=1800.0) as client:
        response = client.post("/update", json=payload)
        response.raise_for_status()
        return response.json()


def register_self_update_routes(app):
    @app.get("/api/pcc-update/status")
    async def pcc_update_status(check: bool = True):
        config = _config()
        result = {"ok": True, "current": current_version(), "config": config, "last_update": _last_update()}
        if not check:
            return result
        try:
            latest = _latest_release(config)
            result["latest"] = latest
            result["update_available"] = _version_key(latest["version"]) > _version_key(result["current"])
        except Exception as exc:
            result["check_error"] = str(exc)[:400]
            result["update_available"] = False
        return result

    @app.put("/api/pcc-update/config")
    async def pcc_update_config(request: Request):
        body = await request.json()
        token = body.get("token") if "token" in body else None
        try:
            _repo_parts(body.get("repository") or DEFAULT_REPO)
            config = _save_config(body, token)
            return {"ok": True, "config": config}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    @app.post("/api/pcc-update/plan")
    async def pcc_update_plan():
        config = _config()
        try:
            latest = _latest_release(config)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        current = current_version()
        return {
            "ok": True,
            "plan": {
                "current": current,
                "target": latest["version"],
                "archive_url": latest["url"],
                "update_available": _version_key(latest["version"]) > _version_key(current),
                "steps": ["Descarregar i validar la release", "Crear backup del codi i configuració PCC", "Substituir només el codi; conservar .env i data", "Rebuild de Control Center i renderer", "Health check i rollback automàtic si falla", "Revisar els Managed App Hosts després del reinici"],
                "preserves": ["data", ".env", "Docker/Compose dels Managed Hosts", "aplicacions i dades dels Managed Hosts"],
            },
        }

    @app.post("/api/pcc-update/execute")
    async def pcc_update_execute():
        config = _config()
        try:
            latest = _latest_release(config)
            if _version_key(latest["version"]) <= _version_key(current_version()):
                return {"ok": False, "error": "No hi ha cap versió més nova disponible."}
            token = TOKEN_PATH.read_text(encoding="utf-8").strip() if config.get("private") and TOKEN_PATH.exists() else ""
            import asyncio
            result = await asyncio.to_thread(_helper_post, {"archive_url": latest["url"], "target_version": latest["version"], "token": token})
            return {"ok": True, "update": result}
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:500]}
