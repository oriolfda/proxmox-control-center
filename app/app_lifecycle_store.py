import json
import os
import re
import tempfile

LIFECYCLE_ROOT="/app/data/app-lifecycle"
SAFE_NAME=re.compile(r"^[a-z0-9][a-z0-9_.-]*$")


def _safe_component(value,label):
    value=str(value or "").strip().lower()
    if not SAFE_NAME.fullmatch(value):
        raise RuntimeError(f"Invalid {label} for lifecycle store.")
    return value


def _store_path(vmid,app):
    vmid=int(vmid)
    if vmid<1:
        raise RuntimeError("Invalid target for lifecycle store.")

    app=_safe_component(app,"application")
    directory=os.path.join(LIFECYCLE_ROOT,f"CT{vmid}")
    return directory,os.path.join(directory,f"{app}.json")


def load_app_lifecycle(vmid,app):
    _,path=_store_path(vmid,app)

    try:
        with open(path,"r",encoding="utf-8") as handle:
            data=json.load(handle)
    except FileNotFoundError:
        return {}

    if not isinstance(data,dict):
        raise RuntimeError("Invalid application lifecycle store.")

    return data


def save_app_lifecycle(vmid,app,data):
    directory,path=_store_path(vmid,app)

    if not isinstance(data,dict):
        raise RuntimeError("Invalid application lifecycle data.")

    os.makedirs(directory,mode=0o700,exist_ok=True)
    os.chmod(directory,0o700)

    fd,tmp=tempfile.mkstemp(
        prefix=f".{app}.",
        suffix=".tmp",
        dir=directory,
        text=True,
    )

    try:
        os.fchmod(fd,0o600)

        with os.fdopen(fd,"w",encoding="utf-8") as handle:
            json.dump(
                data,
                handle,
                ensure_ascii=False,
                separators=(",",":"),
            )
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(tmp,path)
        os.chmod(path,0o600)
    except Exception:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


def mark_app_preserved(vmid,app):
    save_app_lifecycle(
        vmid,
        app,
        {
            "state":"preserved",
            "vmid":int(vmid),
            "app":str(app).strip().lower(),
        },
    )


def clear_app_lifecycle(vmid,app):
    _,path=_store_path(vmid,app)

    try:
        os.unlink(path)
        return True
    except FileNotFoundError:
        return False
