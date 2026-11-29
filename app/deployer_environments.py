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
    name=payload["id"].strip()
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,24}",name):
        raise ValueError("Invalid environment ID")
    ipaddress.ip_address(payload["address"].strip())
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

def prepare_environment(payload):
    import tempfile,subprocess,shlex
    if set(payload)!={"id","address","user","known_hosts"}:
        raise ValueError("Invalid fields")
    name=payload["id"]
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,24}",name) or name in environments():
        raise ValueError("Invalid or existing environment")
    ipaddress.ip_address(payload["address"])
    if not re.fullmatch(r"[a-z_][a-z0-9_-]*",payload["user"]):
        raise ValueError("Invalid SSH user")
    if not payload["known_hosts"]:
        raise ValueError("Verified host key required")
    with tempfile.TemporaryDirectory() as tmp:
        key=Path(tmp)/"key"
        subprocess.run(["ssh-keygen","-q","-t","ed25519","-N","","-f",str(key)],check=True,timeout=10)
        private=key.read_text()
        public=key.with_suffix(".pub").read_text().strip()
    ref="credential:deployer-pending/"+name
    set_credential(ref,{**payload,"private_key":private},kind="ssh-private-key",label=name)
    user=shlex.quote(payload["user"])
    command="install -d -m 700 -o "+user+" -g "+user+" /home/"+user+"/.ssh && printf '%s\\n' "+shlex.quote(public)+" >> /home/"+user+"/.ssh/authorized_keys && chown "+user+":"+user+" /home/"+user+"/.ssh/authorized_keys && chmod 600 /home/"+user+"/.ssh/authorized_keys"
    return {"ok":True,"command":command}

def confirm_environment(name):
    from app.credential_store import load_credential_secret
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,24}",name):
        raise ValueError("Invalid ID")
    payload=load_credential_secret("credential:deployer-pending/"+name)
    return save_environment(payload)
