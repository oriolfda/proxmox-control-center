"""First production installation of a validated adopted project."""
import base64
import fcntl
import json
import os
import re
import shlex
import subprocess
import tempfile
from pathlib import Path
from app.remote import run
from app.adopted_deploy import launch_remote_transaction
from app.deployer_environments import host_for
from app.credential_store import _atomic_json
from app.deployer_git_services import promotion_credentials
from default_deployer.core import identifier, load_config, parse_config, SHA
from default_deployer.git_credentials import git_session
from default_deployer.safety import binding_lock, safe_state_root

INSTALL = r'''
set -eu
path=$1
name=$2
compose=$3
branch=$4
commit=$5
repo=$6
shift 6
test ! -e "$path" && test ! -L "$path"
test -z "$(docker ps -aq --filter "label=com.docker.compose.project=$name")"
umask 077
mkdir "$path"
cd "$path"
git init -q
git remote add origin "$repo"
base64 -d > .pcc-source.bundle
git fetch .pcc-source.bundle refs/heads/pcc-install
rm .pcc-source.bundle
test "$(git rev-parse FETCH_HEAD)" = "$commit"
umask 022
git checkout -q -b "$branch" "$commit"
umask 077
test -z "$(git ls-files -- .env "$@")"
printf '%s' "$PCC_ENV_B64" | base64 -d > .env
unset PCC_ENV_B64
for item in "$@"; do mkdir -p "$item"; done
test -z "$(git status --porcelain)"
export PCC_SOURCE_COMMIT="$commit"
docker compose -p "$name" -f "$compose" config --quiet
if test "${PCC_PREFLIGHT:-0}" = 1; then exit 0; fi
if test "${PCC_PREPARE_RENDERER:-0}" = 1; then
    # The host deployer is unprivileged. Use the existing PCC image to set
    # ownership inside the Docker namespace before either service starts.
    test ! -L data && test ! -L data/renderer-run || exit 1
    mkdir -p data/renderer-run
    docker compose -p "$name" -f "$compose" build
    docker compose -p "$name" -f "$compose" run --rm --no-deps -T --entrypoint python control-center -c '
import os
fd = os.open("/run/renderer", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
try:
    if os.listdir(fd):
        raise SystemExit("Expected an empty renderer directory")
    os.fchown(fd, 65534, 65534)
    os.fchmod(fd, 0o700)
finally:
    os.close(fd)
' </dev/null
    docker compose -p "$name" -f "$compose" up -d --no-build --wait --wait-timeout 90
else
    docker compose -p "$name" -f "$compose" up -d --build --wait --wait-timeout 90
fi
printf '\nPCC_INSTALLED=%s\nPCC_DEPLOYED=%s\n' "$commit" "$commit"
'''

def installation_script(pid):
    prepare = "1" if pid == "proxmox-control-center" else "0"
    return "IFS= read -r PCC_ENV_B64; export PCC_ENV_B64; PCC_PREPARE_RENDERER=" + prepare + "; " + INSTALL


def environment_keys(text):
    return sorted(set(re.findall(r"(?m)^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=",text)))


def public_environment(text):
    # Explicit allowlist, not a heuristic based on variable names.
    return all(re.fullmatch(r"PCC_PORT=[0-9]{1,5}", line) and
               1 <= int(line.split("=")[1]) <= 65535
               for line in text.splitlines() if line.strip())

def port_available(host, port):
    if not isinstance(port,int) or not 1 <= port <= 65535:
        return False
    command=r"""set -eu
listeners=$(ss -H -ltn "sport = :$1")
published=$(docker ps --format '{{.Ports}}')
if test -n "$listeners" || printf '%s\n' "$published" | grep -Eq ":$1->"; then echo busy; else echo free; fi
"""
    return run(host,shlex.join(["bash","-c",command,"pcc-port",str(port)]),timeout=15)=="free"

def destination_available(host,path,name):
    command=r"""set -eu
ids=$(docker ps -aq --filter "label=com.docker.compose.project=$2")
if test ! -e "$1" && test ! -L "$1" && test -d "$(dirname "$1")"; then echo path; fi
if test -z "$ids"; then echo name; fi
"""
    result=run(host,shlex.join(["bash","-c",command,"pcc-destination",path,name]),timeout=15).splitlines()
    return {"path":"path" in result,"name":"name" in result}

