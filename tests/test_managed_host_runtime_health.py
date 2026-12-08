import subprocess
import unittest
from unittest.mock import patch
from app import managed_host_ssh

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


class TestManagedHostSshDiagnostics(unittest.TestCase):
    def test_transport_failures_are_distinguished(self):
        for detail, expected in (
            ("ssh: connect to host example port 2222: Connection refused", "SSH connection unavailable"),
            ("ssh: connect to host example port 2222: Connection timed out", "SSH connection unavailable"),
            ("Host key verification failed.", "SSH host key changed or not trusted"),
            ("WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!", "SSH host key changed or not trusted"),
            ("user@example: Permission denied (publickey).", "SSH authentication rejected"),
        ):
            with self.subTest(detail=detail):
                result = subprocess.CompletedProcess([], 255, "", detail)
                with patch.object(managed_host_ssh.subprocess, "run", return_value=result) as mocked:
                    with self.assertRaisesRegex(managed_host_ssh.ManagedHostSshError, expected):
                        managed_host_ssh.run_with_private_key("example", "user", "fake", "fake", "true", port=2222)
                    command = mocked.call_args.args[0]
                    self.assertIn("StrictHostKeyChecking=yes", command)
                    self.assertIn("2222", command)

    def test_keyscan_empty_and_timeout(self):
        with patch.object(managed_host_ssh.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "")):
            with self.assertRaisesRegex(managed_host_ssh.ManagedHostSshError, "No s'ha pogut obtenir la host key SSH"):
                managed_host_ssh.scan_host_key("example", port=2222)
        with patch.object(managed_host_ssh.subprocess, "run", side_effect=subprocess.TimeoutExpired("ssh-keyscan", 10)):
            with self.assertRaisesRegex(managed_host_ssh.ManagedHostSshError, "SSH connection unavailable"):
                managed_host_ssh.scan_host_key("example")

    def test_fingerprint_mismatch_stops_before_authentication(self):
        with patch.object(managed_host_ssh, "scan_host_key", return_value={"fingerprints": ["SHA256:new"], "records": "fake"}):
            with patch.object(managed_host_ssh.subprocess, "run") as mocked:
                with self.assertRaisesRegex(managed_host_ssh.ManagedHostSshError, "SSH host key changed or not trusted"):
                    managed_host_ssh.run_with_password("example", "root", "fake", "true", expected_fingerprint="SHA256:old")
                mocked.assert_not_called()

    def test_remote_command_failure_is_not_transport_failure(self):
        result = subprocess.CompletedProcess([], 1, "", "Permission denied")
        with patch.object(managed_host_ssh.subprocess, "run", return_value=result):
            with self.assertRaisesRegex(managed_host_ssh.ManagedHostSshError, "exit 1"):
                managed_host_ssh.run_with_private_key("example", "user", "fake", "fake", "true")
