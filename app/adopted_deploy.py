"""In-place deployment of an explicitly adopted Git/Compose installation."""
import base64
import socket
import time
import uuid
import re
import shlex
import subprocess
import tempfile
from pathlib import Path
from app.remote import run
from app.deployer_environments import host_for
from default_deployer.git_credentials import git_session

SCRIPT = r'''
set -eu
cd "$1"
compose=$2
name=$3
commit=$4
branch=$5
shift 5
old=$(git rev-parse HEAD)
test "$(git branch --show-current)" = "$branch"
test -z "$(git status --porcelain)"
test -f .env
for item in .env "$@"; do
    test -z "$(git ls-files -- "$item")"
done
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
base64 -d > "$tmp"
git fetch --no-tags "$tmp" refs/heads/pcc-deploy
test "$(git rev-parse FETCH_HEAD)" = "$commit"
git merge-base --is-ancestor "$old" "$commit"
for item in .env "$@"; do
    test -z "$(git ls-tree -r --name-only "$commit" -- "$item")"
done
export PCC_SOURCE_COMMIT="$commit"
dc() { docker compose -p "$name" -f "$compose" "$@"; }
git checkout --no-overwrite-ignore "$commit"
prepare_runtime() {
    # Only the PCC renderer's explicitly declared bind mount.
    config=$(dc config --format json) || return 1
    runtime=$(printf '%s' "$config" | python3 -c 'import json,sys; s=json.load(sys.stdin).get("services",{}); r=s.get("renderer",{}); print(next((v.get("source","") for v in r.get("volumes",[]) if isinstance(v,dict) and v.get("type")=="bind" and v.get("target")=="/run/renderer"),"") if "control-center" in s else "")') || return 1
    test -n "$runtime" || return 0
    test "$runtime" = "$PWD/data/renderer-run" || return 1
    test ! -L data && test ! -L "$runtime" || return 1
    # Existing private mounts belong to the renderer, not the SSH deployer.
    # Both deployment and rollback can reuse them without privileged writes.
    if test -d "$runtime"; then
        case "$(stat -c '%u:%g:%a' -- "$runtime")" in
            65534:65534:700|65534:65534:750) return 0 ;;
        esac
    fi
    mkdir -p "$runtime" && chown 65534:65534 "$runtime" && chmod 750 "$runtime"
}
verify_runtime() {
    if dc config --services | grep -Fxq renderer && dc config --services | grep -Fxq control-center; then
        for attempt in $(seq 1 15); do
            if dc exec -T renderer test -S /run/renderer/renderer.sock; then return 0; fi
            sleep 2
        done
        return 1
    fi
}
rollback() {
    git checkout --no-overwrite-ignore "$branch" && prepare_runtime && PCC_SOURCE_COMMIT="$old" dc up -d --build --wait --wait-timeout 90 && verify_runtime
}
if dc config --quiet && prepare_runtime && dc build && dc up -d --wait --wait-timeout 90 && verify_runtime; then
    git branch -f "$branch" "$commit"
    git checkout "$branch"
    # Retire only the former PCC sidecar, never arbitrary Compose orphans.
    if dc config --services | grep -Fxq control-center &&
       dc config --services | grep -Fxq renderer &&
       test -f app/orchestration/lifecycle.py &&
       grep -Fq 'coordinate(os.environ["PCC_DEPLOYER_CONFIG_FILE"], intent)' app/orchestration/lifecycle.py &&
       ! dc config --services | grep -Fxq default-orchestrator; then
        retired=$(docker ps -aq --filter "label=com.docker.compose.project=$name" --filter "label=com.docker.compose.service=default-orchestrator")
        for id in $retired; do
            docker rm -f "$id" >/dev/null || echo "Warning: retired PCC sidecar cleanup failed" >&2
        done
    fi
    printf '\nPCC_DEPLOYED=%s\n' "$commit"
else
    rollback || { echo "Rollback failed; manual recovery required" >&2; exit 74; }
    echo "Deployment failed; previous checkout restored" >&2
    exit 73
fi
'''

