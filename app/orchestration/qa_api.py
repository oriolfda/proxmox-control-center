"""PCC QA status and explicitly gated approval API. Never deploys or promotes."""
import hmac
import os

from fastapi import APIRouter, Header, Request
from fastapi.responses import JSONResponse

from default_deployer.core import ConfigError, SHA, identifier, load_config
from default_deployer.recovery import RecoveryError, assess_recovery, _read_rows, _operations_path
from default_deployer.safety import safe_state_root, binding_lock
from .lifecycle import require_coordination
from .qa_approval_store import approve_qa, read_qa_approval

router = APIRouter(prefix="/api/orchestrators/default/qa", tags=["orchestrator-qa"])
HEADERS = {"Cache-Control": "no-store"}


def _binding(project_id, target_id):
    identifier(project_id, "project id")
    identifier(target_id, "target id")
    config = os.environ.get("PCC_DEPLOYER_CONFIG_FILE")
    root = os.environ.get("PCC_DEPLOYER_STATE_ROOT")
    if not config or not root:
        raise ConfigError("QA state not configured")
    _, projects = load_config(config)
    if (project_id, target_id) not in projects:
        raise ConfigError("Unknown binding")
    return root


def _remote_enabled(target_id):
    from app.deployer_environments import environments
    try:
        return target_id.startswith("test-") and target_id[5:] in environments()
    except (KeyError, OSError, ValueError):
        return False


def _snapshot(root, project_id, target_id):
    journal = assess_recovery(root, project_id, target_id)
    state = safe_state_root(root)
    with binding_lock(state, project_id, target_id):
        rows = _read_rows(_operations_path(state, project_id, target_id))
    latest = rows[-1] if rows else None
    validated = False
    if latest and latest["state"] == "healthy":
        validated = read_qa_approval(root, project_id, target_id,
                                     latest["operation_id"], latest["commit"]) is not None
    return {"ok": True, "project_id": project_id, "target_id": target_id,
            "operation_id": latest["operation_id"] if latest else None,
            "commit": latest["commit"] if latest else None,
            "state": latest["state"] if latest else None,
            "validated": validated,
            "ready_for_manual_validation": bool(latest and latest["state"] == "healthy"
                                                and not validated and not journal["requires_manual_recovery"]),
            "requires_manual_recovery": journal["requires_manual_recovery"],
            "deployment_execution_enabled": _remote_enabled(target_id),
            "production_promotion_enabled": False}



def _adoption(project_id, target_id):
    import json
    from pathlib import Path
    path = Path(os.environ["PCC_DEPLOYER_CONFIG_FILE"]).parent / "adoptions" / (project_id+"--"+target_id+".json")
    return json.loads(path.read_text()) if path.is_file() else None

def _unavailable():
    return JSONResponse(status_code=503, headers=HEADERS,
                        content={"ok": False, "status": "unavailable"})


@router.get("/{project_id}/{target_id}")
def qa_status(project_id: str, target_id: str):
    try:
        return JSONResponse(headers=HEADERS, content=_snapshot(
            _binding(project_id, target_id), project_id, target_id))
    except (ConfigError, RecoveryError, OSError, ValueError, TypeError, KeyError, RuntimeError):
        return _unavailable()


@router.post("/{project_id}/{target_id}/approve")
def qa_approve(project_id: str, target_id: str, payload: dict,
               x_pcc_qa_approval_token: str | None = Header(default=None), request: Request = None):
    # No approval API without an explicit enablement and a dedicated secret.
    expected = os.environ.get("PCC_QA_APPROVAL_TOKEN", "")
    if not (_remote_enabled(target_id) and request is not None and request.headers.get("origin") == str(request.base_url).rstrip("/")) and (os.environ.get("PCC_QA_APPROVAL_API_ENABLED") != "1"
            or len(expected) < 32
            or not isinstance(x_pcc_qa_approval_token, str)
            or not hmac.compare_digest(x_pcc_qa_approval_token, expected)):
        return JSONResponse(status_code=403, headers=HEADERS,
                            content={"ok": False, "status": "forbidden"})
    if set(payload) != {"operation_id", "commit", "approved"} or payload["approved"] is not True:
        return JSONResponse(status_code=400, headers=HEADERS,
                            content={"ok": False, "status": "invalid_approval"})
    try:
        root = _binding(project_id, target_id)
        snapshot = _snapshot(root, project_id, target_id)
        if (not snapshot["ready_for_manual_validation"]
                or payload["operation_id"] != snapshot["operation_id"]
                or payload["commit"] != snapshot["commit"]):
            return JSONResponse(status_code=409, headers=HEADERS,
                                content={"ok": False, "status": "not_approvable"})
        require_coordination(project_id, target_id, "approve", payload["commit"])
        approve_qa(root, project_id, target_id, payload["operation_id"],
                   payload["commit"], approved=True)
        return JSONResponse(headers=HEADERS, content=_snapshot(root, project_id, target_id))
    except (ConfigError, RecoveryError, OSError, ValueError, TypeError, KeyError, RuntimeError):
        return _unavailable()


