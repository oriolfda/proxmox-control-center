from copy import deepcopy


def _set_path(values, path, value):
    parts = [part for part in str(path).split(".") if part]
    if not parts:
        return

    current = values
    for part in parts[:-1]:
        child = current.get(part)
        if not isinstance(child, dict):
            child = {}
            current[part] = child
        current = child

    current[parts[-1]] = deepcopy(value)


def _get_path(values, path):
    current = values

    for part in [part for part in str(path).split(".") if part]:
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]

    return current


def _delete_path(values, path):
    parts = [part for part in str(path).split(".") if part]
    if not parts:
        return

    current = values
    parents = []

    for part in parts[:-1]:
        if not isinstance(current, dict) or part not in current:
            return
        parents.append((current, part))
        current = current[part]

    if isinstance(current, dict):
        current.pop(parts[-1], None)

    for parent, key in reversed(parents):
        child = parent.get(key)
        if isinstance(child, dict) and not child:
            parent.pop(key, None)
        else:
            break


def _catalog_defaults(requirements):
    values = {}

    for field in requirements.get("configuration") or []:
        path = str(field.get("path") or "").strip()

        if not path or field.get("type") == "dict":
            continue

        if "default" not in field:
            continue

        _set_path(values, path, field.get("default"))

    return values


def _condition_path(owner_path, reference):
    reference = str(reference or "").strip()
    if not reference:
        return ""

    if "." in reference:
        return reference

    parts = [part for part in str(owner_path).split(".") if part]
    if parts:
        parts.pop()

    return ".".join(parts + [reference])


def _compare(actual, operator, expected):
    operator = str(operator or "=").strip().lower()

    if operator in ("=", "==", "eq"):
        return actual == expected

    if operator in ("!=", "<>", "ne"):
        return actual != expected

    if operator == "in":
        return (
            actual in expected
            if isinstance(expected, (list, tuple, set))
            else False
        )

    if operator in ("not in", "not_in"):
        return (
            actual not in expected
            if isinstance(expected, (list, tuple, set))
            else True
        )

    return False


def _show_if_matches(field, values):
    conditions = field.get("show_if") or []

    for condition in conditions:
        if not isinstance(condition, (list, tuple)) or len(condition) < 3:
            continue

        reference, operator, expected = condition[:3]
        path = _condition_path(field.get("path"), reference)
        actual = _get_path(values, path)

        if not _compare(actual, operator, expected):
            return False

    return True


def _apply_show_if(requirements, values):
    fields = requirements.get("configuration") or []
    visibility = {}

    for field in fields:
        path = str(field.get("path") or "").strip()
        if not path:
            continue

        visible = _show_if_matches(field, values)

        parts = path.split(".")
        for index in range(1, len(parts)):
            parent_path = ".".join(parts[:index])
            if visibility.get(parent_path) is False:
                visible = False
                break

        visibility[path] = visible

    hidden_paths = [
        path
        for path, visible in visibility.items()
        if not visible
    ]

    for path in sorted(
        hidden_paths,
        key=lambda item: item.count("."),
        reverse=True,
    ):
        _delete_path(values, path)

    return values


def _credential_password_paths(requirements):
    fields = requirements.get("configuration") or []
    user_names = {"username", "user", "login"}
    password_names = {"password", "passwd"}
    username_parents = set()

    for field in fields:
        path = str(field.get("path") or "").strip()
        variable = str(field.get("variable") or "").strip().lower()

        if not path or variable not in user_names:
            continue

        parent = path.rsplit(".", 1)[0] if "." in path else ""
        username_parents.add(parent)

    result = set()

    for field in fields:
        path = str(field.get("path") or "").strip()
        variable = str(field.get("variable") or "").strip().lower()

        if (
            not path
            or variable not in password_names
            or not field.get("private")
        ):
            continue

        parent = path.rsplit(".", 1)[0] if "." in path else ""

        if parent in username_parents:
            result.add(path)

    return result


def _automatic_secrets(requirements, values):
    secrets = []

    fields = requirements.get("configuration") or []
    credential_password_paths = _credential_password_paths(requirements)

    for field in fields:
        if not field.get("private") or not field.get("required"):
            continue

        path = str(field.get("path") or "").strip()
        if not path:
            continue

        if path in credential_password_paths:
            continue

        current_value = _get_path(values, path)
        if current_value not in ("", None):
            continue

        default = field.get("default")
        if default not in ("", None):
            continue

        minimum = field.get("min_length")
        maximum = field.get("max_length")
        description = str(field.get("description") or "").lower()
        label = str(field.get("label") or "").lower()
        variable = str(field.get("variable") or "").lower()

        semantic_text = " ".join(
            (description, label, variable, path.lower())
        )

        strategy = "random"
        executable = True
        length = None
        pair_id = None
        pair_role = None

        if minimum is not None and maximum is not None and minimum == maximum:
            strategy = "random_fixed_length"
            length = int(minimum)

        is_jwk = "jwk" in semantic_text

        if is_jwk and "private" in semantic_text:
            strategy = "rsa_jwk_pair"
            executable = True
            length = None
            pair_id = "rsa_jwk"
            pair_role = "private"

        elif is_jwk and "public" in semantic_text:
            strategy = "rsa_jwk_pair"
            executable = True
            length = None
            pair_id = "rsa_jwk"
            pair_role = "public"

        else:
            semantic_markers = (
                "private key",
                "public key",
                "certificate",
                "key pair",
            )

            if any(
                marker in semantic_text
                for marker in semantic_markers
            ):
                strategy = "semantic"
                executable = False
                length = None

        item = {
            "path": field.get("path"),
            "label": field.get("label") or field.get("variable"),
            "action": "generate_on_install",
            "strategy": strategy,
            "executable": executable,
        }

        if length is not None:
            item["length"] = length

        if pair_id is not None:
            item["pair_id"] = pair_id
            item["pair_role"] = pair_role

        secrets.append(item)

    return secrets

