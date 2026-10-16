import json
import os
import tempfile


SESSION_ROOT = "/app/data/managed-host-sessions"


def _path(session_id):
    value = str(session_id or "").strip()
    if not value or value in {".", ".."} or "/" in value or "\\" in value:
        raise ValueError("Invalid managed host session id.")
    return os.path.join(SESSION_ROOT, value + ".json")


def save_session(session):
    os.makedirs(SESSION_ROOT, mode=0o700, exist_ok=True)
    os.chmod(SESSION_ROOT, 0o700)
    fd, temporary = tempfile.mkstemp(prefix=".managed-host-", dir=SESSION_ROOT, text=True)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(session, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, _path(session["id"]))
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def load_session(session_id):
    try:
        with open(_path(session_id), "r", encoding="utf-8") as handle:
            session = json.load(handle)
    except FileNotFoundError:
        return None
    if session.get("status") in {"created", "running"}:
        session["status"] = "interrupted"
        session["error"] = (
            "PCC s'ha reiniciat durant la preparació. Repeteix el preflight; "
            "no es marcarà el host managed sense una nova validació."
        )
    return session
