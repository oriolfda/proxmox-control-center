import json
import shlex

from app.update_executor import _run_remote


def _remote_file_metadata(host,path):
    command=(
        "python3 -c "
        + shlex.quote(
            "import hashlib,json,os,sys;"
            "p=sys.argv[1];"
            "assert os.path.isfile(p),'File not found: '+p;"
            "h=hashlib.sha256();"
            "f=open(p,'rb');"
            "[(h.update(chunk)) for chunk in iter(lambda:f.read(1048576),b'')];"
            "f.close();"
            "print(json.dumps({'size':os.path.getsize(p),'sha256':h.hexdigest()}))"
        )
        + " "
        + shlex.quote(path)
    )

    return json.loads(
        _run_remote(host,command)
    )


def _verify_compose_backup(action,host):
    source=action.get("source")
    backup=action.get("backup")
    expected_size=action.get("size")
    expected_sha256=action.get("sha256")

    if not source or not backup:
        raise RuntimeError(
            "Compose rollback metadata is incomplete."
        )

    if expected_size is None or not expected_sha256:
        raise RuntimeError(
            "Compose backup integrity metadata is incomplete."
        )

    metadata=_remote_file_metadata(
        host,
        backup,
    )

    if int(metadata["size"])!=int(expected_size):
        raise RuntimeError(
            "Compose backup size does not match manifest."
        )

    if metadata["sha256"]!=expected_sha256:
        raise RuntimeError(
            "Compose backup SHA-256 does not match manifest."
        )

    return {
        "type":"compose_backup",
        "status":"READY",
        "verified":True,
        "source":source,
        "backup":backup,
        "size":metadata["size"],
        "sha256":metadata["sha256"],
    }


def _verify_http_api_backup(action,host):
    artifact=action.get("artifact") or {}

    path=artifact.get("host_path")
    expected_size=artifact.get("size")
    expected_sha256=artifact.get("sha256")

    if not path:
        raise RuntimeError(
            "Protected artifact path is unavailable."
        )

    if expected_size is None or not expected_sha256:
        raise RuntimeError(
            "Protected artifact integrity metadata is incomplete."
        )

    metadata=_remote_file_metadata(
        host,
        path,
    )

    if int(metadata["size"])!=int(expected_size):
        raise RuntimeError(
            "Protected artifact size does not match manifest."
        )

    if metadata["sha256"]!=expected_sha256:
        raise RuntimeError(
            "Protected artifact SHA-256 does not match manifest."
        )

    return {
        "type":"http_api_backup",
        "status":"READY",
        "verified":True,
        "artifact":{
            "host_path":path,
            "size":metadata["size"],
            "sha256":metadata["sha256"],
        },
    }


VERIFY_ACTIONS={
    "compose_backup":_verify_compose_backup,
    "http_api_backup":_verify_http_api_backup,
}


def _verify_original_image(component,host):
    service=component.get("service")
    image=component.get("image")
    image_id=component.get("image_id")
    repo_digests=component.get("repo_digests")

    if not service or not image or not image_id:
        raise RuntimeError(
            "Rollback immutable image metadata is incomplete."
        )

    if not image_id.startswith("sha256:"):
        raise RuntimeError(
            "Rollback immutable image ID is invalid."
        )

    if not isinstance(repo_digests,list):
        raise RuntimeError(
            "Rollback image RepoDigests metadata is invalid."
        )

    if component.get("verified") is not True:
        raise RuntimeError(
            "Rollback immutable image identity is not verified."
        )

    command=(
        "set -eu; "
        "ACTUAL_ID=$(docker image inspect "
        + shlex.quote(image_id)
        + " --format '{{.Id}}'); "
        "test -n \"$ACTUAL_ID\"; "
        "test \"$ACTUAL_ID\" = "
        + shlex.quote(image_id)
        + "; "
        "printf '%s\\n' \"$ACTUAL_ID\""
    )

    actual_id=_run_remote(
        host,
        command,
    ).strip()

    if actual_id!=image_id:
        raise RuntimeError(
            "Local rollback image identity does not match manifest."
        )

    return {
        "service":service,
        "image":image,
        "image_id":image_id,
        "repo_digests":repo_digests,
        "status":"VERIFIED",
        "verified":True,
    }