def production_requirements(pid):
    identifier(pid,"project id")
    config=Path(os.environ["PCC_DEPLOYER_CONFIG_FILE"])
    _,projects=load_config(config)
    qa=[p for p in projects.values() if p.id==pid and p.target_id.startswith("test-")]
    if len(qa)!=1:
        raise ValueError("QA binding unavailable")
    qa=qa[0]
    q=json.loads((config.parent/"adoptions"/(pid+"--"+qa.target_id+".json")).read_text())
    # Only names cross the SSH boundary, never values.
    command=r"""sed -nE 's/^[[:space:]]*(export[[:space:]]+)?([A-Za-z_][A-Za-z0-9_]*)[[:space:]]*=.*/\2/p' "$1/.env" """
    keys=run(host_for(qa.target_id),shlex.join(["bash","-c",command,"pcc-env",q["path"]]),timeout=15).splitlines()
    if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",k) for k in keys):
        raise ValueError("Invalid environment keys")
    plan=json.loads((config.parent/"production-plans.json").read_text())[pid]
    host=host_for("prod-"+identifier(plan["host"],"production host"))
    source_host=host_for(qa.target_id)
    if host["ip"]==source_host["ip"]:
        raise ValueError("Distinct hosts required")
    fields=[]
    for key in sorted(set(keys)):
        field={"key":key,"secret":True,"value":"","hint":"Valor específic de PROD"}
        if key=="PCC_PORT" and pid=="proxmox-control-center":
            cmd=r"""sed -nE 's/^PCC_PORT=([0-9]{1,5})$/\1/p' "$1/.env" """
            value=run(source_host,shlex.join(["bash","-c",cmd,"pcc-port",q["path"]]),timeout=15)
            field.update(secret=False,hint="Indica un port lliure a PROD")
            if value.isdigit() and 1 <= int(value) <= 65535:
                for port in range(int(value),min(int(value)+10,65536)):
                    if port_available(host,port):
                        field.update(value=str(port),hint=("Mateix port que QA" if port==int(value) else "Port QA ocupat; alternativa")+" · Disponible a PROD")
                        break
        fields.append(field)
    return {"keys":sorted(set(keys)),"fields":fields,"source_ip":source_host["ip"],"target_ip":host["ip"],"destination":destination_available(host,q["path"],q["name"])}

