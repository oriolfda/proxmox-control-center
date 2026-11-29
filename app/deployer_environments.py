"""Independent deployment environments; no Apps inventory dependency."""
import os,json,re,ipaddress
from pathlib import Path
from app.credential_store import set_credential, _atomic_json

def path():
    return Path(os.environ["PCC_DEPLOYER_CONFIG_FILE"]).parent / "environments.json"

def environments():
    p=path()
    return json.loads(p.read_text()) if p.exists() else {}

def save_environment(payload):
    if set(payload)!={"id","address","user","private_key","known_hosts"}:
        raise ValueError("Invalid environment fields")
    name=payload["id"]
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,24}",name):
        raise ValueError("Invalid environment ID")
    ipaddress.ip_address(payload["address"])
    if not re.fullmatch(r"[a-z_][a-z0-9_-]*",payload["user"]):
        raise ValueError("Invalid SSH user")
    if not payload["private_key"] or not payload["known_hosts"]:
        raise ValueError("SSH key and verified host key required")
    rows=environments()
    if name in rows:
        raise ValueError("Environment already exists")
    ref="credential:deployer-ssh/"+name
    host={"id":name,"name":name,"ip":payload["address"],"credential_refs":{"ssh":ref},"endpoints":{"ssh":{"user":payload["user"],"port":22,"host_key_records":payload["known_hosts"]}}}
    set_credential(ref,{"private_key":payload["private_key"]},kind="ssh-private-key",label=name)
    from app.remote import run
    run(host,"docker info --format '{{.ServerVersion}}' && docker compose version",timeout=15)
    rows[name]=host
    _atomic_json(str(path()),rows)
    return {"ok":True}

def host_for(target_id):
    if not target_id.startswith("test-"):
        raise ValueError("QA only")
    return environments()[target_id[5:]]
