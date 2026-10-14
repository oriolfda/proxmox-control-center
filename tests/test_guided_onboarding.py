import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TOKEN_SECRET = "DO_NOT_LEAK_GUIDED_ONBOARDING_TOKEN"
ADMIN_PASSWORD = "DO_NOT_PERSIST_ADMIN_PASSWORD"


class GuidedOnboardingTests(unittest.TestCase):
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
                env["PCC_OVERVIEW_CONFIG_DIR"] = site_dir
                env["PCC_FEATURE_CONFIG_DIR"] = site_dir
                env["PCC_CREDENTIAL_STORE_DIR"] = credential_dir
                env["PCC_STATIC_ROOT"] = str(ROOT / "static")
                env["PCC_ENV_FILE"] = "/tmp/proxmox-control-center-missing.env"
                env["PYTHONDONTWRITEBYTECODE"] = "1"
                env["PYTHONPATH"] = str(ROOT)
                env["TEST_SITE_DIR"] = site_dir
                env["TEST_CREDENTIAL_DIR"] = credential_dir
                return subprocess.run(
                    [sys.executable, "-c", script],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )

    def test_fresh_overview_guidance_is_state_derived(self):
        result = self._run_script("""
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    overview = client.get('/api/overview').json()
print(json.dumps(overview['onboarding'], sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        journey = json.loads(result.stdout)
        self.assertEqual(journey["status"], "setup_required")
        self.assertTrue(journey["prominent"])
        items = {item["id"]: item for item in journey["items"]}
        self.assertEqual(items["proxmox"]["state"], "setup_required")
        self.assertTrue(items["containers"]["required"])
        self.assertTrue(items["apps"]["optional"])
        self.assertEqual(items["apps"]["action"], "managed_app_host")
        self.assertFalse(items["apps"]["action_available"])

    def test_manual_full_token_identity_is_split_and_refreshes_resources(self):
        script = f"""
import json
from fastapi.testclient import TestClient
import app.main as main

async def fake_validate(**payload):
    return {{'valid': payload.get('token_secret') == {TOKEN_SECRET!r}, 'status': 'valid', 'validated_at': 123}}

async def fake_refresh():
    main.state['resources'] = [
        {{'id': f'lxc/{{i}}', 'vmid': i, 'type': 'lxc', 'status': 'running', 'mem': 0, 'maxmem': 0}}
        for i in range(8)
    ]
    main.state['pve_last_refresh'] = 123
    main.state['pve_error'] = None

main.validate_proxmox_credentials = fake_validate
main.refresh_pve_resources = fake_refresh
with TestClient(main.app) as client:
    response = client.put('/api/providers/proxmox/credential', json={{
        'url': 'https://pve.example.test:8006',
        'user': '',
        'token_id': 'controlcenter@pve!pcc-token',
        'token_secret': {TOKEN_SECRET!r},
        'verify_tls': False,
    }}).json()
    overview = client.get('/api/overview').json()
print(json.dumps({{'response': response, 'overview': overview}}, sort_keys=True))
"""
        result = self._run_script(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(TOKEN_SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertEqual(data["response"]["config"]["user"], "controlcenter@pve")
        self.assertEqual(data["response"]["config"]["token_id"], "pcc-token")
        self.assertEqual(data["overview"]["metrics"]["containers"]["resources"], 8)
        items = {
            item["id"]: item
            for item in data["overview"]["onboarding"]["items"]
        }
        self.assertEqual(items["containers"]["summary"], "Ready · 8 recursos")
        self.assertFalse(data["overview"]["onboarding"]["prominent"])

    def test_automatic_bootstrap_never_persists_admin_password(self):
        script = f"""
import json
import os
from fastapi.testclient import TestClient
import app.main as main
from app.proxmox_bootstrap import BootstrapResult

async def fake_bootstrap(**payload):
    assert payload['admin_password'] == {ADMIN_PASSWORD!r}
    return BootstrapResult(
        url=payload['url'], user='controlcenter@pve', token_id='pcc-token',
        token_secret={TOKEN_SECRET!r}, verify_tls=payload['verify_tls'], validated_at=123,
    )

async def fake_refresh():
    main.state['resources'] = []
    main.state['pve_last_refresh'] = 123
    main.state['pve_error'] = None

main.bootstrap_proxmox_identity = fake_bootstrap
main.refresh_pve_resources = fake_refresh
with TestClient(main.app) as client:
    response = client.post('/api/providers/proxmox/bootstrap', json={{
        'url': 'https://pve.example.test:8006',
        'admin_user': 'root@pam',
        'admin_password': {ADMIN_PASSWORD!r},
        'verify_tls': False,
    }}).json()

persisted = ''
for root in (os.environ['TEST_SITE_DIR'], os.environ['TEST_CREDENTIAL_DIR']):
    for base, _, names in os.walk(root):
        for name in names:
            with open(os.path.join(base, name), 'r', encoding='utf-8') as handle:
                persisted += handle.read()
print(json.dumps({{
    'response': response,
    'admin_persisted': {ADMIN_PASSWORD!r} in persisted,
    'token_persisted': {TOKEN_SECRET!r} in persisted,
}}, sort_keys=True))
"""
        result = self._run_script(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(ADMIN_PASSWORD, result.stdout)
        self.assertNotIn(TOKEN_SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertTrue(data["response"]["ok"])
        self.assertFalse(data["admin_persisted"])
        self.assertTrue(data["token_persisted"])

    def test_static_ui_exposes_both_paths_and_contextual_apps_cta(self):
        js = (ROOT / "static/js/control-center.js").read_text(encoding="utf-8")
        self.assertIn("Configuració automàtica", js)
        self.assertIn("Configuració manual", js)
        self.assertIn("només en memòria", js)
        self.assertIn("controlcenter@pve!pcc-token", js)
        self.assertIn("només es mostra una vegada", js)
        self.assertIn("self-signed", js)
        self.assertIn("function managedAppHostSetupHtml", js)
        self.assertIn("Preparar Apps →", js)
        self.assertNotIn("Sense hosts Docker", js)

    def test_skipping_optional_guidance_does_not_disable_feature(self):
        result = self._run_script("""
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    changed = client.put('/api/features/apps/guidance', json={'skipped': True}).json()
    reloaded = main.feature_config_store.load_feature_config(
        root=main.feature_config_store.FEATURE_CONFIG_LOAD_RESULT.path.rsplit('/', 1)[0],
        create=False,
    ).config
print(json.dumps({
    'changed': changed['feature'],
    'enabled': reloaded.enabled('apps'),
    'skipped': reloaded.features['apps'].setup_skipped,
}, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["changed"]["enabled"])
        self.assertTrue(data["changed"]["guidance_skipped"])
        self.assertTrue(data["enabled"])
        self.assertTrue(data["skipped"])


if __name__ == "__main__":
    unittest.main()
