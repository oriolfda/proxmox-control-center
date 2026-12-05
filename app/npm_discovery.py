"""Read-only NPM inventory from local SQLite or existing managed Docker hosts."""
import json
import os
import shlex
import sqlite3
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from app.remote import run

QUERY = """SELECT id, domain_names, forward_scheme, forward_host, forward_port,
enabled, certificate_id, (SELECT expires_on FROM certificate WHERE certificate.id = proxy_host.certificate_id AND certificate.is_deleted = 0) AS certificate_expires_on FROM proxy_host WHERE is_deleted = 0 ORDER BY id"""
READER = """import sqlite3,json,sys,pathlib
from contextlib import closing
with closing(sqlite3.connect(pathlib.Path(sys.argv[1]).as_uri()+'?mode=ro',uri=True,timeout=3)) as db:
    db.row_factory=sqlite3.Row
    print(json.dumps([dict(row) for row in db.execute(sys.argv[2])]))
"""
_lock = threading.Lock()
_cache = {}

def read_local(path):
    with closing(sqlite3.connect(Path(path).absolute().as_uri()+"?mode=ro", uri=True, timeout=3)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(QUERY)]

def discover_host(host):
    found = []
    try:
        lines = run(host, "docker ps --format '{{json .}}'", timeout=8).splitlines()
        for line in lines:
            item = json.loads(line)
            if "nginx-proxy-manager" not in item.get("Image", "").lower():
                continue
            candidate = {"host": host.get("ip"), "container": item.get("Names")}
            found.append(candidate)
            try:
                mounts = json.loads(run(host, "docker inspect --format '{{json .Mounts}}' " + shlex.quote(item["ID"]), timeout=8))
                mount = next(m for m in mounts if m.get("Destination") == "/data" and m.get("Source"))
                path = os.path.join(mount["Source"], "database.sqlite")
                command = "python3 -c " + shlex.quote(READER) + " " + shlex.quote(path) + " " + shlex.quote(QUERY)
                candidate["rows"] = json.loads(run(host, command, timeout=8))
            except Exception:
                candidate["error"] = "sqlite_unavailable"
        return found
    except Exception:
        return found

def snapshot(site):
    config = site.provider_config("npm")
    hosts = site.legacy_docker_hosts()
    key = repr((config, [(h.get("ip"), h.get("credential_refs"), h.get("endpoints")) for h in hosts]))
    with _lock:
        if _cache.get("key") == key and time.monotonic() - _cache.get("time", 0) < 30:
            return _cache["result"]
        path = config.get("sqlite_path")
        result = None
        if path:
            try:
                result = {"configured": True, "available": True, "rows": read_local(path), "source": "local"}
            except Exception:
                pass
        if result is None:
            with ThreadPoolExecutor(max_workers=6) as pool:
                candidates = [item for group in pool.map(discover_host, hosts) for item in group]
            if len(candidates) == 1 and "rows" in candidates[0]:
                result = {"configured": True, "available": True, "source": candidates[0]["host"], "rows": candidates[0]["rows"]}
            else:
                result = {"configured": bool(candidates or path), "available": False, "rows": [], "reason": "multiple_sources" if len(candidates)>1 else "sqlite_unavailable" if candidates or path else "not_detected"}
        _cache.update(key=key, time=time.monotonic(), result=result)
        return result
