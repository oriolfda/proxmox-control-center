"""Shared Git services and environment-specific identities."""
import os,json,re,subprocess
from pathlib import Path
from urllib.parse import urlsplit
from app.credential_store import set_credential,load_credential_secret,_atomic_json

def path():
    return Path(os.environ["PCC_DEPLOYER_CONFIG_FILE"]).parent / "git-services.json"

def services():
    return json.loads(path().read_text()) if path().exists() else {}

def origin(url):
    p=urlsplit(url)
    if not p.hostname or p.password or p.query or p.fragment or any(c.isspace() for c in url):
        raise ValueError("Invalid Git URL")
    if p.scheme=="https" and not p.username:
        return "https://"+p.netloc.lower()
    if p.scheme=="ssh" and p.username=="git" and re.fullmatch(r"git@[a-zA-Z0-9.-]+(?::[0-9]+)?",p.netloc):
        return "ssh://"+p.netloc.lower()
    raise ValueError("Use HTTPS or ssh://git@host:port")

def save(payload):
    name=payload["id"]
    if name not in ("forgejo","github"):
        raise ValueError("Unknown Git service")
    url=origin(payload["url"])
    rows=services()
    old=rows.get(name,{})
    if old and old["url"]!=url:
        raise ValueError("Existing service origin cannot be changed")
    if any(k!=name and v["url"]==url for k,v in rows.items()):
        raise ValueError("Duplicate Git origin")
    if set(payload)=={"id","url"}:
        if not old:
            rows[name]={"id":name,"url":url,"identities":{},"bindings":{}}
            _atomic_json(str(path()),rows)
        return {"ok":True}
    identity=payload.get("identity") or name
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,62}",identity):
        raise ValueError("Invalid identity")
    ref="credential:git-service/"+name+"."+identity
    identities=dict(old.get("identities",{}))
    if old.get("credential_ref"):
        identities.setdefault(name,old["credential_ref"])
    if url.startswith("ssh:"):
        key=payload.get("private_key")
        known=payload.get("known_hosts")
        if key and known:
            set_credential(ref,{"private_key":key,"known_hosts":known},kind="git-ssh",label=identity)
        elif identity in identities:
            ref=identities[identity]
            load_credential_secret(ref)
        else:
            raise ValueError("SSH key and trusted host record required")
    elif payload.get("token"):
        if not payload.get("username"):
            raise ValueError("Git username required")
        set_credential(ref,{"username":payload["username"],"token":payload["token"]},kind="git-https",label=identity)
    elif identity in identities:
        ref=identities[identity]
        load_credential_secret(ref)
    else:
        raise ValueError("Token required")
    identities[identity]=ref
    bindings=dict(old.get("bindings",{}))
    if payload.get("environment"):
        from app.deployer_environments import environments
        env=payload["environment"]
        if env not in environments():
            raise ValueError("Unknown environment")
        bindings[env]=identity
    rows[name]={**old,"id":name,"url":url,"identities":identities,"bindings":bindings}
    _atomic_json(str(path()),rows)
    return {"ok":True}

def credentials_for(url,target_id=None):
    for service in services().values():
        if service["url"]==origin(url):
            identities=service.get("identities",{})
            env=(target_id or "").removeprefix("test-").removeprefix("prod-")
            identity=service.get("bindings",{}).get(env)
            if identity:
                return load_credential_secret(identities[identity])
            if service.get("credential_ref"):
                return load_credential_secret(service["credential_ref"])
            if url.startswith("https:") and len(identities)==1:
                return load_credential_secret(next(iter(identities.values())))
            raise ValueError("No Git identity assigned to environment")
    return None

def save_identity(payload):
    service=services()[payload["id"]]
    if not payload.get("identity") or payload.get("environment"):
        raise ValueError("Identity must be configured independently")
    return save({**payload,"url":service["url"]})

def bind_identity(payload):
    if set(payload)!={"id","identity","environment"}:
        raise ValueError("Invalid binding")
    rows=services()
    service=rows[payload["id"]]
    identities=dict(service.get("identities",{}))
    if service.get("credential_ref"):
        identities.setdefault(service["id"],service["credential_ref"])
    load_credential_secret(identities[payload["identity"]])
    from app.deployer_environments import environments
    if payload["environment"] not in environments():
        raise ValueError("Unknown environment")
    service.setdefault("bindings",{})[payload["environment"]]=payload["identity"]
    service["identities"]=identities
    _atomic_json(str(path()),rows)
    return {"ok":True}

def bind_promoter(payload):
    if set(payload)!={"id","identity"}:
        raise ValueError("Invalid promotion binding")
    rows=services()
    service=rows[payload["id"]]
    load_credential_secret(service["identities"][payload["identity"]])
    service["promoter"]=payload["identity"]
    _atomic_json(str(path()),rows)
    return {"ok":True}

def promotion_credentials(url):
    for service in services().values():
        if service["url"]==origin(url):
            identity=service.get("promoter")
            if identity not in service.get("identities",{}):
                raise ValueError("Configure Git promotion identity in Settings")
            return load_credential_secret(service["identities"][identity])
    raise ValueError("Git service not configured")

def prepare_git_identity(payload):
    import tempfile
    service=services()[payload["id"]]
    name=payload["identity"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,62}",name) or name in service.get("identities",{}):
        raise ValueError("Invalid or existing identity")
    if not service["url"].startswith("ssh:"):
        raise ValueError("SSH service required")
    known=load_credential_secret(service["identities"][payload["trust_identity"]])["known_hosts"]
    ref="credential:git-pending/"+service["id"]+"."+name
    from app.credential_store import credential_exists
    if credential_exists(ref):
        pending=load_credential_secret(ref)
        return {"public_key":pending["public_key"]}
    with tempfile.TemporaryDirectory() as tmp:
        key=Path(tmp)/"key"
        subprocess.run(["ssh-keygen","-q","-t","ed25519","-N","","-C",name,"-f",str(key)],check=True,timeout=10)
        pending={"private_key":key.read_text(),"public_key":key.with_suffix(".pub").read_text().strip(),"known_hosts":known}
    set_credential(ref,pending,kind="git-ssh",label=name)
    return {"public_key":pending["public_key"]}

def confirm_git_identity(payload):
    from default_deployer.git_credentials import git_session
    from app.credential_store import delete_credential
    service=services()[payload["id"]]
    name=payload["identity"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,62}",name) or name in service.get("identities",{}):
        raise ValueError("Invalid or existing identity")
    repo=payload["repository"]
    if origin(repo)!=service["url"]:
        raise ValueError("Repository must belong to selected Git service")
    ref="credential:git-pending/"+service["id"]+"."+name
    pending=load_credential_secret(ref)
    with git_session(repo,pending) as env:
        result=subprocess.run(["git","ls-remote",repo,"refs/heads/qa"],env=env,capture_output=True,text=True,timeout=30)
        if result.returncode or not result.stdout.strip():
            raise ValueError("Cannot read QA branch; check public key and repository access")
    save_identity({"id":service["id"],"identity":name,"private_key":pending["private_key"],"known_hosts":pending["known_hosts"]})
    if payload.get("promoter") is True:
        bind_promoter({"id":service["id"],"identity":name})
    delete_credential(ref)
    return {"ok":True}