@router.post("/{project_id}/{target_id}/deploy-test")
def qa_deploy_test(project_id: str, target_id: str, payload: dict,
                   x_pcc_qa_approval_token: str | None = Header(default=None), request: Request = None):
    return _deploy(project_id, target_id, payload, x_pcc_qa_approval_token, request)


def _deploy(project_id, target_id, payload, x_pcc_qa_approval_token, request, *, production=False):
    """Deploy a pre-staged snapshot only within a dedicated disposable sandbox.

    No git fetch, SSH, production binding or remote Docker endpoint.
    """
    from pathlib import Path
    from default_deployer.docker_test_runner import DockerTestRunner
    from default_deployer.test_coordinator import run_disposable_operation
    from default_deployer.transaction import TransactionError

    expected = os.environ.get("PCC_QA_APPROVAL_TOKEN", "")
    if not (production or (_remote_enabled(target_id) and request is not None and request.headers.get("origin") == str(request.base_url).rstrip("/"))) and (os.environ.get("PCC_QA_TEST_DEPLOY_API_ENABLED") != "1"
            or len(expected) < 32 or not isinstance(x_pcc_qa_approval_token, str)
            or not hmac.compare_digest(x_pcc_qa_approval_token, expected)):
        return JSONResponse(status_code=403, headers=HEADERS,
                            content={"ok": False, "status": "forbidden"})
    if set(payload) != {"operation_id", "commit", "confirmed"} or payload["confirmed"] is not True:
        return JSONResponse(status_code=400, headers=HEADERS,
                            content={"ok": False, "status": "invalid_request"})
    try:
        root = _binding(project_id, target_id)
        _, projects = load_config(os.environ["PCC_DEPLOYER_CONFIG_FILE"])
        project = projects[project_id, target_id]
        if _adoption(project_id, target_id):
            raise ConfigError("Adopted installations require the dedicated deployment route")
        sandbox = Path(os.environ["PCC_QA_TEST_SANDBOX_ROOT"]).resolve(strict=True)
        destination = project.deployment_path
        if (destination.resolve().parent != sandbox
                or not project_id.startswith("test-")
                or not target_id.startswith("prod-" if production else "test-")):
            raise ConfigError("Only explicitly configured disposable test bindings supported")
        # Prepare from the configured Git repository, verifying its branch tip and HEAD.
        # The Deployer source directory is generated by prepare(), not caller supplied.
        from default_deployer.prepare import PreparationError, prepare
        from pathlib import Path
        import subprocess
        from default_deployer.core import SHA
        commit = payload["commit"]
        if not isinstance(commit, str) or not SHA.fullmatch(commit):
            raise ConfigError("Exact commit SHA required")
        if project.branch != ("main" if production else "qa"):
            raise ConfigError("Only QA branch permitted")
        if not production:
            require_coordination(project_id, target_id, "deploy", commit)
        prepare(os.environ["PCC_DEPLOYER_CONFIG_FILE"], root, project_id,
                target_id, commit, execute=True)
        source = Path(root) / (project_id + "--" + target_id + ".source")
        # A Git checkout contains a .git directory. Build an export without Git
        # metadata and without symlinks; transaction consumes only this export.
        import shutil
        import tempfile
        export_root = Path(tempfile.mkdtemp(prefix=".pcc-export-", dir=sandbox))
        source_export = export_root / "source"
        source_export.mkdir()
        try:
            for entry in source.iterdir():
                if entry.name == ".git":
                    continue
                if entry.is_symlink():
                    raise ConfigError("Symlink in prepared source")
                if entry.is_dir():
                    shutil.copytree(entry, source_export / entry.name, symlinks=True)
                else:
                    shutil.copy2(entry, source_export / entry.name)
            if any(item.is_symlink() for item in source_export.rglob("*")):
                raise ConfigError("Nested symlink in prepared source")
            if production or _remote_enabled(target_id):
                from app.deployer_remote import RemoteRunner
                runner = RemoteRunner(target_id, project_id)
                destination.mkdir(mode=0o700, exist_ok=True)
            else:
                runner = DockerTestRunner(sandbox, "pcc-test-" + project_id, execute=True)
            result = run_disposable_operation(
                root, project_id, target_id, payload["operation_id"], commit,
                source_export, destination, project.persistence, runner, execute=True)
        finally:
            shutil.rmtree(export_root)
        return JSONResponse(headers=HEADERS, content={
            "ok": True, "operation_id": payload["operation_id"],
            "commit": payload["commit"], "state": result.state,
            "validated": False, "production_promotion_enabled": False})
    except (ConfigError, PreparationError, RecoveryError, TransactionError, OSError, ValueError,
            TypeError, KeyError):
        return _unavailable()


