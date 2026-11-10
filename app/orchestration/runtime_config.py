"""Configuration and opt-in entrypoint for the PCC native read-only runtime.

No URIester hostnames, SSH actions, or legacy O01 paths. Does not start on import.
The caller provides an operator-owned JSON configuration and a separate token file.
"""
import argparse
import json
from pathlib import Path
import re
from types import SimpleNamespace

from app.orchestration.contracts import parse_binding, ContractError
from app.orchestration.runtime import make_app, serve_loopback, serve_https

_ID = re.compile(r"^[a-z][a-z0-9-]{0,62}$")


def load_configuration(config_path, token_path):
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    if not isinstance(config, dict) or set(config) != {"schema_version", "orchestrator_id", "targets", "projects"}:
        raise ValueError("Invalid orchestrator configuration")
    if type(config["schema_version"]) is not int or config["schema_version"] != 1:
        raise ValueError("Unsupported schema version")
    oid = config["orchestrator_id"]
    if not isinstance(oid, str) or not _ID.fullmatch(oid):
        raise ValueError("Invalid orchestrator identity")
    targets = config["targets"]
    if not isinstance(targets, list) or len(targets) > 100:
        raise ValueError("Invalid targets")
    seen = set()
    parsed_targets = []
    for target in targets:
        if not isinstance(target, dict) or set(target) != {"id", "actions"}:
            raise ValueError("Invalid target")
        tid, actions = target["id"], target["actions"]
        if not isinstance(tid, str) or not _ID.fullmatch(tid) or tid in seen:
            raise ValueError("Invalid target identity")
        if not isinstance(actions, list) or not actions or any(a not in ("prepare", "deploy", "approve") for a in actions) or len(actions) != len(set(actions)):
            raise ValueError("Invalid target actions")
        seen.add(tid)
        parsed_targets.append(SimpleNamespace(id=tid, actions=frozenset(actions)))
    projects = config["projects"]
    if not isinstance(projects, list) or len(projects) > 1000:
        raise ValueError("Invalid projects")
    settings = SimpleNamespace(orchestrator_id=oid, targets=parsed_targets)
    bindings = []
    seen_bindings = set()
    for raw in projects:
        try:
            binding = parse_binding(raw, settings)
        except ContractError as exc:
            raise ValueError("Invalid project binding") from exc
        key = (binding.project_id, binding.environment_id)
        if key in seen_bindings:
            raise ValueError("Duplicate project binding")
        seen_bindings.add(key)
        bindings.append(raw)
    secret_path = Path(token_path)
    if secret_path.is_symlink() or secret_path.stat().st_mode & 0o077:
        raise ValueError("Token file permissions must be 0600 or stricter")
    token = secret_path.read_text(encoding="utf-8").strip()
    if len(token) < 32 or len(token) > 4096 or not token.isascii() or any(c in token for c in "\r\n"):
        raise ValueError("Invalid token")
    return settings, {"schema_version": 1, "bindings": bindings}, token


def main(argv=None):
    parser = argparse.ArgumentParser(description="PCC native orchestrator read-only API (loopback only)")
    parser.add_argument("--config", required=True)
    parser.add_argument("--token-file", required=True)
    parser.add_argument("--port", type=int, default=8789)
    parser.add_argument("--tls-host", help="Explicit TLS bind address; omit for local-only HTTP")
    parser.add_argument("--tls-cert", help="PEM certificate with trusted hostname")
    parser.add_argument("--tls-key", help="PEM private key")
    parser.add_argument("--check-config", action="store_true", help="Validate config without opening a listener")
    args = parser.parse_args(argv)
    settings, inventory, token = load_configuration(args.config, args.token_file)
    app = make_app(settings, inventory, token)
    if args.check_config:
        print("Default orchestrator configuration valid (listener not started)")
        return
    tls_options = (args.tls_host, args.tls_cert, args.tls_key)
    if any(value is not None for value in tls_options):
        if not all(tls_options):
            parser.error("--tls-host, --tls-cert and --tls-key must be supplied together")
        serve_https(app, args.tls_host, args.port, args.tls_cert, args.tls_key)
    else:
        serve_loopback(app, args.port)


if __name__ == "__main__":
    main()