def assert_independent_executor(project, adoption):
    """Fail closed for the Compose project containing the current API container."""
    hostname = socket.gethostname()
    if not re.fullmatch(r"[a-f0-9]{12,64}", hostname):
        raise ValueError("Executor identity unavailable; use independent deployment")
    host = host_for(project.target_id)
    command = shlex.join(["docker","ps","-aq","--filter","label=com.docker.compose.project="+adoption["name"]])
    ids = run(host, command, timeout=15).splitlines()
    if any(not re.fullmatch(r"[a-f0-9]{12,64}", item) for item in ids):
        raise ValueError("Cannot verify executor isolation")
    if any(item.startswith(hostname) or hostname.startswith(item) for item in ids):
        raise ValueError("Self deployment requires independent executor")

# The remote worker owns the transaction and its result, not the SSH session.
REMOTE_WORKER = r'''
set -u
cd "$1" || exit 75
lock=$2
shift 2
printf '%s %s\n' "$(cat /proc/sys/kernel/random/boot_id)" "${BASHPID}" > started.tmp
mv started.tmp started
flock -n "$lock" bash ./transaction "${@:2}" < bundle > output 2>&1
rc=$?
printf '%s\n' "$rc" > result.tmp
mv result.tmp result
rm -f bundle transaction
exit "$rc"
'''

def launch_remote_transaction(host, lock, args, bundle, before_launch=None, script=None):
    # A private directory on the destination survives API/container restarts.
    operation = uuid.uuid4().hex
    directory = "/var/tmp/pcc-deploy-" + operation
    setup = "umask 077; command -v setsid >/dev/null && command -v nohup >/dev/null && mkdir " + shlex.quote(directory) + " && date +%s > " + shlex.quote(directory+"/created")
    run(host, setup, timeout=15)
    for name, content in (("transaction", (SCRIPT if script is None else script).encode()), ("worker", REMOTE_WORKER.encode()), ("bundle", bundle)):
        command = "umask 077; base64 -d > " + shlex.quote(directory+"/"+name)
        run(host, command, input_text=base64.b64encode(content).decode(), timeout=120)
    worker = shlex.join(["bash",directory+"/worker",directory,lock,*args])
    command = "nohup setsid " + worker + " </dev/null >"+shlex.quote(directory+"/launcher.log")+" 2>&1 &"
    if before_launch:
        before_launch(directory)
    run(host, command, timeout=15)
    return directory

def remote_transaction_result(host, directory):
    if not re.fullmatch(r"/(?:var/)?tmp/pcc-deploy-[a-f0-9]{32}",directory):
        raise ValueError("Invalid operation directory")
    command = r"""cd "$1" || { echo interrupted; exit 0; }
if test -f result; then cat result
elif test -f started; then
    read -r boot pid < started
    if test "$boot" = "$(cat /proc/sys/kernel/random/boot_id)" && kill -0 "$pid" 2>/dev/null; then echo running; else echo interrupted; fi
elif test -f created && test "$(($(date +%s)-$(cat created)))" -lt 60; then echo running
else echo interrupted
fi"""
    return run(host, shlex.join(["bash","-c",command,"pcc-status",directory]),timeout=15)

def deploy_adopted(project, adoption, commit, before_launch=None):
    if before_launch is None:
        assert_independent_executor(project, adoption)
    with tempfile.TemporaryDirectory() as tmp, git_session(project.repository,target_id=project.target_id) as env:
        repo=Path(tmp)/"repo"
        def git(*args):
            return subprocess.run(["git",*args],env=env,check=True,capture_output=True,text=True,timeout=120).stdout.strip()
        git("clone","--single-branch","--branch",project.branch,project.repository,str(repo))
        if git("-C",str(repo),"rev-parse","HEAD") != commit:
            raise ValueError("Branch changed; refresh the project")
        git("-C",str(repo),"branch","-f","pcc-deploy",commit)
        bundle=Path(tmp)/"source.bundle"
        git("-C",str(repo),"bundle","create",str(bundle),"refs/heads/pcc-deploy")
        args=[adoption["path"],adoption["compose"],adoption["name"],commit,project.branch,*adoption["persistence"]]
        # The existing transaction expects base64 on stdin.
        host=host_for(project.target_id)
        directory=launch_remote_transaction(host,adoption["lock"],["pcc-deploy",*args],base64.b64encode(bundle.read_bytes()),before_launch=before_launch)
        if before_launch is not None:
            return directory
        deadline=time.monotonic()+600
        while time.monotonic()<deadline:
            result=remote_transaction_result(host,directory)
            if result!="running":
                if result!="0":
                    raise RuntimeError("Remote deployment failed; operation "+directory)
                output=run(host,"cat "+shlex.quote(directory+"/output"),timeout=15)
                if "PCC_DEPLOYED="+commit not in output.splitlines():
                    raise RuntimeError("Deployment not confirmed")
                return
            time.sleep(2)
        raise RuntimeError("Remote operation still unconfirmed: "+directory)


