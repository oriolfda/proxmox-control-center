"""Optional external storage backup discovery; only read-only middleware queries."""
import json
import shlex
from datetime import datetime

METHODS = {"snapshots": "pool.snapshottask.query", "replications": "replication.query",
           "cloud": "cloudsync.query", "rsync": "rsynctask.query"}

# Never return credentials, remote attributes, or full middleware objects.
def normalize(kind, row):
    schedule = row.get("schedule") or {}
    if isinstance(schedule, dict) and schedule:
        schedule = " ".join(str(schedule.get(k, "*")) for k in ("minute", "hour", "dom", "month", "dow"))
    state = row.get("state") or row.get("job") or {}
    if not isinstance(state, dict):
        state = {"state": str(state)}
    sources = row.get("source_datasets") or row.get("dataset") or row.get("path") or ""
    if isinstance(sources, list):
        sources = ", ".join(str(x) for x in sources)
    latest = None
    if str(state.get("state") or "").upper() in {"SUCCESS", "FINISHED"}:
        value = state.get("datetime") or state.get("time_finished")
        if isinstance(value, dict):
            value = value.get("$date")
            if isinstance(value, (int, float)):
                value = value / 1000
        try:
            if isinstance(value, (int, float)):
                latest = int(value)
            elif isinstance(value, str):
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.tzinfo:
                    latest = int(parsed.timestamp())
        except (ValueError, OverflowError):
            pass
    return dict(latest_success=latest, id=row.get("id"), name=row.get("name") or row.get("description") or "",
                source=sources, target=row.get("target_dataset") or row.get("remotehost") or "",
                direction=row.get("direction") or "", schedule=str(schedule) if schedule else "",
                enabled=row.get("enabled", True), automatic=row.get("auto", True),
                state=state.get("state") or "", lifetime=str(row.get("lifetime_value") or "")+" "+str(row.get("lifetime_unit") or ""))

async def discover_external(remote, configured):
    result = dict(configured=configured, tasks={}, errors={})
    if not configured:
        return result
    script = """import json, subprocess
out = {}
try:
    out["timezone"] = json.loads(subprocess.check_output(["midclt","call","system.general.config"], timeout=8, stderr=subprocess.DEVNULL)).get("timezone")
except Exception:
    pass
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
        result["timezone"] = data.get("timezone")
        for kind in METHODS:
            rows = data.get(kind)
            if not isinstance(rows, list):
                result["errors"][kind] = "Consulta no disponible"
            else:
                result["tasks"][kind] = [normalize(kind, row) for row in rows if isinstance(row, dict)]
    except Exception:
        result["errors"]["connection"] = "Connexió o consulta no disponible"
    return result
