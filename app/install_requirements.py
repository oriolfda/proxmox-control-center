import yaml


def _load_yaml(content):
    if not content:
        return {}
    data = yaml.safe_load(content)
    return data if isinstance(data, dict) else {}


def _capability_names(app_yaml):
    result = []
    for item in app_yaml.get("capabilities") or []:
        if isinstance(item, str):
            name = item
            description = None
        elif isinstance(item, dict):
            name = item.get("name")
            description = item.get("description")
        else:
            continue

        if name:
            result.append({
                "name": str(name),
                "description": description,
            })
    return result


def _host_mounts(app_yaml):
    result = []
    for item in app_yaml.get("host_mounts") or []:
        if not isinstance(item, dict):
            continue

        path = item.get("host_path") or item.get("path")
        if not path:
            continue

        result.append({
            "host_path": str(path),
            "description": item.get("description"),
            "access": "renderer_defined",
        })

    return result


def _walk_questions(items, result, group=None, parent_path=""):
    if not isinstance(items, list):
        return

    for item in items:
        if not isinstance(item, dict):
            continue

        variable = item.get("variable")
        label = item.get("label")
        schema = item.get("schema") or {}

        current_path = parent_path
        if variable:
            current_path = (
                f"{parent_path}.{variable}"
                if parent_path
                else str(variable)
            )

            entry = {
                "path": current_path,
                "variable": variable,
                "label": label or variable,
                "description": item.get("description"),
                "group": group,
                "type": schema.get("type"),
                "required": bool(schema.get("required")),
                "private": bool(
                    schema.get("private")
                    or schema.get("sensitive")
                ),
                "hidden": bool(schema.get("hidden")),
            }

            if "default" in schema:
                entry["default"] = schema.get("default")

            if schema.get("enum"):
                entry["enum"] = schema.get("enum")

            if schema.get("show_if"):
                entry["show_if"] = schema.get("show_if")

            if schema.get("items"):
                entry["items"] = schema.get("items")

            if schema.get("min") is not None:
                entry["min"] = schema.get("min")

            if schema.get("max") is not None:
                entry["max"] = schema.get("max")

            if schema.get("min_length") is not None:
                entry["min_length"] = schema.get("min_length")

            if schema.get("max_length") is not None:
                entry["max_length"] = schema.get("max_length")

            result.append(entry)

        attrs = schema.get("attrs") or []
        if isinstance(attrs, list):
            _walk_questions(
                attrs,
                result,
                group,
                current_path,
            )

        subquestions = item.get("subquestions") or []
        if isinstance(subquestions, list):
            _walk_questions(
                subquestions,
                result,
                group,
                current_path,
            )


def _configuration(questions_yaml):
    result = []

    groups = questions_yaml.get("groups") or []
    questions = questions_yaml.get("questions") or []

    group_labels = {}
    for group in groups:
        if not isinstance(group, dict):
            continue
        group_labels[group.get("name")] = (
            group.get("description")
            or group.get("name")
        )

    for item in questions:
        if not isinstance(item, dict):
            continue

        group = item.get("group")
        _walk_questions(
            [item],
            result,
            group_labels.get(group, group),
        )

    return result


def extract_requirements(artifacts):
    files = artifacts.get("files") or {}

    app_yaml = _load_yaml(
        (files.get("app_yaml") or {}).get("content")
    )
    questions_yaml = _load_yaml(
        (files.get("questions_yaml") or {}).get("content")
    )

    return {
        "capabilities": _capability_names(app_yaml),
        "host_mounts": _host_mounts(app_yaml),
        "configuration": _configuration(questions_yaml),
        "metadata": {
            "app_version": app_yaml.get("app_version"),
            "lib_version": app_yaml.get("lib_version"),
            "train": app_yaml.get("train"),
            "version": app_yaml.get("version"),
        },
    }