def verify_rollback(manifest,host):
    if not isinstance(manifest,dict):
        raise RuntimeError(
            "Rollback manifest is invalid."
        )

    if manifest.get("verified") is not True:
        raise RuntimeError(
            "Rollback manifest is not verified."
        )

    if manifest.get("schema_version")!=2:
        raise RuntimeError(
            "Rollback requires protection manifest schema 2."
        )

    actions=manifest.get(
        "protection_actions"
    ) or []

    if not actions:
        raise RuntimeError(
            "Rollback manifest contains no protection actions."
        )

    results=[]

    for action in actions:
        action_type=action.get("type")
        handler=VERIFY_ACTIONS.get(action_type)

        if not handler:
            raise RuntimeError(
                "No rollback verifier for protection type: %s"
                % action_type
            )

        result=handler(
            action,
            host,
        )

        results.append(result)

    if not all(
        result.get("verified") is True
        for result in results
    ):
        raise RuntimeError(
            "Rollback verification failed."
        )

    original_images=manifest.get(
        "original_images"
    ) or []

    if not original_images:
        raise RuntimeError(
            "Rollback manifest contains no original images."
        )

    image_results=[]

    for component in original_images:
        image_results.append(
            _verify_original_image(
                component,
                host,
            )
        )

    if not all(
        result.get("verified") is True
        for result in image_results
    ):
        raise RuntimeError(
            "Rollback immutable image verification failed."
        )

    return {
        "status":"READY",
        "verified":True,
        "session_id":manifest.get("session_id"),
        "actions":results,
        "original_images":original_images,
        "image_verification":image_results,
    }


def build_rollback_plan(manifest):
    if not isinstance(manifest,dict):
        raise RuntimeError(
            "Rollback manifest is invalid."
        )

    if manifest.get("verified") is not True:
        raise RuntimeError(
            "Rollback manifest is not verified."
        )

    if manifest.get("schema_version")!=2:
        raise RuntimeError(
            "Rollback plan requires protection manifest schema 2."
        )

    original_images=manifest.get(
        "original_images"
    ) or []

    if not original_images:
        raise RuntimeError(
            "Rollback contains no original images."
        )

    for component in original_images:
        service=component.get("service")
        image=component.get("image")
        image_id=component.get("image_id")
        repo_digests=component.get("repo_digests")

        if not service or not image or not image_id:
            raise RuntimeError(
                "Original immutable image metadata is incomplete."
            )

        if not image_id.startswith("sha256:"):
            raise RuntimeError(
                "Original immutable image ID is invalid."
            )

        if not isinstance(repo_digests,list):
            raise RuntimeError(
                "Original image RepoDigests metadata is invalid."
            )

        if component.get("verified") is not True:
            raise RuntimeError(
                "Original immutable image identity is not verified."
            )

    compose=manifest.get("compose") or {}
    compose_file=compose.get("file")

    if not compose_file:
        raise RuntimeError(
            "Rollback compose file is unavailable."
        )

    protection_actions=manifest.get(
        "protection_actions"
    ) or []

    compose_backups=[
        action
        for action in protection_actions
        if action.get("type")=="compose_backup"
        and action.get("verified") is True
    ]

    if len(compose_backups)!=1:
        raise RuntimeError(
            "Rollback requires exactly one verified compose backup."
        )

    backup=compose_backups[0]

    services=[]

    for component in original_images:
        service=component.get("service")
        image=component.get("image")

        if not service or not image:
            raise RuntimeError(
                "Original image metadata is incomplete."
            )

        services.append(service)

    recovery_artifacts=[]

    for action in protection_actions:
        if (
            action.get("type")!="compose_backup"
            and action.get("verified") is True
        ):
            recovery_artifacts.append(action)

    return {
        "status":"READY",
        "session_id":manifest.get("session_id"),
        "runtime":[
            {
                "type":"restore_file",
                "source":backup.get("backup"),
                "target":backup.get("source"),
                "sha256":backup.get("sha256"),
            },
            {
                "type":"restore_image_reference",
                "components":original_images,
            },
            {
                "type":"compose_image_match",
                "compose_file":compose_file,
                "components":original_images,
            },
            {
                "type":"compose_up",
                "compose_file":compose_file,
                "services":services,
            },
            {
                "type":"container_running",
                "compose_file":compose_file,
                "services":services,
            },
        ],
        "original_images":original_images,
        "recovery_artifacts":recovery_artifacts,
        "data_restore_required":False,
    }



