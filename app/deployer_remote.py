"""Deploy trusted, stateless QA Compose projects over existing PCC SSH access."""
import base64
import io
import json
import shlex
import tarfile
from pathlib import Path
from app import site_config
from app.remote import run
from default_deployer.core import ConfigError

def host_for(target_id):
    host = next((h for h in site_config.SITE_CONFIG.hosts_by_provider("docker")
                 if "test-" + h.id == target_id and h.install_placement_allowed and h.primary_address), None)
    if host is None:
        raise ConfigError("Managed Docker host unavailable")
    return host.to_legacy_docker_host()

def check_host(target_id):
    return run(host_for(target_id), "docker info --format '{{.ServerVersion}}' && docker compose version", timeout=15)

class RemoteRunner:
    def __init__(self, target_id, project_id):
        self.host = host_for(target_id)
        self.name = "pcc-" + project_id
        self.root = None

    def _compose(self, args):
        return run(self.host, "docker compose --project-name " + shlex.quote(self.name)
                   + " -f " + shlex.quote(self.root + "/compose.yaml") + " " + args, timeout=180)

    def stop(self, path):
        if self.root:
            self._compose("stop")
        return True

    def start(self, path):
        import yaml
        compose = yaml.safe_load((Path(path) / "compose.yaml").read_text())
        if not isinstance(compose, dict) or set(compose) - {"services", "networks"}:
            raise ConfigError("Only isolated stateless Compose projects supported")
        for service in compose["services"].values():
            if set(service) - {"image", "build", "restart", "networks", "command", "environment", "healthcheck"}:
                raise ConfigError("Unsupported QA service configuration")
            build = service.get("build")
            if build is not None and build not in (".", {"context": "."}):
                raise ConfigError("Only local build context supported")
        for network in compose.get("networks", {}).values():
            if network != {"internal": True}:
                raise ConfigError("Only internal networks supported")
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            for entry in Path(path).iterdir():
                archive.add(entry, arcname=entry.name)
        if self.root is None:
            self.root = run(self.host, "mktemp -d /tmp/pcc-qa.XXXXXXXX", timeout=15)
        import re
        if not re.fullmatch(r"/tmp/pcc-qa\.[A-Za-z0-9]{8}", self.root):
            raise ConfigError("Unexpected remote staging path")
        run(self.host, "base64 -d | tar -xz -C " + shlex.quote(self.root),
            input_text=base64.b64encode(buffer.getvalue()).decode(), timeout=60)
        self._compose("up -d --build --remove-orphans")
        return True

    def health(self, path):
        import time
        for _ in range(30):
            raw = self._compose("ps --all --format json")
            rows = json.loads(raw) if raw.startswith("[") else [json.loads(line) for line in raw.splitlines()]
            if rows and all(r.get("State") == "running" and r.get("Health", "") in ("", "healthy") for r in rows):
                return True
            time.sleep(1)
        return False