def _apply_managed_storage(values, managed_storage):
    mappings = []

    for volume in managed_storage.get("volumes") or []:
        storage_path = volume.get("storage_path")
        host_path = volume.get("host_path")
        dataset_name = volume.get("dataset_name")

        if not storage_path or not host_path:
            continue

        if _get_path(values, f"{storage_path}.type") != "ix_volume":
            continue

        _set_path(
            values,
            f"{storage_path}.ix_volume_config.dataset_name",
            dataset_name,
        )

        mappings.append({
            "storage_path": storage_path,
            "catalog_type": "ix_volume",
            "dataset_name": dataset_name,
            "host_path": host_path,
            "create_on_install": True,
        })

    return mappings



def _required_validation(requirements, values, automatic_secrets):
    automatic_paths = {
        item.get("path")
        for item in automatic_secrets
        if item.get("path")
    }

    missing = []

    for field in requirements.get("configuration") or []:
        path = str(field.get("path") or "").strip()

        if (
            not path
            or field.get("type") == "dict"
            or path in automatic_paths
        ):
            continue

        # Si show_if l'ha eliminat, el camp no està actiu.
        value = _get_path(values, path)
        if value is None:
            continue

        empty = (
            value == ""
            or value == []
            or value == {}
        )

        problem = None

        if field.get("required") and empty:
            problem = "required"

        minimum = field.get("min")
        maximum = field.get("max")

        if not empty and minimum is not None:
            try:
                if isinstance(value, (str, list, dict)):
                    if len(value) < int(minimum):
                        problem = "min"
                elif isinstance(value, (int, float)) and value < minimum:
                    problem = "min"
            except (TypeError, ValueError):
                pass

        if not empty and maximum is not None:
            try:
                if isinstance(value, (str, list, dict)):
                    if len(value) > int(maximum):
                        problem = "max"
                elif isinstance(value, (int, float)) and value > maximum:
                    problem = "max"
            except (TypeError, ValueError):
                pass

        # Una col·lecció buida amb min > 0 també és invàlida,
        # encara que el camp no porti required=true.
        if empty and minimum is not None:
            try:
                if int(minimum) > 0:
                    problem = "min"
            except (TypeError, ValueError):
                pass

        if problem:
            item = {
                "path": path,
                "label": field.get("label") or field.get("variable") or path,
                "reason": problem,
            }

            if minimum is not None:
                item["min"] = minimum

            if maximum is not None:
                item["max"] = maximum

            missing.append(item)

    return {
        "valid": not missing,
        "missing": missing,
    }


def _build_review(requirements, values, overrides, automatic_secrets):
    automatic_paths = {
        item.get("path")
        for item in automatic_secrets
        if item.get("path")
    }

    user_required = []

    for field in requirements.get("configuration") or []:
        path = str(field.get("path") or "").strip()

        if (
            not path
            or not field.get("required")
            or field.get("hidden")
            or field.get("type") == "dict"
            or path in automatic_paths
        ):
            continue

        value = _get_path(values, path)

        # Camp inactiu per show_if.
        if value is None:
            continue

        # Només decisions reals de l'usuari.
        # Network, storage i resources ja tenen seccions pròpies al review.
        group = str(field.get("group") or "").lower()
        if any(section in group for section in ("network", "storage", "resource")):
            continue

        if path not in (overrides or {}):
            continue

        default = field.get("default")
        override_value = (overrides or {}).get(path)

        # Si el catàleg ja proporcionava aquest valor i l'usuari no
        # l'ha canviat, és un default resolt, no una decisió de l'usuari.
        if default not in (None, "", [], {}) and override_value == default:
            continue

        if field.get("private"):
            display_value = "Definit per l'usuari"
        else:
            display_value = value

        user_required.append({
            "path": path,
            "label": field.get("label") or field.get("variable") or path,
            "value": display_value,
        })

    access = []

    for field in requirements.get("configuration") or []:
        path = str(field.get("path") or "").strip()
        group = str(field.get("group") or "").lower()

        if (
            not path
            or field.get("hidden")
            or field.get("private")
            or field.get("type") == "dict"
            or "network" not in group
        ):
            continue

        value = _get_path(values, path)
        if value is None or value == "" or value == [] or value == {}:
            continue

        access.append({
            "path": path,
            "label": field.get("label") or field.get("variable") or path,
            "value": value,
        })

    return {
        "user_required": user_required,
        "access": access,
    }

def resolve_install_defaults(requirements, plan, overrides=None):
    values = _catalog_defaults(requirements)

    applied_overrides = []
    for path, value in (overrides or {}).items():
        if not isinstance(path, str) or not path.strip():
            continue
        _set_path(values, path, value)
        applied_overrides.append(path)

    values = _apply_show_if(requirements, values)

    storage = _apply_managed_storage(
        values,
        plan.get("managed_storage") or {},
    )

    secrets = _automatic_secrets(requirements, values)
    validation = _required_validation(
        requirements,
        values,
        secrets,
    )
    review = _build_review(
        requirements,
        values,
        overrides or {},
        secrets,
    )

    return {
        "values": values,
        "automatic": {
            "secrets": secrets,
            "managed_storage": storage,
        },
        "validation": validation,
        "review": review,
        "overrides_applied": applied_overrides,
    }