def _live_restore_file(action,host):
    source=action.get("source")
    target=action.get("target")
    expected_sha256=action.get("sha256")

    if not source or not target or not expected_sha256:
        raise RuntimeError(
            "Restore file action is incomplete."
        )

    metadata=_remote_file_metadata(host,source)

    if metadata.get("sha256")!=expected_sha256:
        raise RuntimeError(
            "Restore source SHA-256 does not match rollback plan."
        )

    command=(
        "sudo /usr/local/sbin/controlcenter-compose-file restore "
        + shlex.quote(source)
        + " "
        + shlex.quote(target)
        + " "
        + shlex.quote(expected_sha256)
    )

    _run_remote(host,command,timeout=30)

    restored=_remote_file_metadata(host,target)

    if restored.get("sha256")!=expected_sha256:
        raise RuntimeError(
            "Restored Compose SHA-256 does not match rollback plan."
        )

    return {
        "type":"restore_file",
        "status":"OK",
        "source":source,
        "target":target,
        "sha256":restored["sha256"],
    }


def _live_restore_image_reference(action,host):
    components=action.get("components") or []

    if not components:
        raise RuntimeError(
            "Restore image reference action contains no components."
        )

    results=[]

    for component in components:
        service=component.get("service")
        image=component.get("image")
        image_id=component.get("image_id")

        if not service or not image or not image_id:
            raise RuntimeError(
                "Restore image reference metadata is incomplete."
            )

        if not image_id.startswith("sha256:"):
            raise RuntimeError(
                "Restore image reference contains an invalid image ID."
            )

        command=(
            "set -eu; "
            "SOURCE_ID=$(docker image inspect "
            + shlex.quote(image_id)
            + " --format '{{.Id}}'); "
            "test \"$SOURCE_ID\" = "
            + shlex.quote(image_id)
            + "; "
            "docker image tag "
            + shlex.quote(image_id)
            + " "
            + shlex.quote(image)
            + "; "
            "TARGET_ID=$(docker image inspect "
            + shlex.quote(image)
            + " --format '{{.Id}}'); "
            "test \"$TARGET_ID\" = "
            + shlex.quote(image_id)
            + "; "
            "printf '%s\\n' \"$TARGET_ID\""
        )

        actual=_run_remote(
            host,
            command,
            timeout=30,
        ).strip()

        if actual!=image_id:
            raise RuntimeError(
                "Restored image reference does not resolve to protected image ID."
            )

        results.append({
            "service":service,
            "image":image,
            "image_id":image_id,
            "status":"OK",
        })

    return {
        "type":"restore_image_reference",
        "status":"OK",
        "components":results,
    }


def _live_compose_image_match(action,host):
    compose_file=action.get("compose_file")
    components=action.get("components") or []

    if not compose_file or not components:
        raise RuntimeError(
            "Compose image verification action is incomplete."
        )

    configured={
        line.strip()
        for line in _run_remote(
            host,
            "sudo -n /usr/local/sbin/controlcenter-compose config-images "
            + shlex.quote(compose_file),
        ).splitlines()
        if line.strip()
    }

    results=[]

    for component in components:
        service=component.get("service")
        image=component.get("image")
        image_id=component.get("image_id")

        if not service or not image or not image_id:
            raise RuntimeError(
                "Compose image identity metadata is incomplete."
            )

        if image not in configured:
            raise RuntimeError(
                "Restored Compose does not reference protected image: "
                + image
            )

        actual=_run_remote(
            host,
            "docker image inspect "
            + shlex.quote(image)
            + " --format '{{.Id}}'",
        ).strip()

        if actual!=image_id:
            raise RuntimeError(
                "Compose image reference does not resolve to protected image ID."
            )

        results.append({
            "service":service,
            "image":image,
            "image_id":image_id,
            "verified":True,
        })

    return {
        "type":"compose_image_match",
        "status":"OK",
        "components":results,
    }


def _live_compose_up(action,host):
    compose_file=action.get("compose_file")
    services=action.get("services") or []

    if not compose_file or not services:
        raise RuntimeError(
            "Compose up action is incomplete."
        )

    command=(
        "sudo -n /usr/local/sbin/controlcenter-compose up "
        + shlex.quote(compose_file)
        + " "
        + " ".join(
            shlex.quote(service)
            for service in services
        )
    )

    _run_remote(host,command,timeout=180)

    return {
        "type":"compose_up",
        "status":"OK",
        "services":services,
    }


