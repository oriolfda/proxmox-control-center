"""Read-only preflight for a proposed native Default registration.

Does not create credentials, certificates, registry entries or services.
Never returns secret values.
"""
import json
import argparse
from pathlib import Path
import ssl

from app.orchestration.registry import parse_registry, OrchestratorRegistryError
from app.credential_store import credential_exists
from app.orchestration.runtime_config import load_configuration


def inspect_default_preflight(data_root, *, ca_file=None):
    root = Path(data_root)
    config = root / "orchestration/default-config.json"
    token = root / "orchestration/default-token"
    cert = root / "orchestration/tls/server.crt"
    key = root / "orchestration/tls/server.key"
    registry = root / "orchestrators/registry.json"
    result = {
        "ready": False,
        "configuration_present": config.is_file(),
        "token_present": token.is_file(),
        "certificate_present": cert.is_file(),
        "private_key_present": key.is_file(),
        "ca_trusted": False,
        "registered": False,
        "credential_configured": False,
        "checks": [],
    }
    checks = result["checks"]
    try:
        settings, _, _ = load_configuration(config, token)
        if settings.orchestrator_id != "default":
            checks.append("Unexpected orchestrator identity")
    except (OSError, ValueError, UnicodeError):
        checks.append("Default configuration or token missing or invalid")
    if token.is_file() and (token.is_symlink() or token.stat().st_mode & 0o077):
        checks.append("Token file permissions are not restrictive")
    if key.is_file() and (key.is_symlink() or key.stat().st_mode & 0o077):
        checks.append("TLS private key permissions are not restrictive")
    try:
        ssl.create_default_context(cafile=str(ca_file) if ca_file else None)
        result["ca_trusted"] = bool(ca_file and Path(ca_file).is_file())
    except (OSError, ssl.SSLError, ValueError):
        checks.append("CA bundle cannot be loaded")
    try:
        parsed = parse_registry(json.loads(registry.read_text(encoding="utf-8")))
        result["registered"] = any(
            item.id == "default" and item.enabled and
            item.endpoint == "https://default-orchestrator:8789" and
            item.credential_ref == "credential:orchestrator/default"
            for item in parsed.entries
        )
    except (OSError, ValueError, OrchestratorRegistryError):
        checks.append("Native registry missing or invalid")
    result["credential_configured"] = credential_exists(
        "credential:orchestrator/default", root=str(root / "secrets")
    )
    result["ready"] = all([
        result["configuration_present"], result["token_present"],
        result["certificate_present"], result["private_key_present"],
        result["ca_trusted"], result["registered"],
        result["credential_configured"], not checks,
    ])
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only native Default preflight")
    parser.add_argument("--data-root", default="/app/data")
    parser.add_argument("--ca-file", default=None)
    args = parser.parse_args(argv)
    result = inspect_default_preflight(args.data_root, ca_file=args.ca_file)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
