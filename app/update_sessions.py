import json
import os
import tempfile


SESSION_ROOT="/app/data/update-sessions"


def _session_dir(session_id):
    value=str(session_id or "").strip()

    if not value:
        raise RuntimeError("Session id is unavailable.")

    if value in (".","..") or "/" in value or "\\" in value:
        raise RuntimeError("Invalid session id.")

    return os.path.join(SESSION_ROOT,value)


def _atomic_json(path,data):
    directory=os.path.dirname(path)
    os.makedirs(directory,exist_ok=True)

    fd,tmp=tempfile.mkstemp(
        prefix=".tmp-",
        suffix=".json",
        dir=directory,
    )

    try:
        with os.fdopen(fd,"w",encoding="utf-8") as handle:
            json.dump(
                data,
                handle,
                indent=2,
                ensure_ascii=False,
                sort_keys=True,
            )
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(tmp,path)

        dir_fd=os.open(directory,os.O_DIRECTORY)

        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)

    except Exception:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


def save_session(session):
    session_id=session.get("id")

    if not session_id:
        raise RuntimeError("Session has no id.")

    path=os.path.join(
        _session_dir(session_id),
        "session.json",
    )

    _atomic_json(path,session)

    return path


def load_session(session_id):
    path=os.path.join(
        _session_dir(session_id),
        "session.json",
    )

    if not os.path.isfile(path):
        return None

    with open(path,"r",encoding="utf-8") as handle:
        data=json.load(handle)

    if not isinstance(data,dict):
        raise RuntimeError("Persisted session is invalid.")

    if data.get("id")!=session_id:
        raise RuntimeError("Persisted session id mismatch.")

    return data


def save_manifest(session_id,manifest):
    path=os.path.join(
        _session_dir(session_id),
        "protection-manifest.json",
    )

    if os.path.exists(path):
        raise RuntimeError(
            "Protection manifest already exists."
        )

    _atomic_json(path,manifest)

    return path


def load_manifest(session_id):
    path=os.path.join(
        _session_dir(session_id),
        "protection-manifest.json",
    )

    if not os.path.isfile(path):
        return None

    with open(path,"r",encoding="utf-8") as handle:
        data=json.load(handle)

    if not isinstance(data,dict):
        raise RuntimeError("Protection manifest is invalid.")

    return data


def save_rollback_state(session_id,state):
    if not isinstance(state,dict):
        raise RuntimeError(
            "Rollback state is invalid."
        )

    if state.get("session_id")!=session_id:
        raise RuntimeError(
            "Rollback state session id mismatch."
        )

    path=os.path.join(
        _session_dir(session_id),
        "rollback-state.json",
    )

    _atomic_json(path,state)

    return path


def load_rollback_state(session_id):
    path=os.path.join(
        _session_dir(session_id),
        "rollback-state.json",
    )

    if not os.path.isfile(path):
        return None

    with open(
        path,
        "r",
        encoding="utf-8",
    ) as handle:
        data=json.load(handle)

    if not isinstance(data,dict):
        raise RuntimeError(
            "Persisted rollback state is invalid."
        )

    if data.get("session_id")!=session_id:
        raise RuntimeError(
            "Persisted rollback state session id mismatch."
        )

    return data


def save_rollback_dry_run_state(session_id,state):
    if not isinstance(state,dict):
        raise RuntimeError(
            "Rollback dry-run state is invalid."
        )

    if state.get("session_id")!=session_id:
        raise RuntimeError(
            "Rollback dry-run session id mismatch."
        )

    path=os.path.join(
        _session_dir(session_id),
        "rollback-dry-run-state.json",
    )

    _atomic_json(path,state)

    return path


def load_rollback_dry_run_state(session_id):
    path=os.path.join(
        _session_dir(session_id),
        "rollback-dry-run-state.json",
    )

    if not os.path.isfile(path):
        return None

    with open(
        path,
        "r",
        encoding="utf-8",
    ) as handle:
        state=json.load(handle)

    if not isinstance(state,dict):
        raise RuntimeError(
            "Persisted rollback dry-run state is invalid."
        )

    if state.get("session_id")!=session_id:
        raise RuntimeError(
            "Persisted rollback dry-run session id mismatch."
        )

    return state


def save_update_state(session_id,state):
    if not isinstance(state,dict):
        raise RuntimeError(
            "Update state is invalid."
        )

    if state.get("session_id")!=session_id:
        raise RuntimeError(
            "Update state session id mismatch."
        )

    path=os.path.join(
        _session_dir(session_id),
        "update-state.json",
    )

    _atomic_json(path,state)

    return path


def load_update_state(session_id):
    path=os.path.join(
        _session_dir(session_id),
        "update-state.json",
    )

    if not os.path.isfile(path):
        return None

    with open(
        path,
        "r",
        encoding="utf-8",
    ) as handle:
        state=json.load(handle)

    if not isinstance(state,dict):
        raise RuntimeError(
            "Persisted update state is invalid."
        )

    if state.get("session_id")!=session_id:
        raise RuntimeError(
            "Persisted update state session id mismatch."
        )

    return state
