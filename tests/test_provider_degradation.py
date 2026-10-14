import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SECRET = "DO_NOT_LEAK_PROVIDER_DEGRADATION_SECRET"


class ProviderDegradationTests(unittest.TestCase):
    def _run_script(self, script, *, mode=None):
        with tempfile.TemporaryDirectory() as site_dir:
            with tempfile.TemporaryDirectory() as credential_dir:
                env = os.environ.copy()
                for key in (
                    "PVE_URL",
                    "PVE_USER",
                    "PVE_TOKEN_ID",
                    "PVE_TOKEN_SECRET",
                    "PCC_SITE_CONFIG_MODE",
                ):
                    env.pop(key, None)

                if mode:
                    env["PCC_SITE_CONFIG_MODE"] = mode

                env["PCC_SITE_CONFIG_DIR"] = site_dir
                env["PCC_CREDENTIAL_STORE_DIR"] = credential_dir
                env["PCC_STATIC_ROOT"] = str(ROOT / "static")
                env["PCC_ENV_FILE"] = "/tmp/proxmox-control-center-missing.env"
                env["PYTHONDONTWRITEBYTECODE"] = "1"
                env["PYTHONPATH"] = str(ROOT)

                return subprocess.run(
                    [sys.executable, "-c", script],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )

    def test_fresh_install_optional_provider_endpoints_do_not_500(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    endpoints = {
        "health": client.get("/api/health"),
        "apps": client.get("/api/apps"),
        "containers": client.get("/api/containers"),
        "proxy_hosts": client.get("/api/proxy-hosts"),
        "proxy_health": client.get("/api/proxy-health"),
        "storage": client.get("/api/storage"),
        "network": client.get("/api/network"),
        "catalog": client.get("/api/catalog/apps"),
    }

payload = {}
for name, response in endpoints.items():
    body = response.json()
    if not isinstance(body, dict):
        body = {"items": body}
    payload[name] = {
        "http": response.status_code,
        "ok": body.get("ok"),
        "status": body.get("status"),
        "providers": body.get("providers"),
        "features": body.get("features"),
    }

print(json.dumps(payload, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        for name, payload in data.items():
            self.assertLess(payload["http"], 500, name)

        self.assertEqual(
            data["health"]["providers"]["docker"]["status"],
            "not_configured",
        )
        self.assertEqual(data["proxy_hosts"]["status"], "not_configured")
        self.assertEqual(data["proxy_health"]["status"], "not_configured")
        self.assertEqual(data["storage"]["status"], "not_configured")
        self.assertEqual(data["network"]["status"], "not_configured")

    def test_proxmox_only_keeps_optional_features_degraded(self):
        script = f"""
import json
from fastapi.testclient import TestClient
import app.main as main

async def fake_validate(**payload):
    return {{
        "valid": payload.get("token_secret") == {SECRET!r},
        "status": "valid",
        "validated_at": 123,
    }}

async def fake_refresh():
    main.state["resources"] = []
    main.state["pve_last_refresh"] = 123
    main.state["pve_error"] = None

main.validate_proxmox_credentials = fake_validate
main.refresh_pve_resources = fake_refresh

with TestClient(main.app) as client:
    client.put(
        "/api/providers/proxmox/credential",
        json={{
            "url": "https://pve.example.test:8006",
            "user": "pcc@pve",
            "token_id": "setup",
            "token_secret": {SECRET!r},
        }},
    )
    status = client.get("/api/setup/status").json()
    health = client.get("/api/health").json()
    proxy = client.get("/api/proxy-hosts").json()
    network = client.get("/api/network").json()

print(json.dumps({{
    "status": status,
    "health": health,
    "proxy": proxy,
    "network": network,
}}, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertEqual(data["status"]["status"], "complete")
        self.assertFalse(data["status"]["setup_required"])
        self.assertEqual(
            data["health"]["providers"]["proxmox"]["status"],
            "available",
        )
        self.assertEqual(
            data["health"]["providers"]["docker"]["status"],
            "not_configured",
        )
        self.assertEqual(data["proxy"]["status"], "not_configured")
        self.assertEqual(data["network"]["status"], "not_configured")

    def test_proxmox_unavailable_does_not_reopen_fresh_setup(self):
        script = f"""
import json
from fastapi.testclient import TestClient
import app.main as main

async def fake_validate(**payload):
    return {{
        "valid": payload.get("token_secret") == {SECRET!r},
        "status": "valid",
        "validated_at": 123,
    }}

main.validate_proxmox_credentials = fake_validate

with TestClient(main.app) as client:
    client.put(
        "/api/providers/proxmox/credential",
        json={{
            "url": "https://pve.example.test:8006",
            "user": "pcc@pve",
            "token_id": "setup",
            "token_secret": {SECRET!r},
        }},
    )
    main.state["pve_error"] = "mock unavailable"
    setup = client.get("/api/setup/status").json()
    health = client.get("/api/health").json()

print(json.dumps({{
    "setup": setup,
    "proxmox": health["providers"]["proxmox"],
}}, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertEqual(data["setup"]["status"], "complete")
        self.assertFalse(data["setup"]["setup_required"])
        self.assertEqual(data["setup"]["reason"], "proxmox_unavailable")
        self.assertEqual(data["proxmox"]["status"], "unavailable")

    def test_persistent_fresh_mode_does_not_inject_uriester_topology(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    health = client.get("/api/health").json()
    apps = client.get("/api/apps").json()

print(json.dumps({
    "health": health,
    "apps": apps,
    "site_config": main.site_config_store.SITE_CONFIG.to_dict(),
}, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        output = result.stdout
        for forbidden in (
            "CT110",
            "CT111",
            "CT112",
            "CT113",
            "192.168.0.",
            "/mnt/nvme",
            "/opt/webapps",
        ):
            self.assertNotIn(forbidden, output)

        data = json.loads(output)
        self.assertEqual(data["health"]["site_config"]["hosts"], 0)
        self.assertEqual(data["apps"]["hosts"], {})

    def test_uriester_bootstrap_preserves_explicit_compatibility(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    health = client.get("/api/health").json()

print(json.dumps({
    "site_config": health["site_config"],
    "docker": health["providers"]["docker"],
}, sort_keys=True))
"""
        result = self._run_script(
            script,
            mode="uriester-bootstrap",
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["site_config"]["status"], "compatibility_bootstrap")
        self.assertEqual(data["site_config"]["hosts"], 4)
        self.assertEqual(data["docker"]["hosts"], 4)

    def test_invalid_site_config_recovery_still_keeps_optional_endpoints_safe(self):
        script = """
import json
import os
from fastapi.testclient import TestClient

os.makedirs(os.environ["PCC_SITE_CONFIG_DIR"], exist_ok=True)
with open(
    os.path.join(os.environ["PCC_SITE_CONFIG_DIR"], "site-config.json"),
    "w",
    encoding="utf-8",
) as handle:
    handle.write('{"schema_version":')

import app.main as main

with TestClient(main.app) as client:
    payload = {
        "setup": client.get("/api/setup/status"),
        "proxy": client.get("/api/proxy-hosts"),
        "network": client.get("/api/network"),
        "storage": client.get("/api/storage"),
    }

print(json.dumps({
    name: {
        "http": response.status_code,
        "body": response.json(),
    }
    for name, response in payload.items()
}, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["setup"]["body"]["status"], "recovery_required")
        for name, payload in data.items():
            self.assertLess(payload["http"], 500, name)

    def test_frontend_has_single_degraded_state_pattern_and_no_dialogs(self):
        js = (ROOT / "static/js/control-center.js").read_text(
            encoding="utf-8",
        )
        css = (ROOT / "static/css/control-center.css").read_text(
            encoding="utf-8",
        )

        self.assertIn("function featureState", js)
        self.assertIn("function statusMessage", js)
        self.assertIn("Proxy / Dominis no està disponible", js)
        self.assertIn("Discos no disponible", js)
        self.assertIn("Xarxa no disponible", js)
        self.assertIn(".feature-state", css)

        for forbidden in ("alert(", "confirm(", "prompt("):
            self.assertNotIn(forbidden, js)


if __name__ == "__main__":
    unittest.main()
