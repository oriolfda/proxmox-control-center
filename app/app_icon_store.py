import json
import os
import re
import tempfile

ICON_ROOT="/app/data/app-icons"
SAFE_NAME=re.compile(r"^[a-z0-9][a-z0-9_.-]*$")
ALLOWED_ICON=re.compile(
    r"^/static/icons/(?:(?:truenas|dashboard)/)?[a-zA-Z0-9_.-]+\.(?:svg|png|webp)$"
)


def _safe_app(value):
    value=str(value or "").strip().lower()
    if not SAFE_NAME.fullmatch(value):
        raise RuntimeError("Invalid application for icon store.")
    return value


def _path(vmid,app):
    vmid=int(vmid)
    if vmid<1:
        raise RuntimeError("Invalid target for icon store.")

    app=_safe_app(app)
    directory=os.path.join(ICON_ROOT,f"CT{vmid}")
    return directory,os.path.join(directory,f"{app}.json")


def load_app_icon(vmid,app):
    _,path=_path(vmid,app)

    try:
        with open(path,"r",encoding="utf-8") as handle:
            data=json.load(handle)
    except FileNotFoundError:
        return None

    icon=data.get("icon") if isinstance(data,dict) else None

    if not icon or not ALLOWED_ICON.fullmatch(str(icon)):
        return None

    return str(icon)


def save_app_icon(vmid,app,icon):
    if not ALLOWED_ICON.fullmatch(str(icon or "")):
        raise RuntimeError("Invalid application icon.")

    directory,path=_path(vmid,app)
    os.makedirs(directory,mode=0o700,exist_ok=True)
    os.chmod(directory,0o700)

    fd,tmp=tempfile.mkstemp(
        prefix=".",
        suffix=".tmp",
        dir=directory,
        text=True,
    )

    try:
        os.fchmod(fd,0o600)

        with os.fdopen(fd,"w",encoding="utf-8") as handle:
            json.dump(
                {"icon":str(icon)},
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


def delete_app_icon(vmid,app):
    _,path=_path(vmid,app)

    try:
        os.unlink(path)
        return True
    except FileNotFoundError:
        return False
