import logging
import time


logger = logging.getLogger(__name__)

from app.managed_app_hosts import (
    PreparationBlockedError,
    assert_preparation_authorized,
)


PHASES = (
    ("authorize", "Autorització"),
    ("proxmox", "Preparació Proxmox/LXC"),
    ("access", "Accés restringit"),
    ("runtime", "Docker i Compose"),
    ("cleanup", "Retirada accés temporal"),
    ("storage", "Emmagatzematge"),
    ("validate", "Validació final"),
    ("register", "Registre managed"),
)


def new_progress():
    return [
        {"id": phase_id, "label": label, "status": "pending", "detail": None}
        for phase_id, label in PHASES
    ]


def _set_phase(session, phase_id, status, detail):
    phase = next(item for item in session["progress"] if item["id"] == phase_id)
    phase.update({"status": status, "detail": detail})
    session["phase"] = phase_id
    session["updated_at"] = int(time.time())


def _public_error(exc):
    if isinstance(exc, PreparationBlockedError):
        return str(exc)
    return "La preparació no s'ha pogut completar. Revisa el diagnòstic i torna-ho a provar."


async def run_preparation(
    session,
    *,
    resource,
    site_config,
    plan,
    confirmation,
    apply_action,
    validate,
    register,
    rollback,
    on_change,
):
    """Execute a confirmed plan; collaborators make it testable and secret-free."""
    applied = []
    try:
        _set_phase(session, "authorize", "running", "Verificant policy i confirmació")
        await on_change(session)
        assert_preparation_authorized(resource, site_config, plan, confirmation)
        _set_phase(session, "authorize", "completed", "Pla autoritzat explícitament")
        await on_change(session)

        session["status"] = "running"
        action_phases = {
            "proxmox" if action.get("scope") == "proxmox"
            else "access" if action.get("id") in {"restricted_access", "permissions", "lifecycle_wrapper"}
            else "runtime" if action.get("id") in {"runtime_dependencies", "docker", "compose"}
            else "storage"
            for action in plan.get("actions") or []
        }
        for phase_id in ("proxmox", "access", "runtime", "cleanup", "storage"):
            if phase_id not in action_phases:
                _set_phase(
                    session,
                    phase_id,
                    "completed",
                    "Ja estava preparat o s'ha resolt al pas assistit",
                )
        await on_change(session)
        for action in plan.get("actions") or []:
            action_id = action.get("id")
            phase_id = (
                "proxmox" if action.get("scope") == "proxmox"
                else "access" if action_id in {"restricted_access", "permissions", "lifecycle_wrapper"}
                else "runtime" if action_id in {"runtime_dependencies", "docker", "compose"}
                else "storage"
            )
            _set_phase(session, phase_id, "running", action.get("label"))
            await on_change(session)
            changed = await apply_action(action)
            applied.append({"id": action_id, "changed": bool(changed)})
            _set_phase(session, phase_id, "completed", action.get("label"))
            await on_change(session)

        _set_phase(session, "validate", "running", "Repetint el preflight complet")
        await on_change(session)
        postflight = await validate()
        session["postflight"] = postflight
        if not postflight.get("ready"):
            raise PreparationBlockedError("La validació final encara no declara el host ready.")
        _set_phase(session, "validate", "completed", "Readiness validada")
        await on_change(session)

        _set_phase(session, "register", "running", "Persistint policy managed i SecretRef")
        await on_change(session)
        public_host = await register(postflight)
        session["host"] = public_host
        _set_phase(session, "register", "completed", "Managed App Host registrat")
        session["status"] = "completed"
        session["completed_at"] = int(time.time())
        await on_change(session)
    except Exception as exc:
        logger.exception(
            "Managed App Host preparation failed: session=%s phase=%s exception=%s",
            session.get("id"),
            session.get("phase"),
            type(exc).__name__,
        )
        rollback_result = await rollback(applied)
        session["status"] = "failed"
        session["error"] = _public_error(exc)
        if session.get("phase"):
            _set_phase(
                session,
                session["phase"],
                "failed",
                session["error"],
            )
        session["rollback"] = rollback_result
        session["completed_at"] = int(time.time())
        await on_change(session)

    return session
