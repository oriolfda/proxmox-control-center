"""Read-only PCC Default Deployer inventory and recovery diagnostics.

The API never accepts arbitrary filesystem paths and never executes Docker.
"""
import os
import json
import subprocess
import re
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from default_deployer.git_credentials import git_env, git_session
from default_deployer.core import ConfigError, load_config, parse_config
from default_deployer.lab_registration import prepare_candidate, verify_physical_isolation, LAB_ID, TARGET_ID
from default_deployer.recovery import RecoveryError, assess_recovery

router = APIRouter(prefix="/api/deployer", tags=["deployer"])
_CONFIG_ENV = "PCC_DEPLOYER_CONFIG_FILE"
_STATE_ENV = "PCC_DEPLOYER_STATE_ROOT"


@router.get("/capabilities")
def capabilities():
    return {
        "engine": "default-deployer",
        "bundled": True,
        "schema_version": 1,
        "configuration_validation": True,
        "git_prepare_library": True,
        "compose_preflight_library": True,
        "transaction_prototype": True,
        "recovery_assessment_library": True,
        "live_deployment_enabled": False,
        "automatic_recovery_enabled": False,
        "remote_api_enabled": False,
    }


@router.get("/inventory")
def inventory():
    """Show configured bindings without exposing repositories, paths or secrets."""
    headers = {"Cache-Control": "no-store"}
    config = os.environ.get(_CONFIG_ENV)
    state_root = os.environ.get(_STATE_ENV)
    if not config or not state_root:
        return JSONResponse(headers=headers, content={
            "ok": True, "configured": False, "bindings": [], "read_only": True,
        })
    try:
        if not Path(config).is_absolute() or not Path(state_root).is_absolute():
            raise ConfigError("Configuration paths must be absolute")
        targets, projects = load_config(config)
        bindings = []
        for project in projects.values():
            status = assess_recovery(state_root, project.id, project.target_id)
            adoption_file = Path(config).parent / "adoptions" / (project.id+"--"+project.target_id+".json")
            adoption = json.loads(adoption_file.read_text()) if adoption_file.is_file() else None
            if adoption:
                try:
                    if adoption.get("pending_operation") or (adoption.get("last_operation",{}).get("state")=="manual_recovery" and adoption.get("last_operation",{}).get("exit_code") in ("interrupted","73","74")):
                        from default_deployer.safety import binding_lock, safe_state_root
                        from app.adopted_deploy import reconcile_adopted_operation
                        with binding_lock(safe_state_root(state_root),project.id,project.target_id):
                            adoption=json.loads(adoption_file.read_text())
                            adoption=reconcile_adopted_operation(project,adoption,adoption_file)
                    import shlex
                    from app.remote import run
                    from app.deployer_environments import host_for
                    commit = run(host_for(project.target_id), "git -C "+shlex.quote(adoption["path"])+" rev-parse HEAD", timeout=5)
                    adoption["commit"] = commit if re.fullmatch(r"[0-9a-f]{40}",commit) else None
                except (OSError,RuntimeError,ValueError):
                    adoption["commit"] = None
            bindings.append({
                "adoption": adoption,
                "project_id": project.id,
                "target_id": project.target_id,
                "requires_manual_recovery": status["requires_manual_recovery"] or bool(adoption and adoption.get("last_operation",{}).get("state")=="manual_recovery"),
                "operations": status["operations"],
                "last_state": status["last_state"],
            })
        aliases = unused_project_aliases(projects, bindings)
        bindings.sort(key=lambda item: (item["project_id"], item["target_id"]))
    except (ConfigError, RecoveryError, OSError, ValueError, TypeError, KeyError):
        return JSONResponse(status_code=503, headers=headers, content={
            "ok": False, "configured": True, "status": "unavailable",
            "read_only": True,
        })
    return JSONResponse(headers=headers, content={
        "ok": True, "configured": True, "bindings": bindings,
        "target_count": len(targets), "read_only": True, "unused_aliases": aliases,
    })


