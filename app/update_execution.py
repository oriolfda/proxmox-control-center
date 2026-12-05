import time

from app.image_retention import retain_plan_images

from app.update_executor import (
    UPDATE_ACTIONS,
    VALIDATE_ACTIONS,
    run_verify,
)
from app.update_rollback import (
    verify_rollback,
    build_rollback_plan,
    execute_rollback_journaled,
)
from app.update_sessions import (
    load_session,
    save_session,
    load_manifest,
    save_update_state,
    load_update_state,
)


MUTATING_ACTIONS={
    "compose_image_tag",
    "compose_pull",
    "compose_up",
}


def _phase(plan,phase_id):
    return next(
        (
            phase
            for phase in plan.get("phases",[])
            if phase.get("id")==phase_id
        ),
        None,
    )


def _actions(plan,phase_id):
    phase=_phase(plan,phase_id)

    if not phase:
        raise RuntimeError(
            "Update plan has no %s phase." % phase_id
        )

    actions=phase.get("actions") or []

    if not actions:
        raise RuntimeError(
            "Update plan %s phase contains no actions."
            % phase_id
        )

    return actions


def _host_for_session(session,hosts):
    vmid=session.get("vmid")

    if vmid is None:
        raise RuntimeError(
            "Update session VMID is unavailable."
        )

    host=next(
        (
            item
            for item in hosts
            if int(item.get("ct",-1))==int(vmid)
        ),
        None,
    )

    if not host:
        raise RuntimeError(
            "Update session host is unavailable."
        )

    return host


def verify_execution_gate(session_id,hosts):
    session=load_session(session_id)

    if not session:
        raise RuntimeError(
            "Update session does not exist."
        )

    if session.get("status")!="ready":
        raise RuntimeError(
            "Update session is not ready."
        )

    plan=session.get("plan")

    if not isinstance(plan,dict):
        raise RuntimeError(
            "Update session plan is unavailable."
        )

    if plan.get("status")!="READY_FOR_PREFLIGHT":
        raise RuntimeError(
            "Update plan is not ready for execution."
        )

    manifest=load_manifest(session_id)

    if not manifest:
        raise RuntimeError(
            "Protection manifest is unavailable."
        )

    if manifest.get("session_id")!=session_id:
        raise RuntimeError(
            "Protection manifest session mismatch."
        )

    if manifest.get("schema_version")!=2:
        raise RuntimeError(
            "Update execution requires protection manifest schema 2."
        )

    if manifest.get("verified") is not True:
        raise RuntimeError(
            "Protection manifest is not verified."
        )

    host=_host_for_session(
        session,
        hosts,
    )

    preflight=run_verify(
        plan,
        host,
    )

    if preflight.get("status")!="READY":
        raise RuntimeError(
            "Update preflight is not READY."
        )

    rollback=verify_rollback(
        manifest,
        host,
    )

    if (
        rollback.get("status")!="READY"
        or rollback.get("verified") is not True
    ):
        raise RuntimeError(
            "Rollback is not READY."
        )

    rollback_plan=build_rollback_plan(
        manifest,
    )

    if rollback_plan.get("status")!="READY":
        raise RuntimeError(
            "Rollback plan is not READY."
        )

    update_actions=_actions(
        plan,
        "update",
    )

    validate_actions=_actions(
        plan,
        "validate",
    )

    for action in update_actions:
        action_type=action.get("type")

        if action_type not in UPDATE_ACTIONS:
            raise RuntimeError(
                "No update executor for %s."
                % action_type
            )

    for action in validate_actions:
        action_type=action.get("type")

        if action_type not in VALIDATE_ACTIONS:
            raise RuntimeError(
                "No validation executor for %s."
                % action_type
            )

    return {
        "status":"READY",
        "session":session,
        "manifest":manifest,
        "host":host,
        "preflight":preflight,
        "rollback":rollback,
        "rollback_plan":rollback_plan,
        "update_actions":update_actions,
        "validate_actions":validate_actions,
    }


def build_update_state(gate):
    session=gate["session"]
    session_id=session["id"]

    steps=[]

    for action in gate["update_actions"]:
        action_type=action.get("type")

        steps.append({
            "index":len(steps)+1,
            "phase":"update",
            "type":action_type,
            "mutating":action_type in MUTATING_ACTIONS,
            "status":"pending",
        })

    for action in gate["validate_actions"]:
        steps.append({
            "index":len(steps)+1,
            "phase":"validate",
            "type":action.get("type"),
            "mutating":False,
            "status":"pending",
        })

    return {
        "schema_version":1,
        "session_id":session_id,
        "status":"ready",
        "mutation_started":False,
        "rollback_required":False,
        "created_at":int(time.time()),
        "updated_at":int(time.time()),
        "steps":steps,
    }


def prepare_update_execution(
    session_id,
    hosts,
):
    existing=load_update_state(
        session_id
    )

    if existing:
        raise RuntimeError(
            "Update execution state already exists."
        )

    gate=verify_execution_gate(
        session_id,
        hosts,
    )

    state=build_update_state(gate)

    save_update_state(
        session_id,
        state,
    )

    persisted=load_update_state(
        session_id
    )

    if persisted!=state:
        raise RuntimeError(
            "Update execution state persistence verification failed."
        )

    return {
        "status":"READY",
        "session_id":session_id,
        "preflight":gate["preflight"],
        "rollback":gate["rollback"],
        "rollback_plan":gate["rollback_plan"],
        "state":persisted,
    }