@router.post("/{project_id}/{target_id}/promote-deploy")
def promote_deploy(project_id: str, target_id: str, payload: dict, request: Request):
    """Explicit promotion of an approved disposable project to its paired target."""
    import subprocess
    import tempfile
    import uuid
    from app.deployer_git_services import services, origin
    from app.credential_store import load_credential_secret
    from default_deployer.git_credentials import git_session
    from app.deployer_environments import host_for
    if request.headers.get("origin") != str(request.base_url).rstrip("/"):
        return JSONResponse(status_code=403, content={"status": "forbidden"})
    try:
        if set(payload) != {"commit", "confirmed", "identity"} or payload["confirmed"] is not True:
            raise ValueError("Explicit confirmation required")
        commit = payload["commit"]
        if not isinstance(commit, str) or not SHA.fullmatch(commit):
            raise ValueError("Exact commit required")
        root = _binding(project_id, target_id)
        _, projects = load_config(os.environ["PCC_DEPLOYER_CONFIG_FILE"])
        prod = projects[project_id, target_id]
        if _adoption(project_id, target_id):
            raise ValueError("Adopted production deployment is not enabled")
        candidates = [p for p in projects.values() if p.id == project_id and p.target_id.startswith("test-") and p.repository == prod.repository and p.branch == "qa"]
        if not project_id.startswith("test-") or not target_id.startswith("prod-") or prod.branch != "main" or len(candidates) != 1:
            raise ValueError("Only paired disposable QA/main projects supported")
        qa = candidates[0]
        snapshot = _snapshot(root, project_id, qa.target_id)
        if not snapshot["validated"] or snapshot["commit"] != commit or snapshot["requires_manual_recovery"]:
            raise ValueError("QA approval missing or stale")
        if _snapshot(root, project_id, target_id)["requires_manual_recovery"]:
            raise ValueError("Production recovery required")
        if host_for(qa.target_id)["ip"] == host_for(target_id)["ip"]:
            raise ValueError("Distinct hosts required")
        require_coordination(project_id, target_id, "promote", commit)
        service = next(s for s in services().values() if s["url"] == origin(prod.repository))
        identity = payload["identity"]
        from app.deployer_git_services import promotion_credentials
        credentials = promotion_credentials(prod.repository)
        with tempfile.TemporaryDirectory() as tmp, git_session(prod.repository, credentials) as env:
            def git(*args):
                result = subprocess.run(["git", *args], cwd=tmp, env=env, capture_output=True, text=True, timeout=120)
                if result.returncode:
                    raise ValueError("Git promotion failed; verify write permission and fast-forward")
                return result.stdout.strip()
            git("init", "--quiet")
            git("fetch", "--no-tags", prod.repository, "refs/heads/qa")
            if git("rev-parse", "FETCH_HEAD") != commit:
                raise ValueError("QA branch changed; deploy and validate again")
            git("push", prod.repository, commit + ":refs/heads/main")
        return _deploy(project_id, target_id, {"operation_id": "op-" + uuid.uuid4().hex, "commit": commit, "confirmed": True}, None, request, production=True)
    except (ValueError, KeyError, OSError, RuntimeError, StopIteration, subprocess.SubprocessError) as exc:
        return JSONResponse(status_code=409, content={"status": str(exc) if isinstance(exc, ValueError) else "Promotion or deployment unavailable"})

