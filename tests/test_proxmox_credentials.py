import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SECRET = "DO_NOT_LEAK_PROXMOX_TOKEN_SECRET"
ROTATED_SECRET = "DO_NOT_LEAK_ROTATED_PROXMOX_TOKEN_SECRET"


class ProxmoxCredentialApiTests(unittest.TestCase):
    def _run_script(self, script):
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

    def test_valid_proxmox_credential_persists_without_secret_exposure(self):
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
    payload = {{
        "url": "https://pve.example.test:8006",
        "user": "pcc@pve",
        "token_id": "setup",
        "token_secret": {SECRET!r},
        "verify_tls": True,
    }}
    put_response = client.put(
        "/api/providers/proxmox/credential",
        json=payload,
    ).json()
    get_response = client.get(
        "/api/providers/proxmox/credential"
    ).json()
    health = client.get("/api/health").json()

print(json.dumps({{
    "put": put_response,
    "get": get_response,
    "health": health,
    "site_config": main.site_config_store.SITE_CONFIG.to_dict(),
}}, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        output = result.stdout
        self.assertNotIn(SECRET, output)

        data = json.loads(output)
        self.assertTrue(data["put"]["ok"])
        self.assertTrue(data["put"]["active"])
        self.assertEqual(
            data["site_config"]["providers"]["proxmox"][
                "credential_ref"
            ],
            "credential:proxmox/api-token",
        )
        self.assertNotIn(SECRET, json.dumps(data["site_config"]))
        self.assertTrue(data["health"]["providers"]["proxmox"]["configured"])

    def test_invalid_proxmox_credential_is_not_activated(self):
        script = f"""
import json
from fastapi.testclient import TestClient
import app.main as main

async def fake_validate(**payload):
    return {{
        "valid": False,
        "status": "invalid",
        "error": "mock invalid",
    }}

main.validate_proxmox_credentials = fake_validate

with TestClient(main.app) as client:
    response = client.put(
        "/api/providers/proxmox/credential",
        json={{
            "url": "https://pve.example.test:8006",
            "user": "pcc@pve",
            "token_id": "setup",
            "token_secret": {SECRET!r},
        }},
    ).json()
    health = client.get("/api/health").json()

print(json.dumps({{
    "response": response,
    "health": health,
    "site_config": main.site_config_store.SITE_CONFIG.to_dict(),
}}, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertFalse(data["response"]["ok"])
        self.assertFalse(data["response"]["active"])
        self.assertEqual(data["site_config"]["providers"], {})
        self.assertFalse(data["health"]["providers"]["proxmox"]["configured"])

    def test_rotation_save_failure_preserves_active_credential_and_config(self):
        script = f"""
import json
from fastapi.testclient import TestClient
import app.main as main
from app.credential_store import load_credential_secret
from app.proxmox_provider import PROXMOX_CREDENTIAL_REF

async def fake_validate(**payload):
    return {{
        "valid": payload.get("token_secret") in (
            {SECRET!r},
            {ROTATED_SECRET!r},
        ),
        "status": "valid",
        "validated_at": 123,
    }}

main.validate_proxmox_credentials = fake_validate

with TestClient(main.app) as client:
    initial = client.put(
        "/api/providers/proxmox/credential",
        json={{
            "url": "https://old-pve.example.test:8006",
            "user": "old@pve",
            "token_id": "old-token",
            "token_secret": {SECRET!r},
        }},
    ).json()

    def fail_save(config, *args, **kwargs):
        raise RuntimeError("mock save failure")

    main.site_config_store.save_site_config = fail_save
    rotated = client.put(
        "/api/providers/proxmox/credential",
        json={{
            "url": "https://new-pve.example.test:8006",
            "user": "new@pve",
            "token_id": "new-token",
            "token_secret": {ROTATED_SECRET!r},
        }},
    ).json()

secret = load_credential_secret(PROXMOX_CREDENTIAL_REF)["token_secret"]
config = main.site_config_store.SITE_CONFIG.provider_config("proxmox")
print(json.dumps({{
    "initial_ok": initial["ok"],
    "rotated": rotated,
    "secret_is_old": secret == {SECRET!r},
    "secret_is_new": secret == {ROTATED_SECRET!r},
    "config": config,
}}, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SECRET, result.stdout)
        self.assertNotIn(ROTATED_SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertTrue(data["initial_ok"])
        self.assertFalse(data["rotated"]["ok"])
        self.assertFalse(data["rotated"]["active"])
        self.assertTrue(data["secret_is_old"])
        self.assertFalse(data["secret_is_new"])
        self.assertEqual(data["config"]["url"], "https://old-pve.example.test:8006")
        self.assertEqual(data["config"]["user"], "old@pve")
        self.assertEqual(data["config"]["token_id"], "old-token")

    def test_first_configuration_save_failure_leaves_provider_inactive(self):
        script = f"""
import json
from fastapi.testclient import TestClient
import app.main as main
from app.credential_store import credential_exists
from app.proxmox_provider import PROXMOX_CREDENTIAL_REF

async def fake_validate(**payload):
    return {{
        "valid": payload.get("token_secret") == {SECRET!r},
        "status": "valid",
        "validated_at": 123,
    }}

def fail_save(config, *args, **kwargs):
    raise RuntimeError("mock save failure")

main.validate_proxmox_credentials = fake_validate
main.site_config_store.save_site_config = fail_save

with TestClient(main.app) as client:
    response = client.put(
        "/api/providers/proxmox/credential",
        json={{
            "url": "https://pve.example.test:8006",
            "user": "pcc@pve",
            "token_id": "setup",
            "token_secret": {SECRET!r},
        }},
    ).json()
    health = client.get("/api/health").json()

print(json.dumps({{
    "response": response,
    "credential_exists": credential_exists(PROXMOX_CREDENTIAL_REF),
    "providers": main.site_config_store.SITE_CONFIG.to_dict()["providers"],
    "configured": health["providers"]["proxmox"]["configured"],
}}, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertFalse(data["response"]["ok"])
        self.assertFalse(data["response"]["active"])
        self.assertFalse(data["credential_exists"])
        self.assertEqual(data["providers"], {})
        self.assertFalse(data["configured"])

    def test_invalid_rotation_preserves_active_credential(self):
        script = f"""
import json
from fastapi.testclient import TestClient
import app.main as main
from app.credential_store import load_credential_secret
from app.proxmox_provider import PROXMOX_CREDENTIAL_REF

async def valid_initial(**payload):
    return {{
        "valid": payload.get("token_secret") == {SECRET!r},
        "status": "valid",
        "validated_at": 123,
    }}

main.validate_proxmox_credentials = valid_initial

with TestClient(main.app) as client:
    initial = client.put(
        "/api/providers/proxmox/credential",
        json={{
            "url": "https://old-pve.example.test:8006",
            "user": "old@pve",
            "token_id": "old-token",
            "token_secret": {SECRET!r},
        }},
    ).json()

    async def invalid_rotation(**payload):
        return {{
            "valid": False,
            "status": "invalid",
            "error": "mock invalid",
        }}

    main.validate_proxmox_credentials = invalid_rotation
    rotated = client.put(
        "/api/providers/proxmox/credential",
        json={{
            "url": "https://new-pve.example.test:8006",
            "user": "new@pve",
            "token_id": "new-token",
            "token_secret": {ROTATED_SECRET!r},
        }},
    ).json()

secret = load_credential_secret(PROXMOX_CREDENTIAL_REF)["token_secret"]
config = main.site_config_store.SITE_CONFIG.provider_config("proxmox")
print(json.dumps({{
    "initial_ok": initial["ok"],
    "rotated": rotated,
    "secret_is_old": secret == {SECRET!r},
    "secret_is_new": secret == {ROTATED_SECRET!r},
    "config": config,
}}, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SECRET, result.stdout)
        self.assertNotIn(ROTATED_SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertTrue(data["initial_ok"])
        self.assertFalse(data["rotated"]["ok"])
        self.assertFalse(data["rotated"]["active"])
        self.assertTrue(data["secret_is_old"])
        self.assertFalse(data["secret_is_new"])
        self.assertEqual(data["config"]["url"], "https://old-pve.example.test:8006")
        self.assertEqual(data["config"]["user"], "old@pve")
        self.assertEqual(data["config"]["token_id"], "old-token")

    def test_env_compatibility_works_without_persisting_secret(self):
        with tempfile.TemporaryDirectory() as site_dir:
            with tempfile.TemporaryDirectory() as credential_dir:
                env = os.environ.copy()
                env["PCC_SITE_CONFIG_DIR"] = site_dir
                env["PCC_CREDENTIAL_STORE_DIR"] = credential_dir
                env["PCC_STATIC_ROOT"] = str(ROOT / "static")
                env["PYTHONDONTWRITEBYTECODE"] = "1"
                env["PYTHONPATH"] = str(ROOT)
                env["PVE_URL"] = "https://pve-env.example.test:8006"
                env["PVE_USER"] = "env@pve"
                env["PVE_TOKEN_ID"] = "env-token"
                env["PVE_TOKEN_SECRET"] = SECRET

                script = """
import json
from fastapi.testclient import TestClient
import app.main as main
with TestClient(main.app) as client:
    health = client.get('/api/health').json()
print(json.dumps({
    'health': health,
    'site_config': main.site_config_store.SITE_CONFIG.to_dict(),
}, sort_keys=True))
"""
                result = subprocess.run(
                    [sys.executable, "-c", script],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertTrue(data["health"]["providers"]["proxmox"]["configured"])
        self.assertEqual(
            data["health"]["providers"]["proxmox"]["source"],
            "env",
        )
        self.assertEqual(data["site_config"]["providers"], {})


if __name__ == "__main__":
    unittest.main()
