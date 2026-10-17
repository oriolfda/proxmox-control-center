from app.managed_host_runtime import (
    RUNTIME_ASSETS,
    parse_runtime_health,
    runtime_asset_hashes,
    runtime_reconcile_command,
    runtime_revision,
)


def test_runtime_health_accepts_exact_assets():
    hashes = runtime_asset_hashes()
    output = "\n".join(f"asset|{path}|{digest}" for path, digest in hashes.items())
    health = parse_runtime_health(output)
    assert health["current"] is True
    assert health["status"] == "current"
    assert health["revision"] == runtime_revision()


def test_runtime_health_detects_old_asset():
    hashes = runtime_asset_hashes()
    path = next(iter(hashes))
    output = "\n".join(
        f"asset|{item}|{'0' * 64 if item == path else digest}"
        for item, digest in hashes.items()
    )
    health = parse_runtime_health(output)
    assert health["current"] is False
    assert path in health["mismatches"]


def test_reconcile_command_is_pve_scoped_and_preserves_host_runtime():
    command = runtime_reconcile_command(112)
    assert command.startswith("pct exec 112 -- sh -s")
    assert "docker compose down" not in command
    assert "apt-get" not in command
    assert "rm -rf" not in command
    for _name, target in RUNTIME_ASSETS:
        assert target in command