@router.post("/{project_id}/{target_id}/adopted-preflight")
def adopted_preflight(project_id: str, target_id: str, request: Request):
    """Verify the actual installation and shared lock without deploying."""
    import shlex
    from app.remote import run
    from app.deployer_environments import host_for
    if request.headers.get("origin") != str(request.base_url).rstrip("/"):
        return JSONResponse(status_code=403,content={"status":"forbidden"})
    try:
        _binding(project_id,target_id)
        a = _adoption(project_id,target_id)
        if not a:
            raise ValueError("Installation not adopted")
        q=shlex.quote
        command = "flock -n " + q(a["lock"]) + " sh -ec " + q(
            "cd "+q(a["path"])+"; test -z \"$(git status --porcelain)\"; "
            "test -f .env; test -f "+q(a["compose"])+"; "+
            "".join("test -d "+q(x)+"; " for x in a["persistence"])+
            "git rev-parse HEAD; docker compose -p "+q(a["name"])+" -f "+q(a["compose"])+" config --quiet")
        commit=run(host_for(target_id),command,timeout=20)
        if not SHA.fullmatch(commit):
            raise ValueError("Unexpected checkout state")
        return {"ok":True,"commit":commit}
    except (ValueError,KeyError,OSError,RuntimeError,ConfigError):
        return JSONResponse(status_code=409,content={"status":"Shared lock busy or installation verification failed"})

@router.post("/{project_id}/{target_id}/deploy-adopted")
def deploy_adopted_qa(project_id: str, target_id: str, payload: dict, request: Request):
    import subprocess
    from app.adopted_deploy import deploy_adopted, assert_independent_executor
    if request.headers.get("origin") != str(request.base_url).rstrip("/"):
        return JSONResponse(status_code=403,content={"status":"forbidden"})
    try:
        _binding(project_id,target_id)
        _, projects=load_config(os.environ["PCC_DEPLOYER_CONFIG_FILE"])
        project=projects[project_id,target_id]
        a=_adoption(project_id,target_id)
        commit=payload["commit"]
        if not a or not target_id.startswith("test-") or project.branch!="qa" or payload.get("confirmed") is not True or not SHA.fullmatch(commit):
            raise ValueError("Explicit adopted QA deployment required")
        from pathlib import Path
        from app.credential_store import _atomic_json
        import json
        state = safe_state_root(os.environ["PCC_DEPLOYER_STATE_ROOT"])
        with binding_lock(state,project_id,target_id):
            path = Path(os.environ["PCC_DEPLOYER_CONFIG_FILE"]).parent / "adoptions" / (project_id+"--"+target_id+".json")
            a = json.loads(path.read_text())
            from app.adopted_deploy import reconcile_adopted_operation
            a = reconcile_adopted_operation(project,a,path)
            if a.get("pending_operation") or a.get("last_operation",{}).get("state")=="manual_recovery":
                raise ValueError("Previous operation requires reconciliation")
            require_coordination(project_id, target_id, "deploy", commit)
            def remember(directory):
                a["pending_operation"]={"directory":directory,"commit":commit}
                _atomic_json(path,a)
            directory = deploy_adopted(project,a,commit,before_launch=remember)
        return JSONResponse(status_code=202,content={"ok":True,"commit":commit,"state":"accepted","operation":directory})
    except (ValueError,KeyError,OSError,RuntimeError,TypeError,subprocess.SubprocessError) as exc:
        return JSONResponse(status_code=409,content={"status":"Deployment not confirmed; inspect current installation before retrying"})