def reconcile_adopted_operation(project, adoption, path):
    """Called under the binding lock; never starts or retries a transaction."""
    pending = adoption.get("pending_operation")
    previous = adoption.get("last_operation", {})
    late = not pending and previous.get("state") == "manual_recovery" and previous.get("exit_code") in ("interrupted", "73", "74")
    if late:
        pending = previous
    if not pending:
        return adoption
    from app.credential_store import _atomic_json
    host = host_for(project.target_id)
    directory = pending["directory"]
    result = remote_transaction_result(host, directory)
    if result == "running" or (late and result not in ("0", "73", "74")):
        return adoption
    commit = pending["commit"]
    if result == "0":
        output = run(host, "cat "+shlex.quote(directory+"/output"), timeout=15)
        head = run(host, shlex.join(["git","-C",adoption["path"],"rev-parse","HEAD"]), timeout=15)
        if "PCC_DEPLOYED="+commit in output.splitlines() and head == commit:
            adoption["last_successful_deployment"] = commit
            adoption["commit"] = commit
            adoption.pop("validated_commit", None)
            adoption["last_operation"] = {"directory":directory,"commit":commit,"state":"succeeded"}
            adoption.pop("pending_operation", None)
            _atomic_json(path, adoption)
            return adoption
    if result in ("73", "74"):
        # A terminated worker may have left a recoverable previous checkout. Verify it independently.
        try:
            head = run(host, shlex.join(["git","-C",adoption["path"],"rev-parse","HEAD"]), timeout=15)
            command = shlex.join(["docker","compose","--project-directory",adoption["path"],"-p",adoption["name"],"-f",str(Path(adoption["path"])/adoption["compose"]),"ps","--format","json"])
            import json
            raw = run(host,command,timeout=15)
            rows = json.loads(raw) if raw.startswith("[") else [json.loads(line) for line in raw.splitlines()]
            base = ["docker","compose","--project-directory",adoption["path"],"-p",adoption["name"],"-f",str(Path(adoption["path"])/adoption["compose"])]
            expected = set(run(host,shlex.join(base+["config","--services"]),timeout=15).splitlines())
            clean = not run(host,shlex.join(["git","-C",adoption["path"],"status","--porcelain"]),timeout=15).strip()
            branch = run(host,shlex.join(["git","-C",adoption["path"],"branch","--show-current"]),timeout=15).strip()
            if head == adoption.get("last_successful_deployment") and clean and branch == project.branch and expected and {row.get("Service") for row in rows} == expected and all(row.get("State")=="running" and row.get("Health","") in ("","healthy") for row in rows):
                if {"renderer","control-center"} <= expected:
                    run(host,shlex.join(base+["exec","-T","renderer","test","-S","/run/renderer/renderer.sock"]),timeout=15)
                    run(host,shlex.join(base+["exec","-T","control-center","python","-c","import socket; s=socket.socket(socket.AF_UNIX); s.settimeout(3); s.connect('/run/renderer/renderer.sock'); s.close()"]),timeout=15)
                adoption["last_operation"]={**pending,"state":"rolled_back","exit_code":result}
                adoption.pop("pending_operation",None)
                _atomic_json(path,adoption)
                return adoption
        except (ValueError,RuntimeError,OSError,TypeError):
            pass
    if late:
        return adoption
    adoption["last_operation"] = {**pending,"state":"manual_recovery","exit_code":result}
    adoption.pop("pending_operation")
    _atomic_json(path, adoption)
    return adoption
