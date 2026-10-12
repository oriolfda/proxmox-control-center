from enum import Enum


class CheckStatus(str, Enum):
    PASS = "pass"
    WARNING = "warning"
    MANUAL = "manual"
    BLOCKED = "blocked"
    UNKNOWN = "unknown"


class VerificationType(str, Enum):
    AUTOMATIC = "automatic"
    MANUAL_CONFIRMATION = "manual_confirmation"
    NONE = "none"


def check(
    code,
    title,
    status,
    message=None,
    source_url=None,
    verification=VerificationType.NONE,
    verified=False,
    metadata=None
):
    return {
        "code": code,
        "title": title,
        "status": status.value if isinstance(status, CheckStatus) else status,
        "message": message,
        "source_url": source_url,
        "verification": (
            verification.value
            if isinstance(verification, VerificationType)
            else verification
        ),
        "verified": bool(verified),
        "metadata": metadata or {}
    }


def summarise(checks):
    counts = {
        "pass": 0,
        "warning": 0,
        "manual": 0,
        "blocked": 0,
        "unknown": 0
    }

    for item in checks:
        status = item.get("status", "unknown")

        if status not in counts:
            status = "unknown"

        counts[status] += 1

    hard_block = counts["blocked"] > 0
    manual_pending = any(
        item.get("status") == "manual"
        and not item.get("verified")
        for item in checks
    )
    unknown_pending = counts["unknown"] > 0

    can_continue = not (
        hard_block
        or manual_pending
    )

    return {
        "counts": counts,
        "can_continue": can_continue,
        "requires_confirmation": counts["warning"] > 0,
        "has_blockers": hard_block,
        "has_manual_actions": counts["manual"] > 0,
        "has_unknowns": unknown_pending
    }


def build_preflight(checks):
    return {
        "status": "complete",
        "checks": checks,
        "summary": summarise(checks)
    }