def _live_container_running(action,host):
    compose_file=action.get("compose_file")
    services=action.get("services") or []

    if not compose_file:
        raise RuntimeError(
            "Compose file is unavailable."
        )

    if not services:
        raise RuntimeError(
            "Container validation action is incomplete."
        )

    results=[]

    for service in services:
        command=(
            "set -eu; "
            "CID=$(sudo -n /usr/local/sbin/controlcenter-compose "
            "ps-q "
            + shlex.quote(compose_file)
            + " "
            + shlex.quote(service)
            + "); "
            "test -n \"$CID\"; "
            "docker inspect -f "
            + shlex.quote("{{.State.Running}}")
            + " \"$CID\""
        )

        output=_run_remote(
            host,
            command,
        ).strip()

        if output.lower()!="true":
            raise RuntimeError(
                "Container is not running: "+service
            )

        results.append(service)

    return {
        "type":"container_running",
        "status":"OK",
        "services":results,
    }


LIVE_ACTIONS={
    "restore_file":_live_restore_file,
    "restore_image_reference":_live_restore_image_reference,
    "compose_image_match":_live_compose_image_match,
    "compose_up":_live_compose_up,
    "container_running":_live_container_running,
}


def _dry_run_restore_file(action,host):
    source=action.get("source")
    target=action.get("target")
    expected_sha256=action.get("sha256")

    if not source or not target or not expected_sha256:
        raise RuntimeError(
            "Restore file action is incomplete."
        )

    metadata=_remote_file_metadata(
        host,
        source,
    )

    if metadata.get("sha256")!=expected_sha256:
        raise RuntimeError(
            "Restore source SHA-256 does not match rollback plan."
        )

    return {
        "type":"restore_file",
        "status":"WOULD_EXECUTE",
        "source":source,
        "target":target,
        "sha256":metadata["sha256"],
    }


def _dry_run_restore_image_reference(action,host):
    components=action.get("components") or []

    if not components:
        raise RuntimeError(
            "Restore image reference action contains no components."
        )

    results=[]

    for component in components:
        service=component.get("service")
        image=component.get("image")
        image_id=component.get("image_id")

        if not service or not image or not image_id:
            raise RuntimeError(
                "Restore image reference metadata is incomplete."
            )

        command=(
            "set -eu; "
            "ACTUAL_ID=$(docker image inspect "
            + shlex.quote(image_id)
            + " --format '{{.Id}}'); "
            "test -n \"$ACTUAL_ID\"; "
            "test \"$ACTUAL_ID\" = "
            + shlex.quote(image_id)
        )

        _run_remote(
            host,
            command,
        )

        results.append({
            "service":service,
            "image":image,
            "image_id":image_id,
            "status":"WOULD_EXECUTE",
        })

    return {
        "type":"restore_image_reference",
        "status":"WOULD_EXECUTE",
        "components":results,
    }


def _dry_run_compose_image_match(action,host):
    compose_file=action.get("compose_file")
    components=action.get("components") or []

    if not compose_file or not components:
        raise RuntimeError(
            "Compose image verification action is incomplete."
        )

    command=(
        "sudo -n /usr/local/sbin/controlcenter-compose config-images "
        + shlex.quote(compose_file)
    )

    output=_run_remote(
        host,
        command,
    )

    current_images={
        line.strip()
        for line in output.splitlines()
        if line.strip()
    }

    expected_images={
        component.get("image")
        for component in components
        if component.get("image")
    }

    if not expected_images:
        raise RuntimeError(
            "Rollback contains no expected images."
        )

    return {
        "type":"compose_image_match",
        "status":"DEFERRED_AFTER_RESTORE",
        "compose_file":compose_file,
        "expected_images":sorted(expected_images),
        "current_images":sorted(current_images),
        "reason":"The image match must be evaluated after restore_file.",
    }


def _dry_run_compose_pull(action,host):
    compose_file=action.get("compose_file")
    services=action.get("services") or []

    if not compose_file or not services:
        raise RuntimeError(
            "Compose pull action is incomplete."
        )

    return {
        "type":"compose_pull",
        "status":"WOULD_EXECUTE",
        "compose_file":compose_file,
        "services":services,
    }


def _dry_run_compose_up(action,host):
    compose_file=action.get("compose_file")
    services=action.get("services") or []

    if not compose_file or not services:
        raise RuntimeError(
            "Compose up action is incomplete."
        )

    return {
        "type":"compose_up",
        "status":"WOULD_EXECUTE",
        "compose_file":compose_file,
        "services":services,
    }


