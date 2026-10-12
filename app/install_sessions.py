import json
import os
import tempfile


SESSION_ROOT="/app/data/install-sessions"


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

    _atomic_json(
        os.path.join(
            _session_dir(session_id),
            "session.json",
        ),
        session,
    )


def load_session(session_id):
    path=os.path.join(
        _session_dir(session_id),
        "session.json",
    )

    if not os.path.isfile(path):
        return None

    with open(path,"r",encoding="utf-8") as handle:
        session=json.load(handle)

    if not isinstance(session,dict):
        raise RuntimeError("Persisted install session is invalid.")

    if session.get("id")!=session_id:
        raise RuntimeError("Persisted install session id mismatch.")

    return session


def save_diagnostic(session_id,diagnostic):
    _atomic_json(
        os.path.join(
            _session_dir(session_id),
            "diagnostic.json",
        ),
        {
            "session_id":session_id,
            "diagnostic":str(diagnostic or "")[-12000:],
        },
    )


def load_diagnostic(session_id):
    path=os.path.join(
        _session_dir(session_id),
        "diagnostic.json",
    )

    if not os.path.isfile(path):
        return None

    with open(path,"r",encoding="utf-8") as handle:
        data=json.load(handle)

    if not isinstance(data,dict):
        return None

    return data.get("diagnostic")