@router.get("/git-qa")
def git_qa_versions(include_production: bool = False):
    """Read current QA branch tips for configured projects; no checkout or deploy."""
    headers = {"Cache-Control": "no-store"}
    config = os.environ.get(_CONFIG_ENV)
    if not config:
        return JSONResponse(headers=headers, content={"ok": True, "configured": False, "versions": []})
    try:
        _, projects = load_config(config)
    except (ConfigError, OSError, ValueError, TypeError, KeyError):
        return JSONResponse(status_code=503, headers=headers,
                            content={"ok": False, "status": "unavailable"})
    versions = []
    for project in sorted(projects.values(), key=lambda p: (p.id, p.target_id)):
        row = {"project_id": project.id, "target_id": project.target_id,
               "branch": project.branch, "commit": None, "available": False}
        if project.branch != "qa" and not include_production:
            row["status"] = "not_qa"
        else:
            try:
                with git_session(project.repository,target_id=project.target_id) as env:
                    result = subprocess.run(
                    ["git", "-c", "credential.helper=", "ls-remote", "--exit-code",
                     project.repository, "refs/heads/" + project.branch],
                    capture_output=True, text=True, timeout=8, check=False,
                    env=env)
                match = re.fullmatch(r"([0-9a-f]{40})\s+refs/heads/" + re.escape(project.branch) + r"\s*", result.stdout)
                if result.returncode == 0 and match:
                    row["commit"] = match.group(1)
                    row["available"] = True
                    row["status"] = "available"
                else:
                    row["status"] = "unavailable"
            except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
                row["status"] = "unavailable"
        versions.append(row)
    return JSONResponse(headers=headers, content={"ok": True, "configured": True, "versions": versions})


@router.get("/lab-candidate")
def lab_candidate():
    """Redacted offline compatibility check; never persists a candidate."""
    config = os.environ.get(_CONFIG_ENV)
    result = {"project_id": LAB_ID, "target_id": TARGET_ID,
              "registered": None, "deployable": False, "read_only": True,
              "physical_isolation": "not_checked", "registration_enabled": False,
              "authorization": {"required": True, "state": "disabled",
                                "scope": "lab-registration", "schema_version": 1},
              "recovery_enabled": False, "simulation_enabled": True}
    status = "not_configured"
    if config:
        try:
            if not Path(config).is_absolute():
                raise ConfigError("Configuration path must be absolute")
            raw = json.loads(Path(config).read_text(encoding="utf-8"))
            _, projects = parse_config(raw)
            result["registered"] = (LAB_ID, TARGET_ID) in projects
            if result["registered"]:
                status = "registered"
            else:
                try:
                    prepare_candidate(raw)
                    status = "compatible"
                    try:
                        verify_physical_isolation(raw)
                        result["physical_isolation"] = "verified"
                    except ConfigError:
                        result["physical_isolation"] = "not_verified"
                except ConfigError:
                    status = "conflict"
        except (OSError, ValueError, TypeError, KeyError):
            status = "unavailable"
    return JSONResponse(headers={"Cache-Control": "no-store"},
                        content={**result, "status": status})


@router.post("/lab-simulation")
def lab_simulation():
    """Run synthetic transaction only; no caller-supplied paths or data."""
    from default_deployer.lab_transaction import simulate_transaction
    try:
        result = simulate_transaction()
    except (ConfigError, OSError, ValueError, RuntimeError):
        return JSONResponse(status_code=503, headers={"Cache-Control": "no-store"},
                            content={"status": "failed", "registered": False,
                                     "deployable": False, "registration_enabled": False})
    return JSONResponse(headers={"Cache-Control": "no-store"}, content=result)

