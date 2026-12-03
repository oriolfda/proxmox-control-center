"""Optional external storage backup discovery; only read-only middleware queries."""
import json
import shlex

METHODS = {"snapshots": "pool.snapshottask.query", "replications": "replication.query",
           "cloud": "cloudsync.query", "rsync": "rsynctask.query"}

# Never return credentials, remote attributes, or full middleware objects.
def normalize(kind, row):
    schedule = row.get("schedule") or {}
    if isinstance(schedule, dict):
        schedule = " ".join(str(schedule.get(k, "*")) for k in ("minute", "hour", "dom", "month", "dow"))
    state = row.get("state") or row.get("job") or {}
    if not isinstance(state, dict):
        state = {"state": str(state)}
    sources = row.get("source_datasets") or row.get("dataset") or row.get("path") or ""
    if isinstance(sources, list):
        sources = ", ".join(str(x) for x in sources)
    return dict(id=row.get("id"), name=row.get("name") or row.get("description") or "",
                source=sources, target=row.get("target_dataset") or row.get("remotehost") or "",
                direction=row.get("direction") or "", schedule=str(schedule),
                enabled=row.get("enabled", True), automatic=row.get("auto", True),
                state=state.get("state") or "", lifetime=str(row.get("lifetime_value") or "")+" "+str(row.get("lifetime_unit") or ""))

async def discover_external(remote, configured):
    result = dict(configured=configured, tasks={}, errors={})
    if not configured:
        return result
    script = """import json, subprocess
out = {}
for key, method in %r.items():
    try:
        rows = json.loads(subprocess.check_output(['midclt','call',method], timeout=8, stderr=subprocess.DEVNULL))
        out[key] = rows
    except Exception:
        out[key] = None
print(json.dumps(out))
""" % METHODS
    try:
        data = json.loads(await remote("python3 -c "+shlex.quote(script)))
        for kind in METHODS:
            rows = data.get(kind)
            if not isinstance(rows, list):
                result["errors"][kind] = "Consulta no disponible"
            else:
                result["tasks"][kind] = [normalize(kind, row) for row in rows if isinstance(row, dict)]
    except Exception:
        result["errors"]["connection"] = "Connexió o consulta no disponible"
    return result
