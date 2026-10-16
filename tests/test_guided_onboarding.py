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
        self.assertFalse(journey["core_ready"])
        self.assertFalse(journey["resource_discovery_ready"])
        items = {item["id"]: item for item in journey["items"]}
        self.assertEqual(items["proxmox"]["state"], "setup_required")
        self.assertTrue(items["containers"]["required"])
        self.assertTrue(items["apps"]["optional"])
        self.assertEqual(items["apps"]["action"], "managed_app_host")
        self.assertFalse(items["apps"]["action_available"])
        self.assertEqual(journey["pending_optional_count"], 3)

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
        self.assertTrue(data["overview"]["onboarding"]["core_ready"])
        self.assertEqual(
            data["overview"]["onboarding"]["pending_optional_count"],
            3,
        )

    def test_configured_optional_feature_stops_counting_as_pending(self):
        result = self._run_script("""
import json
import app.main as main

features = main.feature_statuses()
features['apps'] = {
    **features['apps'],
    'configured': True,
    'available': True,
    'status': 'available',
    'technical_state': 'available',
}
main.feature_statuses = lambda: features
journey = main.onboarding_journey_payload()
print(json.dumps(journey, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        journey = json.loads(result.stdout)
        self.assertEqual(journey["pending_optional_count"], 2)
        apps = next(item for item in journey["items"] if item["id"] == "apps")
        self.assertEqual(apps["state"], "ready")

    def test_pending_count_uses_declarative_optional_metadata(self):
        result = self._run_script("""
import json
import app.main as main

features = main.feature_statuses()
main.FEATURE_DEFINITIONS['future-capability'] = {
    'label': 'Future capability',
    'optional': True,
    'dependencies': ('future-provider',),
    'polling': False,
    'onboarding': {'priority': 60, 'core': False, 'action': 'future-setup'},
}
features['future-capability'] = {
    'id': 'future-capability', 'label': 'Future capability',
    'enabled': True, 'optional': True, 'configured': False,
    'available': False, 'status': 'not_configured',
    'technical_state': 'not_configured', 'guidance_skipped': False,
}
main.feature_statuses = lambda: features
journey = main.onboarding_journey_payload()
expected = sum(
    1 for item in journey['items']
    if item['optional'] and item['state'] in {'setup_required', 'attention'}
)
print(json.dumps({
    'count': journey['pending_optional_count'],
    'expected': expected,
    'future': next(item for item in journey['items'] if item['id'] == 'future-capability'),
}, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["count"], data["expected"])
        self.assertEqual(data["count"], 4)
        self.assertEqual(data["future"]["state"], "setup_required")

    def test_system_setup_and_overview_consume_the_same_journey(self):
        result = self._run_script("""
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    overview = client.get('/api/overview').json()['onboarding']
    setup = client.get('/api/setup/journey').json()['onboarding']
print(json.dumps({'overview': overview, 'setup': setup}, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["overview"], data["setup"])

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
        self.assertIn("function openManagedHostWorkspace", js)
        self.assertIn('role="dialog" aria-modal="true"', js)
        self.assertIn("managed-host-workspace-footer", js)
        self.assertIn("managed-host-workspace-body", js)
        self.assertIn("data-open-managed-host-workspace", js)
        self.assertIn("Preparar Apps →", js)
        self.assertNotIn("Sense hosts Docker", js)

        apps_view = js.split("async function loadApps(){", 1)[1].split(
            'let proxySearch="";', 1
        )[0]
        self.assertIn("featureState(", apps_view)
        self.assertIn("Apps necessita un Managed App Host.", apps_view)
        self.assertIn('"apps",\n      "Preparar Apps →"', apps_view)
        self.assertNotIn("managedAppHostSetupHtml", apps_view)

    def test_operational_overview_and_settings_share_setup_flows(self):
        js = (ROOT / "static/js/control-center.js").read_text(encoding="utf-8")
        css = (ROOT / "static/css/control-center.css").read_text(encoding="utf-8")
        self.assertIn(
            'journey?.prominent?systemSetupHtml(journey,{embedded:true}):""',
            js,
        )
        self.assertIn('data-settings-tab="system"', js)
        self.assertIn("Configuració del sistema", js)
        self.assertIn('data-open-system-setup="${esc(zone.feature_id)}"', js)
        self.assertIn('data-open-system-setup="${esc(setupFeature)}"', js)
        self.assertIn("function openSystemSetup(featureId=null)", js)
        self.assertIn("pending_optional_count", js)
        self.assertIn("has-setup-pending", css)
        self.assertIn("grid-template-rows:auto auto minmax(0,1fr) auto", css)
        self.assertIn("max-height:230px;overflow:auto", css)
        self.assertIn("height:min(920px,calc(100dvh - 32px))", css)

    def test_pending_apps_zone_preserves_geometry_and_connections(self):
        result = self._run_script("""
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    overview = client.get('/api/overview').json()
    payload = {
        'schema_version': overview['schema_version'],
        'renderer': 'magnetic',
        'positioning': 'sticky',
        'canvas_margin': overview['canvas_margin'],
        'sections': overview['sections'],
        'zones': [
            {key: zone[key] for key in zone if key in {
                'id', 'type', 'feature_id', 'section_id', 'size', 'visible',
                'config', 'x', 'y', 'w', 'h'
            }}
            for zone in overview['zones']
        ],
        'connections': overview['connections'],
    }
    payload['zones'].append({
        'id': 'zone-apps', 'type': 'feature', 'feature_id': 'apps',
        'section_id': 'main', 'size': 'medium', 'visible': True,
        'config': {}, 'x': 5.5, 'y': 0.75, 'w': 2.25, 'h': 1.25,
    })
    payload['connections'].append({
        'zone_a': 'zone-containers', 'side_a': 'right',
        'zone_b': 'zone-apps', 'side_b': 'left',
    })
    saved = client.put('/api/overview', json=payload).json()
    reloaded = client.get('/api/overview').json()
print(json.dumps({'saved': saved, 'reloaded': reloaded}, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["saved"]["ok"])
        overview = data["reloaded"]
        apps = next(zone for zone in overview["zones"] if zone["id"] == "zone-apps")
        self.assertEqual(
            (apps["x"], apps["y"], apps["w"], apps["h"]),
            (5.5, 0.75, 2.25, 1.25),
        )
        self.assertTrue(any(
            connection["zone_b"] == "zone-apps"
            for connection in overview["connections"]
        ))
        self.assertEqual(apps["feature"]["technical_state"], "not_configured")
        self.assertEqual(overview["renderer"], "magnetic")
        self.assertEqual(overview["positioning"], "sticky")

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
    journey = client.get('/api/setup/journey').json()['onboarding']
print(json.dumps({
    'changed': changed['feature'],
    'enabled': reloaded.enabled('apps'),
    'skipped': reloaded.features['apps'].setup_skipped,
    'journey': journey,
}, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["changed"]["enabled"])
        self.assertTrue(data["changed"]["guidance_skipped"])
        self.assertTrue(data["enabled"])
        self.assertTrue(data["skipped"])
        self.assertEqual(data["journey"]["pending_optional_count"], 3)
        self.assertEqual(data["journey"]["status"], "setup_required")


if __name__ == "__main__":
    unittest.main()
