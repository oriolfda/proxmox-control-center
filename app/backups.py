"""Read-only backup inventory. Missing evidence is not proof of missing backups."""
import asyncio
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

def ids(value):
    return {int(x) for x in re.findall(r"\d+", str(value or ""))}

def coverage_for(guest, jobs, complete=True):
    matches, excluded, uncertain = [], [], False
    for job in jobs:
        if str(job.get("enabled", 1)) == "0" or job.get("node") not in (None, "", guest.get("node")):
            continue
        if guest["vmid"] in ids(job.get("exclude")):
            excluded.append(job)
        elif guest["vmid"] in ids(job.get("vmid")) or str(job.get("all", 0)) == "1":
            matches.append(job)
        elif job.get("pool"):
            uncertain = True
    if matches:
        return "Programat"
    if uncertain or not complete:
        return "No verificat"
    return "Exclòs" if excluded else "Sense programació detectada"

async def discover(get):
    errors = {}
    async def query(label, path, params=None):
        try:
            return await get(path, params) or []
        except Exception:
            errors[label] = "Consulta no disponible"
            return []
    jobs, guests, replication, nodes = await asyncio.gather(
        query("Programació", "/cluster/backup"),
        query("Inventari", "/cluster/resources", {"type":"vm"}),
        query("Replicacions", "/cluster/replication"),
        query("Nodes", "/nodes"),
    )
    storages, tasks, copies = [], [], {}
    copies_by_storage = {}
    for node in nodes:
        name = node["node"]
        history, storage = await asyncio.gather(
            query("Historial "+name, f"/nodes/{name}/tasks", {"typefilter":"vzdump","limit":100}),
            query("Storage "+name, f"/nodes/{name}/storage", {"content":"backup"}),
        )
        tasks.extend(dict(x, node=name) for x in history)
        for st in storage:
            storages.append(dict(st, node=name))
            if not st.get("active"):
                continue
            volumes = await query("Còpies "+name+"/"+st["storage"], f"/nodes/{name}/storage/{st['storage']}/content", {"content":"backup"})
            for volume in volumes:
                vmid = volume.get("vmid")
                if vmid is None:
                    match = re.search(r"(?:vzdump-(?:qemu|lxc)-|(?:vm|ct)/)(\d+)", volume.get("volid",""))
                    vmid = match.group(1) if match else None
                if vmid is not None:
                    key = int(vmid)
                    copies[key] = max(copies.get(key,0), int(volume.get("ctime") or 0))
                    bucket = copies_by_storage.setdefault(st['storage'], {})
                    bucket[str(key)] = max(bucket.get(str(key), 0), int(volume.get('ctime') or 0))
    coverage = [dict(vmid=int(g["vmid"]), name=g.get("name"), node=g.get("node"),
                     coverage=coverage_for(dict(g,vmid=int(g["vmid"])),jobs,"Programació" not in errors),
                     latest=copies.get(int(g["vmid"]))) for g in guests if g.get("type") in ("qemu","lxc")]
    return dict(jobs=jobs, coverage=coverage, copies_by_storage=copies_by_storage, tasks=sorted(tasks,key=lambda x:x.get("starttime",0),reverse=True), storages=storages, replication=replication, errors=errors)


def previous_schedule(schedule, now):
    # Common Proxmox calendar schedules; unsupported expressions remain unknown.
    match = re.fullmatch(r"(?:(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+)?(\d{1,2}):(\d{2})", str(schedule or "").strip())
    if not match:
        return None
    day, hour, minute = match.groups()
    if int(hour)>23 or int(minute)>59:
        return None
    candidate = now.replace(hour=int(hour), minute=int(minute), second=0, microsecond=0)
    if candidate > now:
        candidate -= timedelta(days=1)
    if day:
        candidate -= timedelta(days=(candidate.weekday()-["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].index(day))%7)
    return int(candidate.timestamp())


def scheduled_rows(data, now):
    rows = []
    for guest in data.get("coverage", []):
        if guest.get("coverage") != "Programat":
            continue
        for job in data.get("jobs", []):
            if coverage_for(guest, [job]) != "Programat":
                continue
            due = previous_schedule(job.get("schedule"), now)
            latest = guest.get("latest")
            # A copy on a different storage is not evidence for this job.
            latest = data.get("copies_by_storage", {}).get(str(job.get("storage")), {}).get(str(guest["vmid"]))
            status = "Desconegut" if due is None or data.get("errors") else "OK" if latest and latest >= due else "Avís" if now.timestamp()-due < 3600 else "Crític"
            rows.append(dict(id=str(job.get("id"))+"/"+str(guest["vmid"]), label=guest.get("name") or str(guest["vmid"]), status=status, value=status, latest=latest, due=due, schedule=job.get("schedule"), storage=job.get("storage")))
    return rows
