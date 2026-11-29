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
    if not target_id.startswith(("test-", "prod-")):
        raise ValueError("Unknown target type")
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
    command=("set -eu; u="+user+"; h=$(getent passwd \"$u\" | cut -d: -f6); "
             "test -n \"$h\"; test -d \"$h\"; g=$(id -gn \"$u\"); "
             "install -d -m 700 -o \"$u\" -g \"$g\" \"$h/.ssh\"; "
             "touch \"$h/.ssh/authorized_keys\"; "
             "key="+shlex.quote(public)+"; "
             "grep -Fxq -- \"$key\" \"$h/.ssh/authorized_keys\" || printf '%s\\n' \"$key\" >> \"$h/.ssh/authorized_keys\"; "
             "chown \"$u:$g\" \"$h/.ssh/authorized_keys\"; chmod 600 \"$h/.ssh/authorized_keys\"")

    return {"ok":True,"command":command}

def confirm_environment(name):
    from app.credential_store import load_credential_secret
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,24}",name):
        raise ValueError("Invalid ID")
    payload=load_credential_secret("credential:deployer-pending/"+name)
    return save_environment(payload)

def existing_ssh_credentials():
    from app.credential_store import credential_root, load_credential_metadata
    rows=[]
    for item in Path(credential_root()).glob("*/*/metadata.json"):
        ref="credential:"+item.parent.parent.name+"/"+item.parent.name
        try:
            meta=load_credential_metadata(ref)
            if meta.get("kind")=="ssh-private-key" and not ref.startswith("credential:deployer-pending/"):
                rows.append({"id":ref,"name":meta.get("label") or ref})
        except (ValueError,RuntimeError,OSError):
            continue
    return sorted(rows,key=lambda row:row["id"])

def reuse_environment(payload, *, save=False):
    from app.remote import run
    if set(payload)!={"id","address","user","known_hosts","credential_ref"}:
        raise ValueError("Invalid fields")
    name=payload["id"]
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,24}",name) or name in environments():
        raise ValueError("Invalid or existing environment")
    ipaddress.ip_address(payload["address"])
    if not re.fullmatch(r"[a-z_][a-z0-9_-]*",payload["user"]) or not payload["known_hosts"].strip():
        raise ValueError("SSH user and verified host key required")
    if payload["credential_ref"] not in {x["id"] for x in existing_ssh_credentials()}:
        raise ValueError("Select an existing SSH credential")
    host={"id":name,"name":name,"ip":payload["address"],"credential_refs":{"ssh":payload["credential_ref"]},"endpoints":{"ssh":{"user":payload["user"],"port":22,"host_key_records":payload["known_hosts"]}}}
    checks={}
    for key,command in (("ssh","printf PCC_SSH_OK"),("docker","docker info --format '{{.ServerVersion}}'"),("compose","docker compose version")):
        try:
            output=run(host,command,timeout=15)
            checks[key]=bool(output) if key!="ssh" else output=="PCC_SSH_OK"
        except (RuntimeError,OSError,__import__("subprocess").SubprocessError):
            checks[key]=False
        if not checks[key]:
            break
    ready=all(checks.get(k,False) for k in ("ssh","docker","compose"))
    if save and ready:
        rows=environments()
        if name in rows:
            raise ValueError("Environment already exists")
        rows[name]=host
        _atomic_json(str(path()),rows)
    return {"ok":ready,"checks":checks,"saved":save and ready}

def discover_host_key(address):
    import subprocess
    address=str(ipaddress.ip_address(address))
    result=subprocess.run(["ssh-keyscan","-T","4","-t","ed25519",address],capture_output=True,text=True,timeout=8)
    records=[line for line in result.stdout.splitlines() if line.startswith(address+" ssh-ed25519 ")]
    if not records:
        raise ValueError("No SSH host key found")
    record=records[0]
    fingerprint=subprocess.run(["ssh-keygen","-lf","-"],input=record+"\n",capture_output=True,text=True,check=True,timeout=5).stdout.strip()
    return {"known_hosts":record,"fingerprint":fingerprint}

def import_ssh_identity(name, private_key):
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,24}",name):
        raise ValueError("Invalid identity")
    from app.credential_store import credential_exists
    ref="credential:deployer-ssh/"+name
    if credential_exists(ref):
        raise ValueError("Identity already exists")
    if not private_key.startswith("-----BEGIN ") or "PRIVATE KEY-----" not in private_key:
        raise ValueError("Invalid private key")
    set_credential(ref,{"private_key":private_key},kind="ssh-private-key",label=name)
    return ref
