import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SECRET = "DO_NOT_LEAK_ONBOARDING_TOKEN_SECRET"


class InitialOnboardingTests(unittest.TestCase):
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

    def test_fresh_site_requires_setup(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    status = client.get("/api/setup/status").json()

print(json.dumps(status, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["status"], "setup_required")
        self.assertEqual(data["reason"], "fresh_site")
        self.assertTrue(data["setup_required"])

    def test_proxmox_configured_completes_setup(self):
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
    status = client.get("/api/setup/status").json()

print(json.dumps(status, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertEqual(data["status"], "complete")
        self.assertFalse(data["setup_required"])
        self.assertTrue(data["providers"]["proxmox"]["configured"])

    def test_missing_credential_ref_requires_setup(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

updated = main.site_config_store.SITE_CONFIG.with_provider_config(
    "proxmox",
    {
        "url": "https://pve.example.test:8006",
        "user": "pcc@pve",
        "token_id": "setup",
        "credential_ref": "credential:proxmox/api-token",
    },
)
path = main.site_config_store.save_site_config(updated)
main.site_config_store.activate_site_config(updated, path=path)

with TestClient(main.app) as client:
    status = client.get("/api/setup/status").json()

print(json.dumps(status, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["status"], "setup_required")
        self.assertEqual(data["reason"], "proxmox_credential_missing")

    def test_provider_unavailable_is_distinguished(self):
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
    status = client.get("/api/setup/status").json()

print(json.dumps(status, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertEqual(data["status"], "complete")
        self.assertFalse(data["setup_required"])
        self.assertEqual(data["reason"], "proxmox_unavailable")

    def test_invalid_site_config_requires_recovery(self):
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
    status = client.get("/api/setup/status").json()

print(json.dumps(status, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["status"], "recovery_required")
        self.assertEqual(data["reason"], "invalid_site_config")

    def test_unsupported_schema_requires_recovery(self):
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
    json.dump({
        "schema_version": 999,
        "site_id": "future",
        "providers": {},
        "hosts": [],
    }, handle)

import app.main as main

with TestClient(main.app) as client:
    status = client.get("/api/setup/status").json()

print(json.dumps(status, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["status"], "recovery_required")
        self.assertEqual(data["reason"], "unsupported_site_config_schema")

    def test_validate_does_not_persist_or_complete_setup(self):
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

main.validate_proxmox_credentials = fake_validate

with TestClient(main.app) as client:
    validation = client.post(
        "/api/providers/proxmox/credential/validate",
        json={{
            "url": "https://pve.example.test:8006",
            "user": "pcc@pve",
            "token_id": "setup",
            "token_secret": {SECRET!r},
        }},
    ).json()
    status = client.get("/api/setup/status").json()

print(json.dumps({{
    "validation": validation,
    "status": status,
    "credential_exists": credential_exists(PROXMOX_CREDENTIAL_REF),
    "providers": main.site_config_store.SITE_CONFIG.to_dict()["providers"],
}}, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertTrue(data["validation"]["valid"])
        self.assertFalse(data["credential_exists"])
        self.assertEqual(data["providers"], {})
        self.assertEqual(data["status"]["status"], "setup_required")

    def test_valid_put_completes_setup_and_invalid_put_does_not(self):
        script = f"""
import json
from fastapi.testclient import TestClient
import app.main as main

async def fake_validate(**payload):
    return {{
        "valid": payload.get("token_secret") == {SECRET!r},
        "status": "valid" if payload.get("token_secret") == {SECRET!r} else "invalid",
        "error_code": "authentication_failed",
        "error": "mock invalid",
        "validated_at": 123,
    }}

main.validate_proxmox_credentials = fake_validate

with TestClient(main.app) as client:
    invalid = client.put(
        "/api/providers/proxmox/credential",
        json={{
            "url": "https://pve.example.test:8006",
            "user": "pcc@pve",
            "token_id": "setup",
            "token_secret": "wrong",
        }},
    ).json()
    after_invalid = client.get("/api/setup/status").json()
    valid = client.put(
        "/api/providers/proxmox/credential",
        json={{
            "url": "https://pve.example.test:8006",
            "user": "pcc@pve",
            "token_id": "setup",
            "token_secret": {SECRET!r},
        }},
    ).json()
    after_valid = client.get("/api/setup/status").json()

print(json.dumps({{
    "invalid": invalid,
    "after_invalid": after_invalid,
    "valid": valid,
    "after_valid": after_valid,
}}, sort_keys=True))
"""
        result = self._run_script(script)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertFalse(data["invalid"]["active"])
        self.assertEqual(data["after_invalid"]["status"], "setup_required")
        self.assertTrue(data["valid"]["active"])
        self.assertEqual(data["after_valid"]["status"], "complete")


class OnboardingStaticFrontendTests(unittest.TestCase):
    def test_frontend_contains_onboarding_flow_and_no_browser_prompts(self):
        js = (ROOT / "static/js/control-center.js").read_text(
            encoding="utf-8"
        )

        self.assertIn("/api/setup/status", js)
        self.assertIn("renderOnboarding", js)
        self.assertIn("validateOnboardingProxmox", js)
        self.assertIn("saveOnboardingProxmox", js)
        self.assertIn("invalidateOnboardingValidation", js)
        self.assertIn("clearOnboardingSecret", js)
        self.assertIn('type="password"', js)
        self.assertIn("autocomplete=\"new-password\"", js)

        for forbidden in ("alert(", "window.confirm(", "prompt("):
            self.assertNotIn(forbidden, js)

        # UI host-filter preferences may persist locally; onboarding secrets may not.
        onboarding = js[js.index("function onboardingPayload()"):]
        for forbidden in ("localStorage", "sessionStorage"):
            self.assertNotIn(forbidden, onboarding)

    def test_onboarding_field_change_invalidates_validation(self):
        js = (ROOT / "static/js/control-center.js").read_text(
            encoding="utf-8"
        )

        self.assertIn(
            'input.addEventListener("input",invalidateOnboardingValidation)',
            js,
        )
        self.assertIn(
            'input.addEventListener("change",invalidateOnboardingValidation)',
            js,
        )
        self.assertIn(
            "onboardingValidatedNonce!==onboardingValidationNonce",
            js,
        )


if __name__ == "__main__":
    unittest.main()
