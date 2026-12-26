"""Stage the current main checkout separately. Switch only the active binding."""
import base64
import fcntl
import json
import os
import re
import shlex
import subprocess
import tempfile
from pathlib import Path

from app.adopted_deploy import launch_remote_transaction, reconcile_adopted_operation
from app.credential_store import _atomic_json
from app.deployer_environments import host_for
from app.deployer_git_services import services, origin
from app.first_production import INSTALL, environment_keys, port_available, public_environment
from app.remote import run
from default_deployer.core import identifier, parse_config, SHA
from default_deployer.git_credentials import git_session
from default_deployer.safety import binding_lock, safe_state_root


class Blocked(ValueError):
    pass


def check(ok, code):
    if not ok:
        raise Blocked(code)


def replacement(raw, pid, current, target):
    """Preserve unrelated projects, including other users of the old target."""
    targets = {t["id"]: t for t in raw["targets"]}
    if target not in targets:
        targets[target] = dict(targets[current], id=target, environment="production")
        raw["targets"].append(targets[target])
    dest = targets[target]
    check(dest["environment"] == "production", "target")
    row = next(p for p in raw["projects"] if (p["id"], p["target_id"]) == (pid, current))
    key = pid + "--" + target
    row.update(target_id=target, deployment_path=str(Path(dest["deployment_root"])/key),
               runtime_path=str(Path(dest["runtime_root"])/key))
    return parse_config(raw)[1][pid, target]


def stable_bundle(project, commit, create):
    url = project.repository
    check(any(s["url"] == origin(url) and s.get("bindings", {}).get(project.target_id[5:])
              for s in services().values()), "git")
    with tempfile.TemporaryDirectory() as tmp, git_session(url, target_id=project.target_id) as env:
        def git(*args):
            return subprocess.run(["git", *args], cwd=tmp, env=env, check=True,
                                  capture_output=True, timeout=120, text=True).stdout.strip()
        tip = git("ls-remote", "--exit-code", url, "refs/heads/main")
        check(tip.split() == [commit, "refs/heads/main"], "drift")
        if create:
            git("init", "-q")
            git("fetch", "--no-tags", url, "refs/heads/main:refs/heads/pcc-install")
            check(git("rev-parse", "pcc-install") == commit, "drift")
            git("bundle", "create", "source.bundle", "refs/heads/pcc-install")
            return base64.b64encode((Path(tmp)/"source.bundle").read_bytes()).decode()


def validate_checkout(host, record, commit, url):
    check(record.get("branch")=="main", "target")
    check(not record.get("pending_operation") and
          (record.get("last_operation") or {}).get("state") != "manual_recovery", "busy")
    script = r"""set -eu
cd "$1"
test "$(git rev-parse HEAD)" = "$2"
test "$(git branch --show-current)" = main
test "$(git remote get-url origin)" = "$3"
changes=$(git status --porcelain)
test -z "$changes"
"""
    run(host, shlex.join(["flock", "-n", record["lock"], "bash", "-c", script,
                          "check", record["path"], commit, url]), timeout=20)


def verify_services(host, record):
    base = ["docker", "compose", "--project-directory", record["path"], "-p",
            record["name"], "-f", str(Path(record["path"])/record["compose"])]
    expected = set(run(host, shlex.join(base+["config", "--services"])).splitlines())
    output = run(host, shlex.join(base+["ps", "--all", "--format", "json"])).strip()
    rows = json.loads(output) if output.startswith("[") else [json.loads(x) for x in output.splitlines()]
    check(expected and {r["Service"] for r in rows} == expected and
          all(r["State"] == "running" and r.get("Health","") in ("","healthy") for r in rows), "health")
    if {"renderer","control-center"} <= expected:
        run(host, shlex.join(base+["exec","-T","control-center","python","-c",
            "import socket; s=socket.socket(socket.AF_UNIX); s.settimeout(3); "
            "s.connect('/run/renderer/renderer.sock'); s.close()"]))


