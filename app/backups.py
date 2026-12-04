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
    timezones = {}
    for node in nodes:
        name = node["node"]
        try:
            clock = await get(f"/nodes/{name}/time", None)
            if isinstance(clock, dict) and clock.get("timezone"):
                timezones[name] = clock["timezone"]
        except Exception:
            pass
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
    return dict(timezones=timezones, jobs=jobs, coverage=coverage, copies_by_storage=copies_by_storage, tasks=sorted(tasks,key=lambda x:x.get("starttime",0),reverse=True), storages=storages, replication=replication, errors=errors)


def previous_schedule(schedule, now):
    # Common Proxmox calendar schedules; unsupported expressions remain unknown.
    match = re.fullmatch(r"(?:(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+)?(\d{1,2}):(\d{2})", str(schedule or "").strip())
    if not match:
        monthly = re.fullmatch(r"(?:\*-\*-)?(\d{1,2})\s+(\d{1,2}):(\d{2})", str(schedule or "").strip())
        if monthly:
            day, hour, minute = map(int, monthly.groups())
            return previous_cron(f"{minute} {hour} {day} * *", now)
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
            zone = data.get("timezones", {}).get(guest.get("node"))
            try:
                local_now = now.astimezone(ZoneInfo(zone)) if zone else now
            except Exception:
                local_now = now
            due = previous_schedule(job.get("schedule"), local_now)
            latest = guest.get("latest")
            # A copy on a different storage is not evidence for this job.
            latest = data.get("copies_by_storage", {}).get(str(job.get("storage")), {}).get(str(guest["vmid"]))
            # Match successful per-guest history to the scheduled run, as in Backups.
            successful = [int(t["endtime"]) for t in data.get("tasks", [])
                          if str(t.get("id")) == str(guest["vmid"]) and t.get("status") == "OK"
                          and t.get("endtime") and t.get("node") in (None, guest.get("node"))
                          and (not t.get("storage") or t.get("storage") == job.get("storage"))]
            # History without a destination is usable only when the guest has one matching job.
            matching = [j for j in data.get("jobs", []) if coverage_for(guest, [j]) == "Programat"]
            if len(matching) == 1 and successful:
                latest = max([latest or 0] + successful)
            status = "Desconegut" if due is None else "OK" if latest and latest >= due else "Avís" if now.timestamp()-due < 3600 else "Desconegut" if data.get("errors") or not zone else "Crític"
            rows.append(dict(id=str(job.get("id"))+"/"+str(guest["vmid"]), label=guest.get("name") or str(guest["vmid"]), status=status, value=status, latest=latest, due=due, schedule=job.get("schedule"), storage=job.get("storage")))
    return rows + external_scheduled_rows(data.get("external", {}), now)


def previous_cron(schedule, now):
    fields = str(schedule).split()
    if len(fields) != 5:
        return None
    limits = [(0,59),(0,23),(1,31),(1,12),(0,7)]
    def parse(field, lo, hi):
        values = set()
        for part in field.split(","):
            base, sep, step = part.partition("/")
            stride = int(step) if sep else 1
            if stride < 1:
                raise ValueError()
            if base == "*":
                start, end = lo, hi
            elif "-" in base:
                start, end = map(int, base.split("-"))
            else:
                start = end = int(base)
            if not lo <= start <= end <= hi:
                raise ValueError()
            values.update(range(start,end+1,stride))
        return values
    try:
        minutes,hours,days,months,weekdays = [parse(f,*bounds) for f,bounds in zip(fields,limits)]
    except ValueError:
        return None
    if 7 in weekdays:
        weekdays.add(0)
    for offset in range(367):
        date = now - timedelta(days=offset)
        dom = date.day in days
        dow = (date.weekday()+1)%7 in weekdays
        day_ok = (dom or dow) if fields[2] != "*" and fields[4] != "*" else (dom and dow)
        if date.month not in months or not day_ok:
            continue
        for hour in sorted(hours,reverse=True):
            for minute in sorted(minutes,reverse=True):
                candidate = date.replace(hour=hour,minute=minute,second=0,microsecond=0)
                if candidate <= now:
                    return int(candidate.timestamp())
    return None


def external_scheduled_rows(external, now):
    rows = []
    zone = external.get("timezone")
    try:
        local_now = now.astimezone(ZoneInfo(zone)) if zone else now
    except Exception:
        local_now = now
    for kind, tasks in external.get("tasks", {}).items():
        for task in tasks:
            if not task.get("enabled") or not task.get("automatic") or not task.get("schedule"):
                continue
            due = previous_cron(task["schedule"], local_now)
            latest = task.get("latest_success")
            state = str(task.get("state") or "").upper()
            status = "Desconegut"
            if due is not None:
                if latest and latest >= due:
                    status = "OK"
                elif state in {"RUNNING", "WAITING"} or now.timestamp()-due < 3600:
                    status = "Avís"
                elif state in {"ERROR", "FAILED", "ABORTED"} or (latest and zone):
                    status = "Crític"
            rows.append(dict(id=f"truenas/{kind}/{task['id']}", label="TrueNAS · "+(task.get("name") or task.get("source") or kind), status=status, value=status, latest=latest, due=due, schedule=task["schedule"], storage=task.get("target"), source="TrueNAS"))
    return rows
