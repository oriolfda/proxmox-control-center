import json
import os
import re
import tempfile

SECRET_ROOT="/app/data/app-secrets"
SAFE_NAME=re.compile(r"^[a-z0-9][a-z0-9_.-]*$")


def _safe_component(value,label):
    value=str(value or "").strip().lower()
    if not SAFE_NAME.fullmatch(value):
        raise RuntimeError(f"Invalid {label} for secret store.")
    return value


def _store_path(vmid,app):
    vmid=int(vmid)
    if vmid<1:
        raise RuntimeError("Invalid target for secret store.")

    app=_safe_component(app,"application")
    directory=os.path.join(SECRET_ROOT,f"CT{vmid}")
    return directory,os.path.join(directory,f"{app}.json")


def load_app_secrets(vmid,app):
    _,path=_store_path(vmid,app)

    try:
        with open(path,"r",encoding="utf-8") as handle:
            data=json.load(handle)
    except FileNotFoundError:
        return {}

    if not isinstance(data,dict):
        raise RuntimeError("Invalid application secret store.")

    return data


def save_app_secrets(vmid,app,secrets):
    directory,path=_store_path(vmid,app)

    if not isinstance(secrets,dict):
        raise RuntimeError("Invalid application secrets.")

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
                secrets,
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



def app_secrets_exist(vmid,app):
    _,path=_store_path(vmid,app)
    return os.path.isfile(path)


def delete_app_secrets(vmid,app):
    _,path=_store_path(vmid,app)

    try:
        os.unlink(path)
        return True
    except FileNotFoundError:
        return False
