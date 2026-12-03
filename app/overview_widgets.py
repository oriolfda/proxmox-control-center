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
          "only_problems", "warning", "critical", "refresh_seconds"}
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
