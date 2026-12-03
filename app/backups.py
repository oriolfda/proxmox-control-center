"""Read-only backup inventory. Missing evidence is not proof of missing backups."""
import asyncio
import re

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
    coverage = [dict(vmid=int(g["vmid"]), name=g.get("name"), node=g.get("node"),
                     coverage=coverage_for(dict(g,vmid=int(g["vmid"])),jobs,"Programació" not in errors),
                     latest=copies.get(int(g["vmid"]))) for g in guests if g.get("type") in ("qemu","lxc")]
    return dict(jobs=jobs, coverage=coverage, tasks=sorted(tasks,key=lambda x:x.get("starttime",0),reverse=True), storages=storages, replication=replication, errors=errors)
