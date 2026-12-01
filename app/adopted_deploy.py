"""In-place deployment of an explicitly adopted Git/Compose installation."""
import base64
import socket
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
dc() { docker compose -p "$name" -f "$compose" "$@"; }
git checkout --no-overwrite-ignore "$commit"
rollback() {
    git checkout --no-overwrite-ignore "$branch" && dc up -d --build --wait
}
if dc config --quiet && dc build && dc up -d --wait --wait-timeout 90; then
    git branch -f "$branch" "$commit"
    git checkout "$branch"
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

def deploy_adopted(project, adoption, commit):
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
        command=shlex.join(["flock","-n",adoption["lock"],"bash","-c",SCRIPT,"pcc-deploy",*args])
        result=run(host_for(project.target_id),command,input_text=base64.b64encode(bundle.read_bytes()).decode(),timeout=600)
        if "PCC_DEPLOYED="+commit not in result.splitlines():
            raise RuntimeError("Deployment not confirmed")
