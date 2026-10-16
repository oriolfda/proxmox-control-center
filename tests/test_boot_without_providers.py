import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class BootWithoutProvidersTests(unittest.TestCase):
    def test_app_main_imports_and_health_works_without_proxmox_env(self):
        with tempfile.TemporaryDirectory() as site_config_dir:
            env = os.environ.copy()
            for key in (
                "PVE_URL",
                "PVE_USER",
                "PVE_TOKEN_ID",
                "PVE_TOKEN_SECRET",
                "PCC_SITE_CONFIG_MODE",
            ):
                env.pop(key, None)

            env["PCC_ENV_FILE"] = "/tmp/proxmox-control-center-missing.env"
            env["PCC_STATIC_ROOT"] = str(ROOT / "static")
            env["PCC_SITE_CONFIG_DIR"] = site_config_dir
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["PYTHONPATH"] = str(ROOT)

            script = """
import asyncio
import json
import app.main as main

async def run():
    async with main.lifespan(main.app):
        health = await main.health()
    print(json.dumps({
        "configured": health["providers"]["proxmox"]["configured"],
        "status": health["providers"]["proxmox"]["status"],
        "app_status": health["status"],
        "site_config_status": health["site_config"]["status"],
        "site_config_hosts": health["site_config"]["hosts"],
    }, sort_keys=True))

asyncio.run(run())
"""

            result = subprocess.run(
                [sys.executable, "-c", script],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=20,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["app_status"], "ok")
            self.assertFalse(data["configured"])
            self.assertEqual(data["status"], "not_configured")
            self.assertEqual(data["site_config_status"], "fresh")
            self.assertEqual(data["site_config_hosts"], 0)

    def test_compose_has_no_mandatory_uriester_resource_mounts(self):
        compose = (ROOT / "compose.yml").read_text(encoding="utf-8")

        for forbidden in (
            "env_file:",
            "/root/.ssh/controlcenter_ed25519",
            "/root/.ssh/known_hosts",
            "/var/run/docker.sock",
            "/opt/infra/npm/data/database.sqlite",
            "/npm/database.sqlite",
            "uriester-control-center",
            "uriester-renderer",
        ):
            self.assertNotIn(forbidden, compose)

    def test_renderer_keeps_isolation_settings(self):
        compose = (ROOT / "compose.yml").read_text(encoding="utf-8")

        for required in (
            "read_only: true",
            "/tmp:size=64m,mode=1777",
            "cap_drop:",
            "- ALL",
            "no-new-privileges:true",
            "pids_limit: 128",
            "mem_limit: 256m",
            "network_mode: none",
            "./data/renderer-run:/run/renderer",
        ):
            self.assertIn(required, compose)

    def test_renderer_health_uses_runtime_socket_name(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        renderer = (ROOT / "renderer" / "Dockerfile").read_text(encoding="utf-8")

        socket_path = "/run/renderer/renderer.sock"
        self.assertIn(socket_path, main)
        self.assertIn(socket_path, renderer)
        self.assertNotIn('/run/renderer/render.sock"', main)

    def test_docker_compose_config_does_not_require_env_file(self):
        if not shutil.which("docker"):
            self.skipTest("docker CLI is not installed")

        result = subprocess.run(
            ["docker", "compose", "config"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("env_file", result.stdout)


if __name__ == "__main__":
    unittest.main()