@router.post("/register")
def register_project(payload: dict):
    """Register a new local QA project, without deploying or modifying existing projects."""
    from default_deployer.core import identifier
    from default_deployer.safety import safe_state_root
    from default_deployer.git_credentials import git_env, repository_ref
    from app.credential_store import set_credential, _atomic_json
    import fcntl
    try:
        legacy = {"id", "repository", "git_service", "host_id"}
        paired = set(payload) == legacy | {"production_host_id", "production_branch"}
        if set(payload) != legacy and not paired:
            raise ValueError("Invalid fields")
        pid = identifier(payload["id"], "project id")
        if len(pid) > 40:
            raise ValueError("Project name too long")
        repo = payload["repository"]
        from app.deployer_git_services import services, origin, credentials_for
        service = services()[payload["git_service"]]
        if origin(repo) != service["url"]:
            raise ValueError("Repository does not match Git service")
        credentials = credentials_for(repo,"test-"+payload["host_id"])
        with git_session(repo,credentials,"test-"+payload["host_id"]) as env:
            result = subprocess.run(["git", "-c", "credential.helper=", "ls-remote", "--exit-code", repo, "refs/heads/qa"],
                                env=env, capture_output=True, text=True, timeout=15)
        if result.returncode or not re.fullmatch(r"[0-9a-f]{40}\s+refs/heads/qa\s*", result.stdout):
            return JSONResponse(status_code=400, content={"status": "Git QA inaccessible"})
        if paired:
            from app.deployer_environments import environments
            prod = identifier(payload["production_host_id"], "production host")
            branch = payload["production_branch"]
            if prod == payload["host_id"] or prod not in environments() or branch == "qa":
                raise ValueError("Production must use a distinct environment and branch")
            if not service.get("bindings", {}).get(prod):
                raise ValueError("Production Git identity missing")
        config = Path(os.environ[_CONFIG_ENV])
        sandbox = safe_state_root(os.environ["PCC_QA_TEST_SANDBOX_ROOT"])
        runtime = safe_state_root(config.parent / "runtime", create=True)
        with open(config.parent / "registration.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            raw = json.loads(config.read_text())
            target = {"id": "test-" + identifier(payload["host_id"], "host id"), "environment": "test", "deployment_root": str(sandbox), "runtime_root": str(runtime)}
            from app.deployer_remote import check_host
            check_host(target["id"])
            existing = next((t for t in raw["targets"] if t["id"] == target["id"]), None)
            if existing is None:
                raw["targets"].append(target)
            elif existing != target:
                raise ValueError("Target conflict")
            destination = sandbox / pid
            if destination.exists() or destination.is_symlink():
                raise ValueError("Project already exists")
            raw["projects"].append({"id": pid, "target_id": target["id"], "repository": repo, "branch": "qa",
                                    "deployment_path": str(destination), "runtime_path": str(runtime / pid),
                                    "compose_file": "compose.yaml", "env_file": ".env", "persistence": []})
            if paired:
                prod_target = {"id": "prod-" + prod, "environment": "production",
                               "deployment_root": str(sandbox), "runtime_root": str(runtime)}
                existing_prod = next((t for t in raw["targets"] if t["id"] == prod_target["id"]), None)
                if existing_prod is None:
                    raw["targets"].append(prod_target)
                elif existing_prod != prod_target:
                    raise ValueError("Production target conflict")
                raw["projects"].append({**raw["projects"][-1], "target_id": prod_target["id"],
                    "branch": branch, "deployment_path": str(sandbox / (pid + "--" + prod_target["id"])),
                    "runtime_path": str(runtime / (pid + "--" + prod_target["id"]))})
            parse_config(raw)
            _atomic_json(str(config), raw)
        return {"ok": True, "project_id": pid, "target_id": target["id"]}
    except (ValueError, TypeError, KeyError, OSError, RuntimeError, subprocess.TimeoutExpired):
        return JSONResponse(status_code=400, content={"status": "Registration failed"})

@router.get("/hosts")
def deployer_hosts():
    from app.deployer_environments import environments
    return {"hosts": [{"id": k, "name": k} for k in environments()]}

@router.post("/environments")
def add_environment(payload: dict):
    from app.deployer_environments import save_environment
    try:
        return save_environment(payload)
    except (ValueError, RuntimeError, OSError, KeyError, subprocess.TimeoutExpired):
        return JSONResponse(status_code=400,content={"status":"Environment or SSH verification failed"})

@router.post("/environments/prepare")
def prepare_environment_endpoint(payload: dict):
    from app.deployer_environments import prepare_environment
    try:
        return prepare_environment(payload)
    except ValueError as exc:
        return JSONResponse(status_code=400,content={"status":str(exc)})
    except (RuntimeError,OSError,KeyError,subprocess.SubprocessError) as exc:
        import logging
        logging.getLogger(__name__).exception("SSH preparation failed")
        return JSONResponse(status_code=400,content={"status":"SSH preparation failed: "+type(exc).__name__})

@router.post("/environments/confirm")
def confirm_environment_endpoint(payload: dict):
    from app.deployer_environments import confirm_environment
    try:
        return confirm_environment(payload["id"])
    except (ValueError,RuntimeError,OSError,KeyError,subprocess.SubprocessError):
        return JSONResponse(status_code=400,content={"status":"SSH verification failed; check authorized key and host fingerprint"})

@router.get("/git-services")
def git_services():
    from app.deployer_git_services import services
    return {"services":list(services().values())}

@router.post("/git-services")
def save_git_service(payload: dict):
    from app.deployer_git_services import save
    try:
        return save(payload)
    except (ValueError,KeyError,RuntimeError,OSError):
        return JSONResponse(status_code=400,content={"status":"Git service configuration failed"})

@router.get("/environments")
def list_environments():
    from app.deployer_environments import environments
    return {"environments":[{"id":k,"address":v["ip"],"user":v["endpoints"]["ssh"]["user"]} for k,v in environments().items()]}

@router.post("/git-identities")
def save_git_identity(payload: dict):
    from app.deployer_git_services import save_identity
    try:
        return save_identity(payload)
    except (ValueError,KeyError,RuntimeError,OSError):
        return JSONResponse(status_code=400,content={"status":"Git identity configuration failed"})

@router.post("/git-bindings")
def save_git_binding(payload: dict):
    from app.deployer_git_services import bind_identity
    try:
        return bind_identity(payload)
    except (ValueError,KeyError,RuntimeError,OSError):
        return JSONResponse(status_code=400,content={"status":"Git environment binding failed"})

@router.get("/environment-credentials")
def environment_credentials():
    from app.deployer_environments import existing_ssh_credentials
    return {"credentials":existing_ssh_credentials()}

@router.post("/environments/reuse")
def reuse_environment_endpoint(payload: dict):
    from app.deployer_environments import reuse_environment
    try:
        save=payload.get("save",False)
        if type(save) is not bool:
            raise ValueError("Invalid save flag")
        return reuse_environment({k:v for k,v in payload.items() if k!="save"},save=save)
    except (ValueError,RuntimeError,OSError,KeyError,TypeError):
        return JSONResponse(status_code=400,content={"status":"Invalid environment or credential"})

@router.post("/environments/discover-key")
def discover_environment_key(payload: dict):
    from app.deployer_environments import discover_host_key
    try:
        return discover_host_key(payload["address"])
    except (ValueError,KeyError,OSError,subprocess.SubprocessError):
        return JSONResponse(status_code=400,content={"status":"SSH host key unavailable"})

@router.post("/adoption")
def save_adoption(payload: dict):
    """Record an existing installation without changing the remote host."""
    import shlex
    from app.remote import run
    from app.deployer_environments import host_for
    from app.credential_store import _atomic_json
    try:
        pid, target = payload["project_id"], payload["target_id"]
        _, projects = load_config(os.environ[_CONFIG_ENV])
        project = projects[pid, target]
        path, compose, name, lock = (payload[k] for k in ("path", "compose", "name", "lock"))
        if not re.fullmatch(r"/[a-zA-Z0-9_./-]+", path) or ".." in Path(path).parts:
            raise ValueError("Invalid path")
        if not re.fullmatch(r"[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*\.ya?ml", compose) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name):
            raise ValueError("Invalid Compose configuration")
        if not re.fullmatch(r"/run/lock/[a-zA-Z0-9_.-]+", lock):
            raise ValueError("Invalid lock path")
        persistence = payload["persistence"].split(",")
        persistence = [x.strip() for x in persistence if x.strip()]
        if any(not re.fullmatch(r"[a-zA-Z0-9_-]+", x) for x in persistence):
            raise ValueError("Invalid persistence")
        q = shlex.quote
        command = "cd " + q(path) + " && test -f " + q(compose) + " && test -f .env && git rev-parse HEAD && git branch --show-current"
        result = run(host_for(target), command, timeout=15).splitlines()
        if len(result)!=2 or not re.fullmatch(r"[0-9a-f]{40}",result[0]) or result[1]!=project.branch:
            raise ValueError("Existing checkout does not match branch")
        record = {"path":path,"compose":compose,"name":name,"lock":lock,"persistence":persistence,"commit":result[0],"branch":result[1]}
        directory=Path(os.environ[_CONFIG_ENV]).parent / "adoptions"
        directory.mkdir(mode=0o700,exist_ok=True)
        _atomic_json(str(directory / (pid+"--"+target+".json")),record)
        return {"ok":True,"adoption":record}
    except (KeyError,ValueError,OSError,RuntimeError,TypeError):
        return JSONResponse(status_code=400,content={"status":"Adoption verification failed"})


