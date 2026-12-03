"""Declarative, non-executable Overview widget definitions."""
import json
import re

SCHEMA_VERSION = 1
PROVIDERS = {
    "apps.status": ("apps", "Estat d'aplicacions"),
    "containers.pressure": ("containers", "Pressió de recursos"),
    "disks.temperature": ("disks", "Temperatura dels discos"),
    "disks.health": ("disks", "Salut dels discos"),
    "backups.coverage": ("backups", "Cobertura de backups"),
    "projects.pending": ("projects", "Accions pendents"),
}
FIELDS = {"schema_version", "id", "title", "provider", "selection",
          "only_problems", "warning", "critical", "refresh_seconds", "html", "css", "js"}
ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}\Z")


def validate_widget(value):
    if not isinstance(value, dict) or set(value) - FIELDS:
        raise ValueError("Invalid widget fields")
    if type(value.get("schema_version")) is not int or value["schema_version"] != SCHEMA_VERSION:
        raise ValueError("Unsupported widget schema")
    for key in ("id", "provider", "title"):
        if not isinstance(value.get(key), str):
            raise ValueError("Missing widget " + key)
    if not ID.fullmatch(value["id"]) or value["provider"] not in PROVIDERS:
        raise ValueError("Unknown widget identity or provider")
    if not value["title"].strip() or len(value["title"]) > 120:
        raise ValueError("Invalid title")
    selection = value.get("selection", [])
    if not isinstance(selection, list) or len(selection) > 200 or any(
        not isinstance(item, str) or not item or len(item) > 256 for item in selection
    ):
        raise ValueError("Invalid selection")
    refresh = value.get("refresh_seconds", 60)
    if type(refresh) is not int or not 30 <= refresh <= 3600:
        raise ValueError("Invalid refresh interval")
    only = value.get("only_problems", False)
    if type(only) is not bool:
        raise ValueError("Invalid problem filter")
    result = dict(schema_version=SCHEMA_VERSION, id=value["id"],
                  title=value["title"].strip(), provider=value["provider"],
                  selection=list(dict.fromkeys(selection)),
                  refresh_seconds=refresh, only_problems=only)
    for key in ("warning", "critical"):
        if key in value:
            number = value[key]
            if type(number) not in (int, float) or not 0 <= number <= 100:
                raise ValueError("Invalid threshold")
            result[key] = number
    if result.get("warning", 0) > result.get("critical", 100):
        raise ValueError("Thresholds out of order")
    for key in ("html", "css", "js"):
        if key in value:
            if not isinstance(value[key], str) or len(value[key].encode("utf-8")) > 20000:
                raise ValueError("Invalid widget source: " + key)
            result[key] = value[key]
    return result


def import_widget(raw):
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > 65536:
        raise ValueError("Invalid widget document size")
    return validate_widget(json.loads(raw))


def export_widget(value):
    return json.dumps(validate_widget(value), ensure_ascii=False, indent=2, allow_nan=False)


def widget_catalog():
    return [validate_widget(dict(schema_version=SCHEMA_VERSION, id=key,
                                 provider=key, title=label))
            for key, (_, label) in PROVIDERS.items()]


def app_runtime_status(item):
    components = item.get("components") or []
    if not components:
        return "Desconegut"
    states = [str(c.get("state") or "").lower() for c in components]
    if any(c.get("health") == "unhealthy" for c in components):
        return "No saludable"
    if all(s == "running" for s in states):
        return "En execució"
    if any(s == "running" for s in states):
        return "Parcial"
    if all(s in {"exited", "stopped", "dead", "created"} for s in states):
        return "Aturada"
    return "Desconegut"


def runtime_widget_rows(widget, inventory, feature):
    provider = widget["provider"]
    if provider not in {"apps.status", "containers.pressure"}:
        return [{"id": "pending", "label": "Proveïdor", "value": "Pendent d’integració"}]
    if not feature.get("available") or feature.get("enabled") is False:
        return [{"id": "unknown", "label": "Dades", "value": "No disponibles"}]
    selection = set(widget.get("selection", []))
    rows = []
    if provider == "apps.status":
        for item in inventory.get("apps") or []:
            name = str(item.get("name") or "")
            key = f'{item.get("ct")}/{name}'
            if selection and not selection.intersection({key, name}):
                continue
            status = app_runtime_status(item)
            if widget.get("only_problems") and status == "En execució":
                continue
            rows.append({"id": key, "label": name, "value": status})
    else:
        for item in inventory.get("resources") or []:
            key = str(item.get("vmid") or "")
            name = str(item.get("name") or key)
            if selection and not selection.intersection({key, name}):
                continue
            if item.get("status") != "running":
                continue
            values = []
            if item.get("cpu") is not None:
                values.append(("CPU", float(item["cpu"]) * 100))
            for label, used, total in (("RAM", "mem", "maxmem"), ("Disc", "disk", "maxdisk")):
                if item.get(total) and item.get(used) is not None:
                    values.append((label, 100 * item[used] / item[total]))
            peak = max((v for _, v in values), default=None)
            warning = widget.get("warning", 80)
            critical = widget.get("critical", 95)
            status = "Desconegut" if peak is None else "Crític" if peak >= critical else "Avís" if peak >= warning else "OK"
            if widget.get("only_problems") and status == "OK":
                continue
            detail = " · ".join(f"{label} {v:.0f}%" for label, v in values)
            rows.append({"id": key, "label": f"{key} · {name}", "value": f"{status} · {detail}" if detail else status})
    return rows or [{"id": "empty", "label": "Selecció", "value": "Sense coincidències"}]


def disk_widget_rows(widget, storage):
    temperature = widget["provider"] == "disks.temperature"
    selection = set(widget.get("selection", []))
    rows = []
    seen = set()
    disks = [("TrueNAS", d) for p in storage.get("truenas_pools", []) for d in p.get("members", [])]
    disks += [("Proxmox", d) for d in storage.get("disks", [])]
    for source, disk in disks:
        name = str(disk.get("name") or disk.get("devpath") or disk.get("model") or "?")
        key = str(disk.get("serial") or f"{source}/{name}")
        if key in seen:
            continue
        seen.add(key)
        if selection and not selection.intersection({key, name, f"{source}/{name}"}):
            continue
        if temperature:
            try:
                temp = float(disk.get("temperature"))
                if not -20 <= temp <= 150:
                    raise ValueError()
                status = "Crític" if temp >= widget.get("critical", 55) else "Avís" if temp >= widget.get("warning", 45) else "OK"
                value = f"{status} · {temp:g} °C"
            except (TypeError, ValueError):
                status = value = "Desconegut"
        else:
            health = str(disk.get("health") or "").upper()
            errors = sum(int(disk.get(k) or 0) for k in ("read_errors", "write_errors", "checksum_errors"))
            status = "Crític" if health in {"FAILED", "FAULTED", "OFFLINE", "UNAVAIL"} else "Avís" if errors else "OK" if health in {"PASSED", "ONLINE", "OK"} else "Desconegut" if health in {"", "UNKNOWN", "N/A"} else "Avís"
            value = f"{status} · {health or 'Sense dades'}" + (f" · {errors} errors" if errors else "")
        if widget.get("only_problems") and status == "OK":
            continue
        rows.append({"id": key, "label": f"{source} · {name}", "value": value})
    for source, field in (("Proxmox", "disk_error"), ("TrueNAS", "truenas_error")):
        if storage.get(field):
            rows.append({"id": source + "-error", "label": source, "value": "Desconegut · Font no disponible"})
    return rows or [{"id": "empty", "label": "Discos", "value": "Sense coincidències"}]