def execute_update(
    session_id,
    hosts,
    live=False,
):
    if live is not True:
        raise RuntimeError(
            "Live update execution is not enabled."
        )

    raise RuntimeError(
        "Live update dispatcher is not enabled."
    )


def _persist_step_state(
    session_id,
    state,
    index,
    status,
    result=None,
    error=None,
):
    step=state["steps"][index]
    step["status"]=status
    step["updated_at"]=int(time.time())

    if result is not None:
        step["result"]=result

    if error is not None:
        step["error"]=str(error)

    state["updated_at"]=int(time.time())

    save_update_state(
        session_id,
        state,
    )

    persisted=load_update_state(
        session_id
    )

    if not persisted:
        raise RuntimeError(
            "Persisted update state disappeared."
        )

    return persisted


def execute_update_journaled(
    session_id,
    hosts,
    live=False,
    update_actions=None,
    validate_actions=None,
):
    if live is not True:
        raise RuntimeError(
            "Live journaled update execution is not enabled."
        )

    existing=load_update_state(
        session_id
    )

    if existing:
        raise RuntimeError(
            "Update execution state already exists."
        )

    gate=verify_execution_gate(
        session_id,
        hosts,
    )

    state=build_update_state(gate)

    save_update_state(
        session_id,
        state,
    )

    update_registry=(
        UPDATE_ACTIONS
        if update_actions is None
        else update_actions
    )

    validate_registry=(
        VALIDATE_ACTIONS
        if validate_actions is None
        else validate_actions
    )

    actions=(
        [
            ("update",action)
            for action in gate["update_actions"]
        ]
        +
        [
            ("validate",action)
            for action in gate["validate_actions"]
        ]
    )

    session=gate["session"]
    host=gate["host"]

    session["status"]="executing"
    session["execution_started_at"]=int(time.time())
    save_session(session)

    try:
        for index,(phase,action) in enumerate(actions):
            action_type=action.get("type")

            if phase=="update":
                handler=update_registry.get(
                    action_type
                )
            else:
                handler=validate_registry.get(
                    action_type
                )

            if not handler:
                raise RuntimeError(
                    "No %s executor for %s."
                    % (
                        phase,
                        action_type,
                    )
                )

            if (
                phase=="update"
                and action_type in MUTATING_ACTIONS
            ):
                state["mutation_started"]=True

            state=_persist_step_state(
                session_id,
                state,
                index,
                "running",
            )

            try:
                result=handler(
                    action,
                    host,
                )
            except Exception as exc:
                state["status"]="failed"
                state["rollback_required"]=bool(
                    state.get(
                        "mutation_started"
                    )
                )

                state=_persist_step_state(
                    session_id,
                    state,
                    index,
                    "failed",
                    error=exc,
                )

                state["status"]="failed"
                state["rollback_required"]=bool(
                    state.get(
                        "mutation_started"
                    )
                )
                state["error"]=str(exc)
                state["failed_at"]=int(time.time())
                save_update_state(
                    session_id,
                    state,
                )

                session=load_session(
                    session_id
                )
                session["status"]=(
                    "rollback_required"
                    if state["rollback_required"]
                    else "update_failed"
                )
                session["update_error"]=str(exc)
                session["update_failed_at"]=int(
                    time.time()
                )
                save_session(session)

                # Only recover runtime automatically for a failed Forgejo API
                # validation. Never restore persistent data implicitly.
                if (action_type=="forgejo_api" and state["rollback_required"]
                        and update_actions is None and validate_actions is None):
                    try:
                        verify_rollback(gate["manifest"], host)
                        recovery=execute_rollback_journaled(gate["rollback_plan"], host, dry_run=False)
                        previous=dict(action, target=session["plan"]["installed"])
                        VALIDATE_ACTIONS["forgejo_api"](previous, host)
                        state["rollback_required"]=False
                        state["recovery"]=recovery
                        session["status"]="rolled_back"
                    except Exception as recovery_error:
                        state["rollback_error"]=str(recovery_error)
                        session["rollback_error"]=str(recovery_error)
                    save_update_state(session_id,state)
                    save_session(session)

                raise

            state=_persist_step_state(
                session_id,
                state,
                index,
                "completed",
                result=result,
            )

        if update_actions is None and validate_actions is None:
            state["image_retention"]=retain_plan_images(host, session["plan"])

        state["status"]="completed"
        state["rollback_required"]=False
        state["completed_at"]=int(time.time())
        state["updated_at"]=int(time.time())

        save_update_state(
            session_id,
            state,
        )

        session=load_session(
            session_id
        )
        session["status"]="updated"
        session["updated_at"]=int(time.time())
        session.pop("update_error",None)
        save_session(session)

        return {
            "status":"UPDATED",
            "session_id":session_id,
            "state":load_update_state(
                session_id
            ),
        }

    except Exception:
        raise
