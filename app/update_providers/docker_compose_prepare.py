import json
import shlex
import time

from app.update_providers.immich_preflight import _run_remote


def prepare_radarr_backup(host, compose_file):
    started = time.time()

    script = r'''
import json
import os
import subprocess
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

config="/opt/media/radarr/config/config.xml"
backup_root="/opt/media/radarr/config/Backups"

root=ET.parse(config).getroot()
key=root.findtext("ApiKey")
if not key:
    raise SystemExit("ApiKey not found")

before=set()
for base, dirs, files in os.walk(backup_root):
    for name in files:
        if name.endswith(".zip"):
            before.add(os.path.join(base,name))

req=urllib.request.Request(
    "http://127.0.0.1:30025/api/v3/command",
    data=json.dumps({"name":"Backup"}).encode(),
    headers={
        "X-Api-Key":key,
        "Content-Type":"application/json"
    },
    method="POST"
)

with urllib.request.urlopen(req,timeout=10) as r:
    command=json.load(r)

command_id=command.get("id")
if not command_id:
    raise SystemExit("Backup command returned no id")

deadline=time.time()+120

while time.time() < deadline:
    time.sleep(1)
    req=urllib.request.Request(
        "http://127.0.0.1:30025/api/v3/command/%s" % command_id,
        headers={"X-Api-Key":key}
    )
    with urllib.request.urlopen(req,timeout=10) as r:
        state=json.load(r)

    status=str(state.get("status","")).lower()
    if status == "completed":
        break
    if status in ("failed","aborted"):
        raise SystemExit("Backup command "+status)
else:
    raise SystemExit("Backup command timeout")

after=[]
for base, dirs, files in os.walk(backup_root):
    for name in files:
        path=os.path.join(base,name)
        if name.endswith(".zip") and path not in before:
            after.append(path)

if len(after) != 1:
    raise SystemExit(
        "Expected exactly one new backup, found %d" % len(after)
    )

path=after[0]

with zipfile.ZipFile(path,"r") as z:
    bad=z.testzip()
    if bad:
        raise SystemExit("Invalid ZIP member: "+bad)

size=os.path.getsize(path)

print(json.dumps({
    "file":path,
    "size":size,
    "command_id":command_id
}))
'''

    output = _run_remote(
        host,
        "python3 - <<'PY'\n" + script + "\nPY",
        timeout=180
    )

    backup = json.loads(output.strip())

    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime())
    directory = "/home/controlcenter/update-backups/radarr"
    compose_backup = f"{directory}/compose-pre-update-{stamp}.yml"

    command = (
        f"mkdir -p {shlex.quote(directory)} && "
        f"cp -- {shlex.quote(compose_file)} "
        f"{shlex.quote(compose_backup)} && "
        f"test -s {shlex.quote(compose_backup)} && "
        f"docker compose -f {shlex.quote(compose_backup)} "
        f"config >/dev/null"
    )

    _run_remote(host, command, timeout=30)

    return {
        "ok": True,
        "provider": "docker-compose",
        "app": "radarr",
        "type": "radarr-native-backup",
        "file": backup["file"],
        "size": int(backup["size"]),
        "command_id": int(backup["command_id"]),
        "compose_backup": compose_backup,
        "elapsed": round(time.time() - started, 1),
        "verified": True
    }