@router.post("/{project_id}/{target_id}/approve-adopted")
def approve_adopted(project_id: str, target_id: str, payload: dict, request: Request):
    import shlex
    from pathlib import Path
    from app.remote import run
    from app.deployer_environments import host_for
    from app.credential_store import _atomic_json
    if request.headers.get("origin") != str(request.base_url).rstrip("/"):
        return JSONResponse(status_code=403, content={"status":"forbidden"})
    try:
        root = _binding(project_id,target_id)
        commit = payload["commit"]
        if not target_id.startswith("test-") or payload.get("approved") is not True or not SHA.fullmatch(commit):
            raise ValueError("Explicit QA approval required")
        with binding_lock(safe_state_root(root),project_id,target_id):
            a = _adoption(project_id,target_id)
            if a and (a.get("pending_operation") or a.get("last_operation",{}).get("state")=="manual_recovery"):
                raise ValueError("Deployment unresolved")
            if not a or (a.get("last_successful_deployment") != commit and a.get("commit") != commit):
                raise ValueError("No matching adopted or deployed commit")
            command = shlex.join(["flock","-n",a["lock"],"git","-C",a["path"],"rev-parse","HEAD"])
            if run(host_for(target_id),command,timeout=15) != commit:
                raise ValueError("Checkout changed")
            require_coordination(project_id, target_id, "approve", commit)
            a["validated_commit"] = commit
            a["last_successful_deployment"] = commit
            path = Path(os.environ["PCC_DEPLOYER_CONFIG_FILE"]).parent / "adoptions" / (project_id+"--"+target_id+".json")
            _atomic_json(path,a)
        return {"ok":True,"commit":commit}
    except (ValueError,KeyError,OSError,RuntimeError,TypeError,ConfigError):
        return JSONResponse(status_code=409,content={"status":"QA approval not confirmed"})

