"""Shared Git infrastructure using the PCC credential store."""
import os,json,re
from pathlib import Path
from urllib.parse import urlsplit
from app.credential_store import set_credential,load_credential_secret,_atomic_json

def path():
    return Path(os.environ["PCC_DEPLOYER_CONFIG_FILE"]).parent / "git-services.json"

def services():
    return json.loads(path().read_text()) if path().exists() else {}

def origin(url):
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.query or p.fragment:
        raise ValueError("HTTPS URL required")
    return "https://"+p.netloc.lower()

def save(payload):
    name=payload["id"]
    if name not in ("forgejo","github"):
        raise ValueError("Unknown Git service")
    url=origin(payload["url"])
    rows=services()
    if any(k!=name and v["url"]==url for k,v in rows.items()):
        raise ValueError("Duplicate Git origin")
    ref="credential:git-service/"+name
    if payload.get("token"):
        if not payload.get("username"):
            raise ValueError("Git username required")
        set_credential(ref,{"username":payload["username"],"token":payload["token"]},kind="git-https",label=name)
    else:
        load_credential_secret(ref)
    rows[name]={"id":name,"url":url,"credential_ref":ref}
    _atomic_json(str(path()),rows)
    return {"ok":True}

def credentials_for(url):
    for service in services().values():
        if service["url"]==origin(url):
            return load_credential_secret(service["credential_ref"])
    return None