def install(payload, secure_transport):
    pid=identifier(payload["id"],"project id")
    commit=payload["commit"]
    if payload.get("confirmed") is not True or not SHA.fullmatch(commit):
        raise ValueError("Explicit confirmation and exact QA commit required")
    env_text=payload["env"]
    if not isinstance(env_text,str) or len(env_text)>65536 or "\x00" in env_text:
        raise ValueError("Invalid production environment")
    if env_text and not secure_transport and not (pid=="proxmox-control-center" and public_environment(env_text)):
        raise ValueError("HTTPS required for production secrets")
    required=production_requirements(pid)["keys"]
    if set(required)-set(environment_keys(env_text)):
        raise ValueError("Production environment keys missing")
    config=Path(os.environ["PCC_DEPLOYER_CONFIG_FILE"])
    root=safe_state_root(os.environ["PCC_DEPLOYER_STATE_ROOT"])
    with (config.parent/"registration.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        targets,projects=load_config(config)
        plan=json.loads((config.parent/"production-plans.json").read_text())[pid]
        target="prod-"+identifier(plan["host"],"production host")
        branch=plan["branch"]
        from app.orchestration.lifecycle import require_coordination
        require_coordination(pid, target, "install", commit)
        qa=[p for p in projects.values() if p.id==pid and p.target_id.startswith("test-")]
        if len(qa)!=1 or any(p.id==pid and p.target_id.startswith("prod-") for p in projects.values()):
            raise ValueError("Exactly one QA and no existing production binding required")
        qa=qa[0]
        if host_for(qa.target_id)["ip"]==host_for(target)["ip"]:
            raise ValueError("Distinct hosts required")
        with binding_lock(root,pid,qa.target_id), binding_lock(root,pid,target):
            q=json.loads((config.parent/"adoptions"/(pid+"--"+qa.target_id+".json")).read_text())
            if q.get("pending_operation") or q.get("last_operation",{}).get("state")=="manual_recovery" or q.get("validated_commit")!=commit or q.get("last_successful_deployment")!=commit:
                raise ValueError("Matching QA approval required")
            if run(host_for(qa.target_id),shlex.join(["flock","-n",q["lock"],"git","-C",q["path"],"rev-parse","HEAD"]),timeout=15)!=commit:
                raise ValueError("QA checkout changed")
            path=payload["path"]
            name=payload["name"]
            if not re.fullmatch(r"/[a-zA-Z0-9_./-]+",path) or ".." in Path(path).parts or len(Path(path).parts)<3 or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*",name):
                raise ValueError("Invalid production destination")
            compose=q["compose"]
            persistence=q["persistence"]
            if not re.fullmatch(r"[a-zA-Z0-9_-]+\.ya?ml",compose) or any(not re.fullmatch(r"[a-zA-Z0-9_-]+",x) for x in persistence):
                raise ValueError("Unsupported installation configuration")
            host=host_for(target)
            if pid=="proxmox-control-center":
                for line in env_text.splitlines():
                    if line.startswith("PCC_PORT="):
                        value=line.split("=",1)[1]
                        if not value.isdigit() or not port_available(host,int(value)):
                            raise ValueError("Production port unavailable")
            remote_lock="/run/lock/pcc-deploy-"+name+".lock"
            check='test ! -e "$1" && test ! -L "$1" && test -d "$(dirname "$1")" && test -z "$(docker ps -aq --filter "label=com.docker.compose.project=$2")"'
            run(host,shlex.join(["bash","-c",check,"pcc-check",path,name]),timeout=15)
            raw=json.loads(config.read_text())
            source=next(p for p in raw["projects"] if p["id"]==pid and p["target_id"]==qa.target_id)
            source_target=next(t for t in raw["targets"] if t["id"]==qa.target_id)
            if target not in targets:
                raw["targets"].append({**source_target,"id":target,"environment":"production"})
            raw["projects"].append({**source,"target_id":target,"branch":branch,"deployment_path":str(Path(source_target["deployment_root"])/(pid+"--"+target)),"runtime_path":str(Path(source_target["runtime_root"])/(pid+"--"+target))})
            parse_config(raw)
            with tempfile.TemporaryDirectory() as tmp, git_session(qa.repository,promotion_credentials(qa.repository)) as env:
                def git(*args):
                    return subprocess.run(["git",*args],cwd=tmp,env=env,check=True,capture_output=True,text=True,timeout=120).stdout.strip()
                git("init","-q")
                git("fetch","--no-tags",qa.repository,"refs/heads/"+qa.branch+":refs/heads/pcc-qa","refs/heads/"+branch+":refs/heads/pcc-prod")
                if git("rev-parse","pcc-qa")!=commit:
                    raise ValueError("QA branch changed")
                git("merge-base","--is-ancestor","pcc-prod",commit)
                git("branch","pcc-install",commit)
                git("bundle","create","source.bundle","refs/heads/pcc-install")
                bundle=base64.b64encode((Path(tmp)/"source.bundle").read_bytes()).decode()
                encoded=base64.b64encode(env_text.encode()).decode()
                data=encoded+"\n"+bundle
                script=installation_script(pid)
                preflight="""set -eu; tmp=$(mktemp -d); trap 'rm -rf -- "$tmp"' EXIT; export PCC_PREFLIGHT=1; bash -c "$1" pcc-preflight "$tmp/source" "${@:2}" """
                run(host,shlex.join(["bash","-c",preflight,"pcc-check",script,name,compose,branch,commit,qa.repository,*persistence]),input_text=data,timeout=120)
                git("push",qa.repository,commit+":refs/heads/"+branch)
            directory=config.parent/"adoptions"
            directory.mkdir(mode=0o700,exist_ok=True)
            record_path=directory/(pid+"--"+target+".json")
            record={"path":path,"compose":compose,"name":name,"lock":remote_lock,"persistence":persistence,"branch":branch,"commit":None}
            def remember(operation):
                record["pending_operation"]={"directory":operation,"commit":commit}
                _atomic_json(record_path,record)
                _atomic_json(config,raw)
            operation=launch_remote_transaction(host,remote_lock,["pcc-install",path,name,compose,branch,commit,qa.repository,*persistence],data.encode(),before_launch=remember,script=script)
            return {"ok":True,"commit":commit,"state":"accepted","operation":operation,"target":target}