def stage(payload, secure, project, host, source, keys, commit, record_file, bundle):
    path = payload["path"]
    check(isinstance(path,str) and re.fullmatch(r"/[a-zA-Z0-9_./-]+",path)
          and str(Path(path)) == path and ".." not in Path(path).parts
          and len(Path(path).parts) >= 3, "path")
    name, compose, folders = source["name"], source["compose"], source["persistence"]
    check(re.fullmatch(r"[a-z0-9][a-z0-9_-]*",name) and
          re.fullmatch(r"[a-zA-Z0-9_-]+\.ya?ml",compose) and
          all(re.fullmatch(r"[a-zA-Z0-9_-]+",f) for f in folders), "path")
    env = payload["env"]
    check(isinstance(env,str) and len(env)<=65536 and "\0" not in env
          and set(environment_keys(env)) == set(keys), "env")
    check(secure or not env or (project.id=="proxmox-control-center" and public_environment(env)), "https")
    if project.id=="proxmox-control-center":
        ports = re.findall(r"(?m)^PCC_PORT=([0-9]{1,5})$",env)
        check(len(ports)==1 and len(re.findall(r"(?m)^[ \t]*(?:export[ \t]+)?PCC_PORT[ \t]*=",env))==1 and port_available(host,int(ports[0])), "port")
    lock = "/run/lock/pcc-deploy-"+name+".lock"
    script = "IFS= read -r PCC_ENV_B64; export PCC_ENV_B64; "+INSTALL
    data = base64.b64encode(env.encode()).decode()+"\n"+bundle
    args = [name,compose,"main",commit,project.repository,*folders]
    preflight = r"""set -eu
test ! -e "$1" && test ! -L "$1" || exit 1
test -w "$(dirname "$1")"
flock -n "$2" true
shift 2
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export PCC_PREFLIGHT=1
bash -c "$1" check "$tmp/source" "${@:2}"
"""
    run(host, shlex.join(["bash","-c",preflight,"check",path,lock,script,*args]),
        input_text=data, timeout=120)
    def remember(directory):
        _atomic_json(record_file,dict(path=path,name=name,compose=compose,persistence=folders,
            lock=lock,branch="main",commit=None,pending_operation=dict(directory=directory,commit=commit)))
    launch_remote_transaction(host,lock,["pcc-install",path,*args],data.encode(),
                              before_launch=remember,script=script)
    return {"state":"running"}


def move(payload, secure):
    pid = identifier(payload["id"],"project")
    target = "prod-"+identifier(payload["host"],"host")
    current = identifier(payload["current"],"source")
    commit, action = payload["commit"], payload["action"]
    check(SHA.fullmatch(commit) and action in ("inspect","stage","switch"), "target")
    check(action=="inspect" or payload.get("confirmed") is True,"target")
    config = Path(os.environ["PCC_DEPLOYER_CONFIG_FILE"])
    root = safe_state_root(os.environ["PCC_DEPLOYER_STATE_ROOT"])
    with (config.parent/"registration.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        raw = json.loads(config.read_text())
        rows = [p for p in parse_config(raw)[1].values() if p.id==pid]
        prod = [p for p in rows if p.target_id.startswith("prod-")]
        qa = [p for p in rows if p.target_id.startswith("test-")]
        check(len(prod)==len(qa)==1 and prod[0].target_id==current and current!=target and qa[0].target_id[5:]!=target[5:]
              and prod[0].branch=="main" and qa[0].branch=="qa"
              and prod[0].repository==qa[0].repository,"target")
        # Authorize against the active binding, never a browser-supplied repository.
        from app.orchestration.lifecycle import require_coordination
        require_coordination(pid, target, "move", commit)
        old, host = host_for(current), host_for(target)
        check(len({old["ip"],host["ip"],host_for(qa[0].target_id)["ip"]})==3,"target")
        with binding_lock(root,pid,current), binding_lock(root,pid,target), binding_lock(root,pid,qa[0].target_id):
            directory = config.parent/"adoptions"
            source = json.loads((directory/(pid+"--"+current+".json")).read_text())
            validate_checkout(old,source,commit,prod[0].repository)
            project = replacement(raw,pid,current,target)
            dest = directory/(pid+"--"+target+".json")
            check(not dest.is_symlink(),"target")
            if dest.exists():
                check(action!="stage","busy")
                record = reconcile_adopted_operation(project,json.loads(dest.read_text()),dest)
                if record.get("pending_operation"):
                    return {"state":"running"}
                validate_checkout(host,record,commit,project.repository)
                verify_services(host,record)
                stable_bundle(project,commit,False)
                if action=="switch":
                    check(payload.get("path")==record["path"],"drift")
                    _atomic_json(config,raw)
                    return {"state":"active"}
                return {"state":"ready","path":record["path"],"ip":host["ip"]}
            check(action!="switch","target")
            try:
                run(host,"set -e; git --version; docker info >/dev/null; docker compose version; command -v flock")
            except RuntimeError as exc:
                raise Blocked("tools") from exc
            bundle = stable_bundle(project,commit,action=="stage")
            cmd = r"""set -eu; cd "$1"; if test -f .env; then sed -nE 's/^[[:space:]]*(export[[:space:]]+)?([A-Za-z_][A-Za-z0-9_]*)[[:space:]]*=.*/\2/p' .env; fi"""
            keys = set(run(old,shlex.join(["bash","-c",cmd,"keys",source["path"]])).splitlines())
            if pid=="proxmox-control-center":
                keys.add("PCC_PORT")
            check(all(re.fullmatch("[A-Za-z_][A-Za-z0-9_]*",k) for k in keys),"env")
            if action=="inspect":
                home = run(host,'printf "%s" "$HOME"').strip()
                return {"state":"new","keys":sorted(keys),"path":home+"/"+pid,"ip":host["ip"]}
            return stage(payload,secure,project,host,source,keys,commit,dest,bundle)