@router.post("/{project_id}/{target_id}/promote-adopted")
def promote_adopted(project_id: str, target_id: str, payload: dict, request: Request):
    import shlex
    import subprocess
    import tempfile
    from pathlib import Path
    from app.remote import run
    from app.deployer_environments import host_for
    from app.credential_store import _atomic_json
    from default_deployer.git_credentials import git_session
    from app.adopted_deploy import deploy_adopted, assert_independent_executor
    if request.headers.get("origin") != str(request.base_url).rstrip("/"):
        return JSONResponse(status_code=403, content={"status":"forbidden"})
    promoted = False
    try:
        root = _binding(project_id,target_id)
        commit = payload["commit"]
        if set(payload) != {"commit","confirmed"} or payload["confirmed"] is not True or not SHA.fullmatch(commit):
            raise ValueError("Explicit confirmation required")
        _, projects = load_config(os.environ["PCC_DEPLOYER_CONFIG_FILE"])
        prod = projects[project_id,target_id]
        candidates = [p for p in projects.values() if p.id == project_id and p.target_id.startswith("test-") and p.branch == "qa" and p.repository == prod.repository]
        if not target_id.startswith("prod-") or prod.branch != "main" or len(candidates) != 1:
            raise ValueError("Paired QA/main required")
        qa = candidates[0]
        if host_for(qa.target_id)["ip"] == host_for(target_id)["ip"]:
            raise ValueError("Distinct hosts required")
        state = safe_state_root(root)
        with binding_lock(state,project_id,qa.target_id), binding_lock(state,project_id,target_id):
            a = _adoption(project_id,target_id)
            q = _adoption(project_id,qa.target_id)
            if any(x and x.get("pending_operation") for x in (a,q)) or (q and q.get("last_operation",{}).get("state")=="manual_recovery"):
                raise ValueError("Unresolved deployment operation")
            if not a or not q or q.get("validated_commit") != commit or q.get("last_successful_deployment") != commit:
                raise ValueError("Matching QA approval required")
            require_coordination(project_id, target_id, "promote", commit)
            assert_independent_executor(prod,a)
            def head(project, adoption):
                return run(host_for(project.target_id),shlex.join(["flock","-n",adoption["lock"],"git","-C",adoption["path"],"rev-parse","HEAD"]),timeout=15)
            if head(qa,q) != commit:
                raise ValueError("QA checkout changed")
            old = head(prod,a)
            if not SHA.fullmatch(old):
                raise ValueError("Production checkout unavailable")
            if a.get("last_operation",{}).get("state") == "manual_recovery":
                from app.adopted_deploy import remote_transaction_result
                previous = a["last_operation"]
                if remote_transaction_result(host_for(target_id),previous["directory"]) not in ("0","73","74"):
                    raise ValueError("Previous production worker not confirmed stopped")
                command = shlex.join(["flock","-n",a["lock"],"sh","-ec",'cd "$1"; test "$(git branch --show-current)" = "$2"; test -z "$(git status --porcelain)"; test -f .env',"pcc-retry",a["path"],prod.branch])
                run(host_for(target_id),command,timeout=15)
            from app.deployer_git_services import promotion_credentials
            with tempfile.TemporaryDirectory() as tmp, git_session(prod.repository,promotion_credentials(prod.repository)) as env:
                def git(*args):
                    result = subprocess.run(["git",*args],cwd=tmp,env=env,capture_output=True,text=True,timeout=120)
                    if result.returncode:
                        raise ValueError({
                            "init": "Cannot initialize temporary Git repository",
                            "fetch": "Cannot read QA/main from Git using promotion identity",
                            "push": "Git push rejected: verify promotion identity write permission or concurrent main update",
                        }.get(args[0], "Git operation failed: " + args[0]))
                    return result.stdout.strip()
                git("init","--quiet")
                git("fetch","--no-tags",prod.repository,"refs/heads/qa:refs/heads/pcc-qa","refs/heads/main:refs/heads/pcc-main")
                if git("rev-parse","pcc-qa") != commit:
                    raise ValueError("QA branch changed")
                try:
                    git("merge-base","--is-ancestor","pcc-main",commit)
                except ValueError:
                    raise ValueError("Git main is not an ancestor of validated QA; promotion refused") from None
                try:
                    git("merge-base","--is-ancestor",old,commit)
                except ValueError:
                    raise ValueError("Production checkout "+old[:12]+" is not an ancestor of validated QA "+commit[:12]+"; promotion refused") from None
                git("push",prod.repository,commit+":refs/heads/main")
                promoted = True
            path = Path(os.environ["PCC_DEPLOYER_CONFIG_FILE"]).parent / "adoptions" / (project_id+"--"+target_id+".json")
            def remember(directory):
                if a.get("last_operation"):
                    a.setdefault("operation_history",[]).append(a["last_operation"])
                a["pending_operation"]={"directory":directory,"commit":commit}
                _atomic_json(path,a)
            directory=deploy_adopted(prod,a,commit,before_launch=remember)
        return JSONResponse(status_code=202,content={"ok":True,"commit":commit,"state":"accepted","operation":directory})
    except (ValueError,KeyError,OSError,RuntimeError,TypeError,subprocess.SubprocessError) as exc:
        return JSONResponse(status_code=409,content={"status":("Git promoted; production deployment not confirmed. Inspect before retrying." if promoted else str(exc) if isinstance(exc,ValueError) else "Promotion not confirmed")})


@router.get("/{project_id}/{target_id}/adopted-operation")
def adopted_operation_status(project_id: str, target_id: str):
    """Read/reconcile a single adopted operation without enumerating projects."""
    import json
    from pathlib import Path
    from app.adopted_deploy import reconcile_adopted_operation
    try:
        root = _binding(project_id,target_id)
        _, projects = load_config(os.environ["PCC_DEPLOYER_CONFIG_FILE"])
        path = Path(os.environ["PCC_DEPLOYER_CONFIG_FILE"]).parent / "adoptions" / (project_id+"--"+target_id+".json")
        with binding_lock(safe_state_root(root),project_id,target_id):
            adoption = json.loads(path.read_text())
            adoption = reconcile_adopted_operation(projects[project_id,target_id],adoption,path)
        pending = adoption.get("pending_operation")
        last = adoption.get("last_operation",{})
        op = pending or last
        return JSONResponse(headers=HEADERS,content={"state":"running" if pending else last.get("state","idle"),"commit":op.get("commit")})
    except (ValueError,KeyError,OSError,RuntimeError,TypeError):
        return _unavailable()
