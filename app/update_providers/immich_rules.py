"""
Official Immich upgrade-path rules.

Only rules explicitly supported by official Immich documentation
should be added here.

These rules are deterministic and independent from release-note
heuristics or community issue reports.
"""

OFFICIAL_RULES = [
    {
        "id": "IMMICH_INTERMEDIATE_1_132",
        "severity": "critical",
        "authority": "official",
        "type": "required_intermediate",
        "source_min": None,
        "source_max": "v1.131.999",
        "target_min": "v1.137.0",
        "target_max": None,
        "required_version": "v1.132.3",
        "message": (
            "Immich requereix passar per una versió intermèdia "
            "abans de continuar cap a aquesta versió."
        ),
        "source_url": "https://docs.immich.app/errors/"
    }
]


def _version_tuple(value):
    if not value:
        return None

    value = str(value).strip().lstrip("v")
    value = value.split("-", 1)[0].split("+", 1)[0]

    parts = value.split(".")

    if len(parts) != 3:
        return None

    try:
        return tuple(int(part) for part in parts)
    except ValueError:
        return None


def _in_range(value, minimum=None, maximum=None):
    parsed = _version_tuple(value)

    if parsed is None:
        return False

    if minimum:
        parsed_min = _version_tuple(minimum)

        if parsed_min and parsed < parsed_min:
            return False

    if maximum:
        parsed_max = _version_tuple(maximum)

        if parsed_max and parsed > parsed_max:
            return False

    return True


def evaluate_official_rules(installed, target):
    matches = []

    for rule in OFFICIAL_RULES:
        source_match = _in_range(
            installed,
            rule.get("source_min"),
            rule.get("source_max")
        )

        target_match = _in_range(
            target,
            rule.get("target_min"),
            rule.get("target_max")
        )

        if not source_match or not target_match:
            continue

        matches.append({
            "id": rule["id"],
            "severity": rule["severity"],
            "authority": rule["authority"],
            "type": rule["type"],
            "required_version": rule.get("required_version"),
            "message": rule["message"],
            "source_url": rule["source_url"]
        })

    return matches