@router.post("/git-promoters")
def save_git_promoter(payload: dict):
    from app.deployer_git_services import bind_promoter
    try:
        return bind_promoter(payload)
    except (ValueError,KeyError,RuntimeError,OSError):
        return JSONResponse(status_code=400,content={"status":"Git promotion binding failed"})

@router.post("/git-identities/prepare")
def prepare_git_identity_endpoint(payload: dict):
    from app.deployer_git_services import prepare_git_identity
    try:
        return prepare_git_identity(payload)
    except (ValueError,KeyError,RuntimeError,OSError,subprocess.SubprocessError):
        return JSONResponse(status_code=400,content={"status":"Cannot prepare SSH identity; select an existing trusted Git identity"})

@router.post("/git-identities/confirm")
def confirm_git_identity_endpoint(payload: dict):
    from app.deployer_git_services import confirm_git_identity
    try:
        return confirm_git_identity(payload)
    except (ValueError,KeyError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
        return JSONResponse(status_code=400,content={"status":str(exc) if isinstance(exc,ValueError) else "Git identity verification failed"})

@router.get("/git-repositories")
def git_repositories(service_id: str):
    from app.deployer_git_services import services, origin
    try:
        service=services()[service_id]
        _, projects=load_config(os.environ[_CONFIG_ENV])
        repos={}
        for project in projects.values():
            try:
                if origin(project.repository)==service["url"]:
                    repos[project.repository]=project.repository.rsplit("/",1)[-1].removesuffix(".git")
            except ValueError:
                continue
        return {"repositories":[{"id":url,"name":name+" · "+url} for url,name in sorted(repos.items())]}
    except (ConfigError,ValueError,KeyError,OSError):
        return JSONResponse(status_code=400,content={"status":"Cannot list configured repositories"})

@router.post("/attach-existing")
def attach_existing(payload: dict):
    """Verify both installations before registering a new route. Never deploy."""
    import shlex
    from app.remote import run
    from app.deployer_environments import host_for
    from app.credential_store import _atomic_json
    from default_deployer.core import identifier
    try:
        pid=identifier(payload["id"],"project id")
        repo=payload["repository"]
        installs=payload["installations"]
        expected={"test-"+payload["host_id"]:"qa","prod-"+payload["production_host_id"]:payload["production_branch"]}
        if len(installs) not in (1,2) or len({a["target_id"] for a in installs})!=len(installs) or "test-"+payload["host_id"] not in {a["target_id"] for a in installs} or not {a["target_id"] for a in installs}<=set(expected):
            raise ValueError("QA installation required")
        records={}
        for a in installs:
            if a.get("lock_coordination_confirmed") is not True:
                raise ValueError("Shared lock coordination must be confirmed before registration")
            target=a["target_id"]
            path,compose,name,lock=(a[k] for k in ("path","compose","name","lock"))
            if not re.fullmatch(r"/[a-zA-Z0-9_./-]+",path) or ".." in Path(path).parts or not re.fullmatch(r"[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*\.ya?ml",compose) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*",name) or not re.fullmatch(r"/run/lock/[a-zA-Z0-9_.-]+",lock):
                raise ValueError("Invalid installation configuration")
            persistence=[x.strip() for x in a["persistence"].split(",") if x.strip()]
            if any(not re.fullmatch(r"[a-zA-Z0-9_-]+",x) for x in persistence):
                raise ValueError("Invalid persistence")
            q=shlex.quote
            command="cd "+q(path)+" && test -f .env && test -z \"$(git status --porcelain)\" && test \"$(git remote get-url origin)\" = "+q(repo)+" && docker compose -p "+q(name)+" -f "+q(compose)+" config --quiet"
            for item in persistence:
                command+=" && test -d "+q(item)+" && test -z \"$(git ls-files -- "+q(item)+")\""
            command+=" && test -z \"$(git ls-files -- .env)\" && git rev-parse HEAD && git branch --show-current"
            result=run(host_for(target),command,timeout=30).splitlines()
            if len(result)!=2 or not re.fullmatch(r"[0-9a-f]{40}",result[0]) or result[1]!=expected[target]:
                raise ValueError("Checkout verification failed")
            records[target]={"path":path,"compose":compose,"name":name,"lock":lock,"persistence":persistence,"commit":result[0],"branch":result[1]}
        registration_payload={k:v for k,v in payload.items() if k!="installations"}
        if len(records)==1:
            # Do not create a sandbox production binding for a real project.
            registration_payload.pop("production_host_id")
            registration_payload.pop("production_branch")
        registration=register_project(registration_payload)
        if isinstance(registration,JSONResponse):
            return registration
        directory=Path(os.environ[_CONFIG_ENV]).parent/"adoptions"
        directory.mkdir(mode=0o700,exist_ok=True)
        for target,record in records.items():
            _atomic_json(str(directory/(pid+"--"+target+".json")),record)
        if len(records)==1:
            _save_production_plan(pid,payload["production_host_id"],payload["production_branch"])
        return {"ok":True}
    except (ValueError,KeyError,TypeError,OSError,RuntimeError):
        return JSONResponse(status_code=400,content={"status":"Installation verification failed; check paths, Git branch, Compose and persistence"})

def _project_view_path():
    return Path(os.environ[_CONFIG_ENV]).parent / "project-view.json"

@router.get("/project-view")
def project_view():
    path = _project_view_path()
    return json.loads(path.read_text()) if path.exists() else {"preferences": {}, "hidden": []}

@router.post("/project-view")
def update_project_view(payload: dict, request: Request):
    import fcntl
    from app.credential_store import _atomic_json
    if request.headers.get("origin") != str(request.base_url).rstrip("/"):
        return JSONResponse(status_code=403, content={"status": "Forbidden"})
    action = payload.get("action")
    pid = payload.get("id", "")
    if action not in ("select", "hide", "restore", "detach", "reattach") or (action != "restore" and (not isinstance(pid,str) or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,80}",pid))) or (action in ("select","detach","reattach") and payload.get("engine") not in ("O01","Default")):
        return JSONResponse(status_code=400, content={"status":"Invalid project preference"})
    path = _project_view_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        view = project_view()
        if action in ("detach","reattach"):
            detached = view.setdefault("detached", {})
            engines = set(detached.get(pid, []))
            if action == "detach":
                engines.add(payload["engine"])
                if len(engines) > 1:
                    return JSONResponse(status_code=400, content={"status":"Keep at least one orchestrator associated"})
                if view["preferences"].get(pid) == payload["engine"]:
                    view["preferences"].pop(pid, None)
            else:
                engines.discard(payload["engine"])
            detached[pid] = sorted(engines)
        elif action == "select":
            if payload["engine"] in view.get("detached", {}).get(pid, []):
                return JSONResponse(status_code=400, content={"status":"Orchestrator is detached from view"})
            view["preferences"][pid] = payload["engine"]
        elif action == "hide":
            view["hidden"] = sorted(set(view["hidden"]) | {pid})
        else:
            view["hidden"] = []
        _atomic_json(path, view)
    return view

@router.post("/discover-installation")
def discover_installation(payload: dict):
    """Read Compose labels and mounts, never return container environment values."""
    import shlex
    from app.remote import run
    from app.deployer_environments import host_for
    try:
        name=payload["id"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*",name):
            raise ValueError("Invalid project")
        host=host_for(payload["target_id"])
        ids=run(host,"docker ps -aq --filter "+shlex.quote("label=com.docker.compose.project="+name),timeout=15).split()
        if not ids:
            return {"found":False}
        if any(not re.fullmatch(r"[a-f0-9]{12,64}",i) for i in ids):
            raise ValueError("Invalid container identifier")
        fmt='{{json .Config.Labels}} {{json .Mounts}}'
        # Use separate JSON objects per line to avoid exposing container secrets.
        labels=[json.loads(line) for line in run(host,"docker inspect --format "+shlex.quote("{{json .Config.Labels}}")+" "+" ".join(ids),timeout=15).splitlines()]
        mounts=[m for line in run(host,"docker inspect --format "+shlex.quote("{{json .Mounts}}")+" "+" ".join(ids),timeout=15).splitlines() for m in json.loads(line)]
        paths={x.get("com.docker.compose.project.working_dir") for x in labels}
        files={x.get("com.docker.compose.project.config_files") for x in labels}
        if len(paths)!=1 or len(files)!=1 or not next(iter(paths)) or not next(iter(files)):
            raise ValueError("Ambiguous Compose installation")
        path=next(iter(paths))
        compose=next(iter(files))
        if "," in compose or Path(compose).parent!=Path(path):
            raise ValueError("Multiple or external Compose files")
        persistence=set()
        details=[]
        for m in mounts:
            source=m.get("Source","")
            kind=m.get("Type","")
            if kind=="bind" and Path(source).parent==Path(path):
                persistence.add(Path(source).name)
            item={"type":kind,"source":m.get("Name") if kind=="volume" else source,"destination":m.get("Destination")}
            if item not in details:
                details.append(item)
        lock="/run/lock/pcc-deploy-"+name+".lock"
        candidates=run(host,"find /run/lock -maxdepth 1 -type f -name "+shlex.quote("*"+name+"*.lock")+" -print",timeout=10).splitlines()
        candidates=sorted({x for x in candidates if re.fullmatch(r"/run/lock/[a-zA-Z0-9_.-]+",x) and x!=lock})
        return {"lock":lock,"lock_candidates":candidates,"lock_verified":False,"found":True,"path":path,"compose":Path(compose).name,"name":name,"persistence":sorted(persistence),"mounts":details,"env_exists":run(host,"if test -f "+shlex.quote(path+"/.env")+"; then echo yes; else echo no; fi",timeout=10)=="yes"}
    except (ValueError,KeyError,TypeError,OSError,RuntimeError):
        return JSONResponse(status_code=400,content={"status":"Installation discovery failed"})

def _save_production_plan(pid, host, branch):
    from app.deployer_environments import environments
    from app.credential_store import _atomic_json
    from default_deployer.core import identifier
    import fcntl
    identifier(pid,"project id")
    if host not in environments() or not isinstance(branch,str) or not re.fullmatch(r"[a-zA-Z0-9_.-]+",branch) or branch=="qa":
        raise ValueError("Invalid production destination")
    _, projects=load_config(os.environ[_CONFIG_ENV])
    qa=[p for p in projects.values() if p.id==pid and p.target_id.startswith("test-")]
    if len(qa)!=1 or qa[0].target_id=="test-"+host:
        raise ValueError("Distinct QA and production required")
    path=Path(os.environ[_CONFIG_ENV]).parent/"production-plans.json"
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        plans=json.loads(path.read_text()) if path.exists() else {}
        plans[pid]={"host":host,"branch":branch}
        _atomic_json(path,plans)

@router.get("/production-plans")
def production_plans():
    path=Path(os.environ[_CONFIG_ENV]).parent/"production-plans.json"
    return json.loads(path.read_text()) if path.exists() else {}

@router.post("/production-plans")
def save_production_plan(payload:dict,request:Request):
    if request.headers.get("origin")!=str(request.base_url).rstrip("/"):
        return JSONResponse(status_code=403,content={"status":"Forbidden"})
    try:
        _save_production_plan(payload["id"],payload["host"],payload["branch"])
        return {"ok":True}
    except (ValueError,KeyError,TypeError,OSError,ConfigError):
        return JSONResponse(status_code=400,content={"status":"Invalid production destination"})


def unused_project_aliases(projects, bindings):
    """Hide only unused legacy test registrations, never their configuration."""
    aliases = []
    for pid in sorted({p.id for p in projects.values() if p.id.startswith("test-")}):
        canonical = pid[5:]
        old = [p for p in projects.values() if p.id == pid]
        new = [p for p in projects.values() if p.id == canonical]
        old_rows = [b for b in bindings if b["project_id"] == pid]
        adopted = [b for b in bindings if b["project_id"] == canonical and b["adoption"]]
        if not new or not adopted or not old_rows:
            continue
        if any(b["adoption"] or b["operations"] or b["last_state"] or b["requires_manual_recovery"] for b in old_rows):
            continue
        if not all(any(q.repository == p.repository for q in new) for p in old):
            continue
        # A legacy registration may include an unused production target.
        # Require the QA binding itself to match the adopted installation.
        qa = [p for p in old if p.target_id.startswith("test-")]
        if qa and all(any(q.repository == p.repository and q.target_id == p.target_id and q.branch == p.branch and any(b["target_id"] == q.target_id for b in adopted) for q in new) for p in qa):
            aliases.append(pid)
    return aliases

@router.post("/install-production")
def install_production(payload:dict,request:Request):
    if request.headers.get("origin")!=str(request.base_url).rstrip("/"):
        return JSONResponse(status_code=403,content={"status":"Forbidden"})
    from app.first_production import install
    try:
        return JSONResponse(status_code=202,content=install(payload,request.url.scheme=="https"))
    except (ValueError,KeyError,TypeError,OSError,RuntimeError,subprocess.SubprocessError):
        return JSONResponse(status_code=409,content={"status":"Installation not confirmed. Check Git and production destination before retrying; existing files are never overwritten."})

@router.get("/production-requirements/{pid}")
def first_production_requirements(pid:str):
    from app.first_production import production_requirements
    try:
        return production_requirements(pid)
    except (ValueError,KeyError,TypeError,OSError,RuntimeError,subprocess.SubprocessError):
        return JSONResponse(status_code=409,content={"status":"Cannot inspect QA environment variable names"})


@router.post("/production-move")
def production_move(payload: dict, request: Request):
    if request.headers.get("origin") != str(request.base_url).rstrip("/"):
        return JSONResponse(status_code=403, content={"status":"Forbidden"})
    from app.production_move import move, Blocked
    try:
        return move(payload, request.url.scheme == "https")
    except Blocked as exc:
        return JSONResponse(status_code=409, content={"status":str(exc)})
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError):
        return JSONResponse(status_code=409, content={"status":"check"})