def _dry_run_container_running(action,host):
    services=action.get("services") or []

    if not services:
        raise RuntimeError(
            "Container validation action is incomplete."
        )

    return {
        "type":"container_running",
        "status":"WOULD_VALIDATE",
        "services":services,
    }


DRY_RUN_ACTIONS={
    "restore_file":_dry_run_restore_file,
    "restore_image_reference":_dry_run_restore_image_reference,
    "compose_image_match":_dry_run_compose_image_match,
    "compose_up":_dry_run_compose_up,
    "container_running":_dry_run_container_running,
}


def execute_rollback(plan,host,dry_run=True):
    if dry_run is not True:
        raise RuntimeError(
            "Live rollback execution is not enabled."
        )

    if not isinstance(plan,dict):
        raise RuntimeError(
            "Rollback plan is invalid."
        )

    if plan.get("status")!="READY":
        raise RuntimeError(
            "Rollback plan is not READY."
        )

    actions=plan.get("runtime") or []

    if not actions:
        raise RuntimeError(
            "Rollback plan contains no runtime actions."
        )

    results=[]

    for action in actions:
        action_type=action.get("type")
        handler=DRY_RUN_ACTIONS.get(action_type)

        if not handler:
            raise RuntimeError(
                "No dry-run rollback executor for: %s"
                % action_type
            )

        results.append(
            handler(
                action,
                host,
            )
        )

    return {
        "status":"DRY_RUN_READY",
        "dry_run":True,
        "session_id":plan.get("session_id"),
        "actions":results,
        "data_restore_executed":False,
    }


def create_rollback_state(plan):
    import time

    if not isinstance(plan,dict):
        raise RuntimeError(
            "Rollback plan is invalid."
        )

    if plan.get("status")!="READY":
        raise RuntimeError(
            "Rollback plan is not READY."
        )

    session_id=plan.get("session_id")

    if not session_id:
        raise RuntimeError(
            "Rollback session id is unavailable."
        )

    runtime=plan.get("runtime") or []

    if not runtime:
        raise RuntimeError(
            "Rollback plan contains no runtime actions."
        )

    steps=[]

    for index,action in enumerate(runtime,1):
        action_type=action.get("type")

        if not action_type:
            raise RuntimeError(
                "Rollback action type is unavailable."
            )

        steps.append({
            "index":index,
            "type":action_type,
            "status":"pending",
            "started_at":None,
            "completed_at":None,
            "error":None,
        })

    now=int(time.time())

    return {
        "schema_version":1,
        "session_id":session_id,
        "created_at":now,
        "updated_at":now,
        "status":"pending",
        "current_step":None,
        "steps":steps,
        "data_restore_executed":False,
    }


def _rollback_step(state,index):
    for step in state.get("steps") or []:
        if step.get("index")==index:
            return step

    raise RuntimeError(
        "Rollback step does not exist."
    )


def start_rollback_step(state,index):
    import copy
    import time

    state=copy.deepcopy(state)

    if state.get("status") not in (
        "pending",
        "running",
    ):
        raise RuntimeError(
            "Rollback is not executable in its current state."
        )

    step=_rollback_step(
        state,
        index,
    )

    if step.get("status")!="pending":
        raise RuntimeError(
            "Rollback step is not pending."
        )

    for previous in state.get("steps") or []:
        if previous.get("index",0)>=index:
            continue

        if previous.get("status")!="completed":
            raise RuntimeError(
                "Previous rollback steps are not completed."
            )

    running=[
        item
        for item in state.get("steps") or []
        if item.get("status")=="running"
    ]

    if running:
        raise RuntimeError(
            "Another rollback step is already running."
        )

    now=int(time.time())

    step["status"]="running"
    step["started_at"]=now
    step["completed_at"]=None
    step["error"]=None

    state["status"]="running"
    state["current_step"]=index
    state["updated_at"]=now

    return state


def complete_rollback_step(state,index):
    import copy
    import time

    state=copy.deepcopy(state)

    step=_rollback_step(
        state,
        index,
    )

    if step.get("status")!="running":
        raise RuntimeError(
            "Rollback step is not running."
        )

    if state.get("current_step")!=index:
        raise RuntimeError(
            "Rollback current step mismatch."
        )

    now=int(time.time())

    step["status"]="completed"
    step["completed_at"]=now
    step["error"]=None

    pending=[
        item
        for item in state.get("steps") or []
        if item.get("status")=="pending"
    ]

    state["current_step"]=None
    state["updated_at"]=now

    if pending:
        state["status"]="running"
    else:
        state["status"]="completed"

    return state


def fail_rollback_step(state,index,error):
    import copy
    import time

    state=copy.deepcopy(state)

    step=_rollback_step(
        state,
        index,
    )

    if step.get("status")!="running":
        raise RuntimeError(
            "Rollback step is not running."
        )

    if state.get("current_step")!=index:
        raise RuntimeError(
            "Rollback current step mismatch."
        )

    now=int(time.time())

    step["status"]="failed"
    step["completed_at"]=now
    step["error"]=str(error)

    state["status"]="failed"
    state["current_step"]=None
    state["updated_at"]=now

    return state


def inspect_rollback_recovery(state):
    running=[
        step
        for step in state.get("steps") or []
        if step.get("status")=="running"
    ]

    if len(running)>1:
        raise RuntimeError(
            "Rollback journal contains multiple running steps."
        )

    if running:
        step=running[0]

        return {
            "status":"INTERRUPTED",
            "safe_to_auto_resume":False,
            "step":step.get("index"),
            "type":step.get("type"),
            "reason":"A rollback step was running when execution stopped.",
        }

    if state.get("status")=="failed":
        failed=[
            step
            for step in state.get("steps") or []
            if step.get("status")=="failed"
        ]

        return {
            "status":"FAILED",
            "safe_to_auto_resume":False,
            "steps":failed,
        }

    if state.get("status")=="completed":
        return {
            "status":"COMPLETED",
            "safe_to_auto_resume":False,
        }

    return {
        "status":"READY",
        "safe_to_auto_resume":True,
    }


def execute_rollback_journaled(
    plan,
    host,
    dry_run=True,
    live_actions=None,
):
    from app.update_sessions import (
        save_rollback_state,
        load_rollback_state,
        save_rollback_dry_run_state,
        load_rollback_dry_run_state,
    )

    if not isinstance(plan,dict):
        raise RuntimeError(
            "Rollback plan is invalid."
        )

    if plan.get("status")!="READY":
        raise RuntimeError(
            "Rollback plan is not READY."
        )

    session_id=plan.get("session_id")

    if not session_id:
        raise RuntimeError(
            "Rollback session id is unavailable."
        )

    if dry_run:
        save_state=save_rollback_dry_run_state
        load_state=load_rollback_dry_run_state
        registry=DRY_RUN_ACTIONS
    else:
        save_state=save_rollback_state
        load_state=load_rollback_state
        registry=(
            LIVE_ACTIONS
            if live_actions is None
            else live_actions
        )

        existing=load_state(session_id)

        if existing:
            recovery=inspect_rollback_recovery(
                existing
            )

            raise RuntimeError(
                "Live rollback journal already exists: %s"
                % recovery.get("status")
            )

    state=create_rollback_state(plan)

    save_state(
        session_id,
        state,
    )

    persisted=load_state(
        session_id
    )

    if (
        not persisted
        or persisted.get("status")!="pending"
    ):
        raise RuntimeError(
            "Initial rollback state was not persisted."
        )

    actions=plan.get("runtime") or []
    results=[]

    for index,action in enumerate(actions,1):
        state=start_rollback_step(
            state,
            index,
        )

        save_state(
            session_id,
            state,
        )

        persisted=load_state(
            session_id
        )

        if (
            persisted.get("current_step")!=index
            or persisted["steps"][index-1].get("status")!="running"
        ):
            raise RuntimeError(
                "Rollback running state was not persisted."
            )

        try:
            action_type=action.get("type")
            handler=registry.get(
                action_type
            )

            if not handler:
                raise RuntimeError(
                    "No %s rollback executor for: %s"
                    % (
                        "dry-run" if dry_run else "live",
                        action_type,
                    )
                )

            result=handler(
                action,
                host,
            )

            results.append(result)

        except Exception as exc:
            state=fail_rollback_step(
                state,
                index,
                exc,
            )

            save_state(
                session_id,
                state,
            )

            raise

        state=complete_rollback_step(
            state,
            index,
        )

        save_state(
            session_id,
            state,
        )

    persisted=load_state(
        session_id
    )

    if persisted.get("status")!="completed":
        raise RuntimeError(
            "Persisted rollback did not complete."
        )

    return {
        "status":(
            "DRY_RUN_COMPLETED"
            if dry_run
            else "ROLLED_BACK"
        ),
        "dry_run":bool(dry_run),
        "session_id":session_id,
        "actions":results,
        "journal":persisted,
        "data_restore_executed":False,
    }
