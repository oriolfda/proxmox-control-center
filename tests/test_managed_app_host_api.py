import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMP_PASSWORD = "DO_NOT_LEAK_MANAGED_HOST_PASSWORD"


class ManagedAppHostApiTests(unittest.TestCase):
    def _run_script(self, script):
        with tempfile.TemporaryDirectory() as site_dir:
            with tempfile.TemporaryDirectory() as credential_dir:
                env = os.environ.copy()
                env.update({
                    "PCC_SITE_CONFIG_DIR": site_dir,
                    "PCC_OVERVIEW_CONFIG_DIR": site_dir,
                    "PCC_FEATURE_CONFIG_DIR": site_dir,
                    "PCC_CREDENTIAL_STORE_DIR": credential_dir,
                    "PCC_MANAGED_HOST_SESSION_DIR": site_dir,
                    "PCC_STATIC_ROOT": str(ROOT / "static"),
                    "PCC_ENV_FILE": "/tmp/pcc-managed-host-missing.env",
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONPATH": str(ROOT),
                })
                script = (
                    "import os\n"
                    "import app.managed_host_sessions as _managed_host_sessions\n"
                    "_managed_host_sessions.SESSION_ROOT = "
                    "os.environ['PCC_MANAGED_HOST_SESSION_DIR']\n"
                    + script
                )
                return subprocess.run(
                    [sys.executable, "-c", script],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )

    def test_candidates_and_preflight_are_backend_derived_and_read_only(self):
        result = self._run_script(f"""
import json
from fastapi.testclient import TestClient
import app.main as main
import app.managed_host_ssh as ssh

resource = {{
    'id': 'lxc/200', 'vmid': 200, 'name': 'candidate', 'type': 'lxc',
    'node': 'pve-a', 'status': 'running', 'maxmem': 8589934592,
    'maxdisk': 68719476736,
}}
async def fake_get(path, params=None):
    if path == '/access/permissions':
        return {{'/vms/200': ['VM.Audit', 'VM.PowerMgmt', 'VM.Config.Options']}}
    if path.endswith('/interfaces'):
        return [
            {{'name': 'eth0', 'hwaddr': 'BC:24:11:FA:4D:A4', 'inet': '192.0.2.10/24'}},
            {{'name': 'docker0', 'hwaddr': '4E:7A:50:40:D2:4E', 'inet': '172.17.0.1/16'}},
        ]
    return {{
        'features': 'nesting=1',
        'net0': 'name=eth0,bridge=vmbr0,hwaddr=BC:24:11:FA:4D:A4,ip=dhcp,type=veth',
    }}

def fake_scan(address, port=22):
    return {{'records': 'example ssh-ed25519 AAAA\\n', 'fingerprints': ['SHA256:test']}}

def fake_inspect(access):
    assert access['password'] == {TEMP_PASSWORD!r}
    return {{
        'accessible': True, 'restricted_access': False,
        'architecture': 'x86_64', 'os_id': 'debian', 'os_version': '12',
        'docker': False, 'compose_v2': False, 'lifecycle_wrapper': False,
        'storage_ready': False, 'permissions_ready': False,
        'free_bytes': 53687091200, 'storage_root': '/srv/pcc/apps',
    }}

main.pve_get = fake_get
ssh.scan_host_key = fake_scan
ssh.inspect_with_password = fake_inspect
with TestClient(main.app) as client:
    main.state['resources'] = [resource]
    main.state['pve_last_refresh'] = 1
    candidates = client.get('/api/managed-app-hosts/candidates').json()
    before = main.site_config_store.SITE_CONFIG.to_dict()
    response = client.post('/api/managed-app-hosts/preflight', json={{
        'resource_id': 'proxmox:pve-a:lxc:200',
        'temporary_access': {{
            'address': 'example', 'user': 'root',
            'password': {TEMP_PASSWORD!r}, 'host_key_fingerprint': 'SHA256:test',
        }},
    }}).json()
    after = main.site_config_store.SITE_CONFIG.to_dict()
print(json.dumps({{'candidates': candidates, 'response': response, 'unchanged': before == after}}, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(TEMP_PASSWORD, result.stdout)
        data = json.loads(result.stdout)
        self.assertTrue(data["unchanged"])
        self.assertIsNone(data["candidates"]["recommended"])
        self.assertEqual(data["response"]["preflight"]["status"], "needs_prepare")
        self.assertEqual(data["response"]["preflight"]["suggested_addresses"], ["192.0.2.10"])

    def test_apps_and_settings_use_the_same_wizard_and_no_hardcoded_host(self):
        js = (ROOT / "static/js/control-center.js").read_text(encoding="utf-8")
        backend = (ROOT / "app/managed_app_hosts.py").read_text(encoding="utf-8")
        self.assertIn('data-open-managed-host-workspace', js)
        self.assertIn('if(featureId==="apps")', js)
        self.assertIn('openManagedHostWorkspace();', js)
        self.assertEqual(js.count("function managedAppHostSetupHtml"), 1)
        self.assertIn("/api/managed-app-hosts/candidates", js)
        self.assertIn("/api/managed-app-hosts/bootstrap-guidance", js)
        self.assertIn("Pas assistit", js)
        self.assertIn("Pendent d'inspecció", js)
        self.assertIn("Preparació pendent", js)
        self.assertNotIn("CT113", backend)
        self.assertNotIn("192.168.", backend)

    def test_lxc_assisted_bootstrap_keeps_private_key_backend_only(self):
        result = self._run_script("""
import json
from fastapi.testclient import TestClient
import app.main as main
import app.managed_host_runtime as runtime
import app.managed_host_ssh as ssh

runtime.generate_ssh_keypair = lambda: ('PRIVATE_BOOTSTRAP_KEY', 'ssh-ed25519 PUBLIC_BOOTSTRAP_KEY pcc')
ssh.scan_host_key = lambda address, port=22: {
    'records': f'{address} ssh-ed25519 HOSTKEY\\n',
    'fingerprints': ['SHA256:pinned'],
}
resource = {
    'id': 'lxc/200', 'vmid': 200, 'name': 'fresh', 'type': 'lxc',
    'node': 'pve-a', 'status': 'running', 'maxmem': 8589934592,
    'maxdisk': 68719476736,
}
with TestClient(main.app) as client:
    main.state['resources'] = [resource]
    response = client.post('/api/managed-app-hosts/bootstrap-guidance', json={
        'resource_id': 'proxmox:pve-a:lxc:200',
        'address': '192.0.2.10',
    }).json()
print(json.dumps(response, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("PRIVATE_BOOTSTRAP_KEY", result.stdout)
        data = json.loads(result.stdout)
        self.assertTrue(data["ok"])
        self.assertIn("pct exec 200", data["bootstrap"]["command"])
        self.assertIn("PUBLIC_BOOTSTRAP_KEY", data["bootstrap"]["command"])
        self.assertEqual(data["bootstrap"]["address"], "192.0.2.10")

    def test_assisted_bootstrap_pins_host_key_for_silent_retry_safe_verification(self):
        result = self._run_script("""
import json
from fastapi.testclient import TestClient
import app.main as main
import app.managed_host_runtime as runtime
import app.managed_host_ssh as ssh

runtime.generate_ssh_keypair = lambda: ('PRIVATE_BOOTSTRAP_KEY', 'ssh-ed25519 PUBLIC_BOOTSTRAP_KEY pcc')
ssh.scan_host_key = lambda address, port=22: {
    'records': 'candidate ssh-ed25519 AAAA\\n',
    'fingerprints': ['SHA256:pinned'],
}
resource = {
    'id': 'lxc/200', 'vmid': 200, 'name': 'fresh', 'type': 'lxc',
    'node': 'pve-a', 'status': 'running', 'maxmem': 8589934592,
    'maxdisk': 68719476736,
}
with TestClient(main.app) as client:
    main.state['resources'] = [resource]
    response = client.post('/api/managed-app-hosts/bootstrap-guidance', json={
        'resource_id': 'proxmox:pve-a:lxc:200',
        'address': 'candidate', 'port': 22,
    }).json()
    stored = main.managed_host_bootstraps[response['bootstrap']['id']]
print(json.dumps({
    'response': response,
    'stored_fingerprint': stored['host_key_fingerprint'],
    'private_key_returned': 'private_key' in response['bootstrap'],
}, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("PRIVATE_BOOTSTRAP_KEY", result.stdout)
        data = json.loads(result.stdout)
        self.assertTrue(data["response"]["ok"])
        self.assertEqual(data["response"]["bootstrap"]["host_key_fingerprint"], "SHA256:pinned")
        self.assertEqual(data["stored_fingerprint"], "SHA256:pinned")
        self.assertFalse(data["private_key_returned"])

    def test_bootstrap_fingerprint_is_rejected_when_address_changes(self):
        result = self._run_script("""
import json
from fastapi.testclient import TestClient
import app.main as main
import app.managed_host_runtime as runtime
import app.managed_host_ssh as ssh

runtime.generate_ssh_keypair = lambda: ('PRIVATE_BOOTSTRAP_KEY', 'ssh-ed25519 PUBLIC_BOOTSTRAP_KEY pcc')
ssh.scan_host_key = lambda address, port=22: {
    'records': f'{address} ssh-ed25519 HOSTKEY\\n',
    'fingerprints': ['SHA256:lan' if address == '192.0.2.10' else 'SHA256:docker'],
}
resource = {
    'id': 'lxc/200', 'vmid': 200, 'name': 'fresh', 'type': 'lxc',
    'node': 'pve-a', 'status': 'running', 'maxmem': 8589934592,
    'maxdisk': 68719476736,
}
async def fake_get(path, params=None):
    if path == '/access/permissions':
        return {'/vms/200': ['VM.Audit']}
    if path.endswith('/interfaces'):
        return [{'name': 'eth0', 'inet': '192.0.2.10/24'}]
    return {'features': 'nesting=1', 'net0': 'name=eth0,bridge=vmbr0'}

main.pve_get = fake_get
with TestClient(main.app) as client:
    main.state['resources'] = [resource]
    bootstrap = client.post('/api/managed-app-hosts/bootstrap-guidance', json={
        'resource_id': 'proxmox:pve-a:lxc:200',
        'address': '192.0.2.10', 'port': 22,
    }).json()['bootstrap']
    response = client.post('/api/managed-app-hosts/preflight', json={
        'resource_id': 'proxmox:pve-a:lxc:200',
        'temporary_access': {
            'address': '172.17.0.1', 'port': 22,
            'bootstrap_id': bootstrap['id'],
            'host_key_fingerprint': bootstrap['host_key_fingerprint'],
        },
    }).json()
print(json.dumps(response, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["ok"])
        self.assertIn("L'adreça SSH ha canviat", data["preflight"]["guest_inspection_error"])

    def test_bootstrap_ui_replaces_previous_guidance_and_reports_retry_state(self):
        js = (ROOT / "static/js/control-center.js").read_text(encoding="utf-8")
        css = (ROOT / "static/css/control-center.css").read_text(encoding="utf-8")
        self.assertIn("managed-host-bootstrap-stage", js)
        self.assertIn("Generar instruccions", js)
        self.assertIn("Pas manual necessari", js)
        self.assertIn("encara no s'ha modificat", js)
        self.assertIn("Ja he executat l'ordre · Verificar i continuar", js)
        self.assertIn("Tornar a comprovar", js)
        self.assertIn("Comprovant el canal temporal", js)
        self.assertIn("Encara no podem connectar amb", js)
        self.assertIn("bootstrapVerification={status:\"checking\"}", js)
        self.assertIn("Genera instruccions noves per fixar i confirmar la nova fingerprint", js)
        self.assertIn('placeholder="SHA256:…" readonly', js)
        self.assertIn("response.json().catch", js)
        self.assertNotIn("✓ Accés temporal generat", js)
        self.assertNotIn("Preparar accés temporal", js)
        self.assertIn("managedHostGuidanceClass", js)
        self.assertIn(".managed-host-guidance.tone-attention", css)
        self.assertIn("border-color:var(--amber)", css)
        self.assertIn(".managed-host-guidance.tone-success", css)

    def test_feature_assisted_ui_has_copy_verify_retry_and_no_browser_dialogs(self):
        js = (ROOT / "static/js/control-center.js").read_text(encoding="utf-8")
        css = (ROOT / "static/css/control-center.css").read_text(encoding="utf-8")
        self.assertIn("managedHostAssistedActionHtml", js)
        self.assertIn("data-managed-host-copy-assisted", js)
        self.assertIn("data-managed-host-assisted-verify", js)
        self.assertIn("Ja he executat l'ordre · Verificar i continuar", js)
        self.assertIn("Tornar a comprovar", js)
        self.assertIn("/api/managed-app-hosts/assisted-actions/verify", js)
        self.assertIn("/api/managed-app-hosts/assisted-actions/restart/verify", js)
        self.assertIn("managedHostJsonRequest", js)
        self.assertIn("function writeManagedHostClipboard", js)
        self.assertIn("navigator.clipboard?.writeText", js)
        self.assertIn('document.execCommand("copy")', js)
        self.assertIn("managedHostCopyFeedbackHtml", js)
        self.assertIn("managedHostInlineActionButtonsHtml", js)
        self.assertIn("managedHostPreflightProgressHtml", js)
        self.assertIn("managedHostSelectedSummaryHtml", js)
        self.assertIn("managed-host-operation-progress", js)
        self.assertIn("cancelManagedHostRestartPolling", js)
        self.assertIn("pollManagedHostRestart", js)
        self.assertIn("guest_readiness", js)
        self.assertIn(".managed-host-micro-progress", css)
        self.assertIn(".managed-host-operation-phase.running", css)
        self.assertNotIn("alert(", js)
        self.assertNotIn("confirm(", js)
        self.assertNotIn("prompt(", js)

        footer = js.split("function managedHostWorkspaceFooterHtml", 1)[1].split(
            "function managedHostActionLivesInline", 1
        )[0]
        self.assertNotIn("data-managed-host-bootstrap", footer)
        self.assertNotIn("data-managed-host-assisted-verify", footer)
        self.assertNotIn("data-managed-host-restart", footer)

    def test_technical_preflight_deduplicates_identical_detail(self):
        js = (ROOT / "static/js/control-center.js").read_text(encoding="utf-8")
        self.assertIn("function managedHostTechnicalDetailHtml", js)
        self.assertIn("technical&&technical!==detail", js)

    def test_assisted_feature_verification_creates_restart_as_the_only_next_action(self):
        result = self._run_script("""
import json
from fastapi.testclient import TestClient
import app.main as main
from app.managed_app_hosts import build_preflight

resource = {
    'id': 'lxc/237', 'vmid': 237, 'name': 'generic-app-host', 'type': 'lxc',
    'node': 'pve-z', 'status': 'running', 'uptime': 98765,
    'maxmem': 8589934592, 'maxdisk': 68719476736,
}
guest = {
    'accessible': True, 'restricted_access': True,
    'architecture': 'x86_64', 'os_id': 'debian', 'os_version': '12',
    'docker': True, 'compose_v2': True, 'lifecycle_wrapper': True,
    'storage_ready': True, 'permissions_ready': True,
    'free_bytes': 53687091200, 'storage_root': '/srv/pcc/apps',
}
previous = build_preflight(
    resource, main.site_config_store.SITE_CONFIG, guest=guest,
    pve_config={'features': 'fuse=1', 'unprivileged': 1},
    provider_capabilities={'power_management': True},
)
async def refreshed(item, transient_access=None):
    return build_preflight(
        item, main.site_config_store.SITE_CONFIG, guest=guest,
        pve_config={'features': 'fuse=1,nesting=1,keyctl=1', 'unprivileged': 1},
        provider_capabilities={'power_management': True},
    )
posts = []
async def recorded_post(path, data=None):
    posts.append(path)
    return 'UPID:test'

main._managed_host_preflight_payload = refreshed
main.pve_post = recorded_post
with TestClient(main.app) as client:
    resource_id = 'proxmox:pve-z:lxc:237'
    main.state['resources'] = [resource]
    main.managed_host_preflights[resource_id] = previous
    response = client.post('/api/managed-app-hosts/assisted-actions/verify', json={
        'resource_id': resource_id,
        'check_id': 'lxc_features',
    }).json()
    posts_after_verify = list(posts)
    restart_one = client.post('/api/managed-app-hosts/assisted-actions/restart', json={
        'resource_id': resource_id,
    }).json()
    restart_two = client.post('/api/managed-app-hosts/assisted-actions/restart', json={
        'resource_id': resource_id,
    }).json()
print(json.dumps({
    'response': response,
    'posts_after_verify': posts_after_verify,
    'posts': posts,
    'restart_one': restart_one,
    'restart_two': restart_two,
}, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["response"]["verified"])
        action = data["response"]["preflight"]["next_action"]
        self.assertEqual(action["id"], "restart_required")
        self.assertEqual(action["restart"]["command"], "pct reboot 237")
        self.assertEqual(action["restart"]["mode"], "automatic")
        self.assertEqual(data["posts_after_verify"], [])
        self.assertEqual(data["posts"], ["/nodes/pve-z/lxc/237/status/reboot"])
        self.assertTrue(data["restart_one"]["ok"])
        self.assertTrue(data["restart_two"]["already_requested"])

    def test_restart_verification_waits_for_guest_readiness_before_continuing(self):
        result = self._run_script("""
import json
from fastapi.testclient import TestClient
import app.main as main

resource = {
    'id': 'lxc/237', 'vmid': 237, 'name': 'generic-app-host', 'type': 'lxc',
    'node': 'pve-z', 'status': 'running', 'uptime': 12,
}
async def fake_get(path, params=None):
    return {'status': 'running', 'uptime': 12}
responses = [
    {'resource_id': 'proxmox:pve-z:lxc:237', 'summary': {'deferred': 8}, 'guest_inspection_error': 'SSH starting'},
    {'resource_id': 'proxmox:pve-z:lxc:237', 'summary': {'deferred': 0}, 'guest_inspection_error': None, 'next_action': {'id': 'review_plan'}},
]
async def fake_preflight(item, transient_access=None):
    return responses.pop(0)

main.pve_get = fake_get
main._managed_host_preflight_payload = fake_preflight
resource_id = 'proxmox:pve-z:lxc:237'
with TestClient(main.app) as client:
    main.state['resources'] = [resource]
    main.managed_host_pending_restarts[resource_id] = {
        'resource_id': resource_id, 'node': 'pve-z', 'type': 'lxc', 'vmid': 237,
        'name': 'generic-app-host', 'mode': 'automatic', 'command': 'pct reboot 237',
        'baseline_uptime': 98765, 'requested_at': 1,
    }
    waiting = client.post('/api/managed-app-hosts/assisted-actions/restart/verify', json={
        'resource_id': resource_id,
    }).json()
    still_pending = resource_id in main.managed_host_pending_restarts
    completed = client.post('/api/managed-app-hosts/assisted-actions/restart/verify', json={
        'resource_id': resource_id,
    }).json()
    cleared = resource_id not in main.managed_host_pending_restarts
print(json.dumps({
    'waiting': waiting, 'still_pending': still_pending,
    'completed': completed, 'cleared': cleared,
}, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertFalse(data["waiting"]["verified"])
        self.assertEqual(data["waiting"]["phase"], "guest_readiness")
        self.assertTrue(data["still_pending"])
        self.assertTrue(data["completed"]["verified"])
        self.assertTrue(data["cleared"])

    def test_restart_verification_recovers_after_pcc_reboot_loses_pending_state(self):
        result = self._run_script("""
import json
from fastapi.testclient import TestClient
import app.main as main

resource = {
    'id': 'lxc/111', 'vmid': 111, 'name': 'webapps', 'type': 'lxc',
    'node': 'pve', 'status': 'running', 'uptime': 20,
}
async def fake_get(path, params=None):
    return {'status': 'running', 'uptime': 20}
async def fake_preflight(item, transient_access=None):
    return {
        'resource_id': 'proxmox:pve:lxc:111',
        'summary': {'deferred': 0},
        'guest_inspection_error': None,
        'next_action': {'id': 'review_plan'},
    }
main.pve_get = fake_get
main._managed_host_preflight_payload = fake_preflight
resource_id = 'proxmox:pve:lxc:111'
with TestClient(main.app) as client:
    main.state['resources'] = [resource]
    main.managed_host_pending_restarts.clear()
    response = client.post('/api/managed-app-hosts/assisted-actions/restart/verify', json={
        'resource_id': resource_id,
    }).json()
print(json.dumps(response, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["ok"])
        self.assertTrue(data["verified"])
        self.assertTrue(data["recovered"])

    def test_preparation_ui_requires_explicit_confirmation_boundary(self):
        js = (ROOT / "static/js/control-center.js").read_text(encoding="utf-8")
        self.assertIn("Confirmar i preparar", js)
        self.assertIn("autoritzo explícitament", js)
        self.assertIn("managedHostConfirm", js)
        self.assertIn("confirmation:managedHostSetup.plan.plan_id", js)

    def test_partial_bootstrap_apply_rolls_back_through_bootstrap_channel(self):
        result = self._run_script("""
import json
import time
from fastapi.testclient import TestClient
import app.main as main
import app.managed_host_runtime as runtime

resource = {
    'id': 'qemu/200', 'vmid': 200, 'name': 'candidate', 'type': 'qemu',
    'node': 'pve-a', 'status': 'running', 'maxmem': 8589934592,
    'maxdisk': 68719476736,
}
resource_id = 'proxmox:pve-a:qemu:200'
plan = {
    'plan_id': 'partial-bootstrap-plan', 'resource_id': resource_id,
    'address': 'candidate', 'port': 22,
    'storage_root': '/srv/pcc/apps', 'blockers': [], 'manual_steps': [],
    'executable': True,
    'actions': [{'id': 'runtime_dependencies', 'label': 'Runtime',
                 'scope': 'guest', 'action': {'type': 'guest_runtime'}}],
}
calls = []
runtime.generate_ssh_keypair = lambda: ('MANAGED_PRIVATE', 'ssh-ed25519 MANAGED_PUBLIC')
def fail_after_side_effect(*args):
    calls.append('apply-bootstrap')
    raise RuntimeError('failed after side effect')
def rollback_bootstrap(*args):
    calls.append('rollback-bootstrap')
def rollback_managed(*args):
    calls.append('rollback-managed')
runtime.apply_preparation_with_private_key = fail_after_side_effect
runtime.rollback_preparation_with_bootstrap_key = rollback_bootstrap
runtime.rollback_preparation_with_private_key = rollback_managed

with TestClient(main.app) as client:
    main.state['resources'] = [resource]
    main.managed_host_plans[plan['plan_id']] = plan
    main._remember_managed_host_key(resource_id, 'candidate', 22, {
        'records': 'candidate ssh-ed25519 HOSTKEY\\n',
        'fingerprints': ['SHA256:test'],
    })
    main.managed_host_bootstraps['bootstrap-test'] = {
        'resource_id': resource_id, 'expires_at': int(time.time()) + 300,
        'private_key': 'BOOTSTRAP_PRIVATE', 'address': 'candidate', 'port': 22,
        'host_key_fingerprint': 'SHA256:test',
    }
    created = client.post('/api/managed-app-hosts/preparation-sessions', json={
        'resource_id': resource_id, 'plan_id': plan['plan_id'],
        'confirmation': plan['plan_id'],
        'temporary_access': {'bootstrap_id': 'bootstrap-test',
                             'address': 'candidate', 'port': 22,
                             'host_key_fingerprint': 'SHA256:test'},
    }).json()
    session = created['session']
    for _ in range(100):
        session = client.get(
            '/api/managed-app-hosts/preparation-sessions/' + created['session_id']
        ).json()['session']
        if session['status'] in {'completed', 'failed'}:
            break
        time.sleep(0.01)
print(json.dumps({'calls': calls, 'session': session}, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["session"]["status"], "failed")
        self.assertEqual(data["calls"], ["apply-bootstrap", "rollback-bootstrap"])
        self.assertTrue(data["session"]["rollback"]["changed"])

    def test_partial_password_apply_preserves_pve_rollback(self):
        result = self._run_script("""
import json
import time
from fastapi.testclient import TestClient
import app.main as main
import app.managed_host_runtime as runtime

resource = {
    'id': 'lxc/200', 'vmid': 200, 'name': 'candidate', 'type': 'lxc',
    'node': 'pve-a', 'status': 'running', 'maxmem': 8589934592,
    'maxdisk': 68719476736,
}
resource_id = 'proxmox:pve-a:lxc:200'
feature_action = {
    'type': 'proxmox_lxc_features', 'before': 'fuse=1',
    'after': 'fuse=1,keyctl=1,nesting=1', 'digest': 'before-digest',
    'restart_required': False,
}
plan = {
    'plan_id': 'partial-password-plan', 'resource_id': resource_id,
    'address': 'candidate', 'port': 22,
    'storage_root': '/srv/pcc/apps', 'blockers': [], 'manual_steps': [],
    'executable': True,
    'actions': [
        {'id': 'lxc_features', 'label': 'LXC features', 'scope': 'proxmox',
         'action': feature_action},
        {'id': 'runtime_dependencies', 'label': 'Runtime', 'scope': 'guest',
         'action': {'type': 'guest_runtime'}},
    ],
}
calls = []
pve_writes = []
runtime.generate_ssh_keypair = lambda: ('MANAGED_PRIVATE', 'ssh-ed25519 MANAGED_PUBLIC')
def fail_after_side_effect(*args):
    calls.append('apply-password')
    raise RuntimeError('failed after side effect')
def rollback_password(*args):
    calls.append('rollback-password')
runtime.apply_preparation = fail_after_side_effect
runtime.rollback_preparation = rollback_password
async def pve_put(path, data=None):
    pve_writes.append({'path': path, 'data': data})
async def pve_get(path, params=None):
    return {'features': feature_action['after'], 'digest': 'rollback-digest'}
main.pve_put = pve_put
main.pve_get = pve_get

with TestClient(main.app) as client:
    main.state['resources'] = [resource]
    main.managed_host_plans[plan['plan_id']] = plan
    main._remember_managed_host_key(resource_id, 'candidate', 22, {
        'records': 'candidate ssh-ed25519 HOSTKEY\\n',
        'fingerprints': ['SHA256:test'],
    })
    created = client.post('/api/managed-app-hosts/preparation-sessions', json={
        'resource_id': resource_id, 'plan_id': plan['plan_id'],
        'confirmation': plan['plan_id'],
        'temporary_access': {'address': 'candidate', 'user': 'root',
                             'password': 'TEMPORARY_TEST_PASSWORD',
                             'host_key_fingerprint': 'SHA256:test'},
    }).json()
    session = created['session']
    for _ in range(100):
        session = client.get(
            '/api/managed-app-hosts/preparation-sessions/' + created['session_id']
        ).json()['session']
        if session['status'] in {'completed', 'failed'}:
            break
        time.sleep(0.01)
print(json.dumps({'calls': calls, 'pve_writes': pve_writes, 'session': session}, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("TEMPORARY_TEST_PASSWORD", result.stdout)
        data = json.loads(result.stdout)
        self.assertEqual(data["session"]["status"], "failed")
        self.assertEqual(data["calls"], ["apply-password", "rollback-password"])
        self.assertEqual(len(data["pve_writes"]), 2)
        self.assertEqual(data["pve_writes"][0]["data"]["features"], "fuse=1,keyctl=1,nesting=1")
        self.assertEqual(data["pve_writes"][1]["data"]["features"], "fuse=1")
        self.assertTrue(data["session"]["rollback"]["changed"])

    def test_successful_bootstrap_preparation_keeps_existing_cleanup_path(self):
        result = self._run_script("""
import json
import time
from fastapi.testclient import TestClient
import app.main as main
import app.managed_host_runtime as runtime
import app.managed_host_ssh as ssh

resource = {
    'id': 'qemu/200', 'vmid': 200, 'name': 'candidate', 'type': 'qemu',
    'node': 'pve-a', 'status': 'running', 'maxmem': 8589934592,
    'maxdisk': 68719476736,
}
resource_id = 'proxmox:pve-a:qemu:200'
plan = {
    'plan_id': 'successful-bootstrap-plan', 'resource_id': resource_id,
    'address': 'candidate', 'port': 22,
    'storage_root': '/srv/pcc/apps', 'blockers': [], 'manual_steps': [],
    'executable': True,
    'actions': [{'id': 'runtime_dependencies', 'label': 'Runtime',
                 'scope': 'guest', 'action': {'type': 'guest_runtime'}}],
}
calls = []
runtime.verify_runtime_with_private_key = lambda *args, **kwargs: {'current': True}
runtime.generate_ssh_keypair = lambda: ('MANAGED_PRIVATE', 'ssh-ed25519 MANAGED_PUBLIC')
runtime.apply_preparation_with_private_key = lambda *args: calls.append('apply-bootstrap')
runtime.cleanup_bootstrap_with_private_key = lambda *args: calls.append('cleanup-managed')
ssh.inspect_with_private_key = lambda *args: {
    'accessible': True, 'restricted_access': True,
    'architecture': 'x86_64', 'os_id': 'debian', 'os_version': '12',
    'docker': True, 'compose_v2': True, 'lifecycle_wrapper': True,
    'storage_ready': True, 'permissions_ready': True,
    'free_bytes': 53687091200, 'storage_root': '/srv/pcc/apps',
}
async def pve_get(path, params=None):
    return {}
async def refresh_host(host):
    return None
main.pve_get = pve_get
main.refresh_host = refresh_host

with TestClient(main.app) as client:
    main.state['resources'] = [resource]
    main.managed_host_plans[plan['plan_id']] = plan
    main._remember_managed_host_key(resource_id, 'candidate', 22, {
        'records': 'candidate ssh-ed25519 HOSTKEY\\n',
        'fingerprints': ['SHA256:test'],
    })
    main.managed_host_bootstraps['bootstrap-test'] = {
        'resource_id': resource_id, 'expires_at': int(time.time()) + 300,
        'private_key': 'BOOTSTRAP_PRIVATE', 'address': 'candidate', 'port': 22,
        'host_key_fingerprint': 'SHA256:test',
    }
    created = client.post('/api/managed-app-hosts/preparation-sessions', json={
        'resource_id': resource_id, 'plan_id': plan['plan_id'],
        'confirmation': plan['plan_id'],
        'temporary_access': {'bootstrap_id': 'bootstrap-test',
                             'address': 'candidate', 'port': 22,
                             'host_key_fingerprint': 'SHA256:test'},
    }).json()
    session = created['session']
    for _ in range(100):
        session = client.get(
            '/api/managed-app-hosts/preparation-sessions/' + created['session_id']
        ).json()['session']
        if session['status'] in {'completed', 'failed'}:
            break
        time.sleep(0.01)
print(json.dumps({'calls': calls, 'session': session}, sort_keys=True))
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["session"]["status"], "completed")
        self.assertEqual(data["calls"], ["apply-bootstrap", "cleanup-managed"])


if __name__ == "__main__":
    unittest.main()

class ManagedHostBatchUxRegressionTests(unittest.TestCase):
    def test_batch_bootstrap_and_wizard_reset_are_wired(self):
        js = (ROOT / "static/js/control-center.js").read_text(encoding="utf-8")
        main = (ROOT / "app/main.py").read_text(encoding="utf-8")
        self.assertIn('/api/managed-app-hosts/bootstrap-guidance-batch', js)
        self.assertIn('@app.post("/api/managed-app-hosts/bootstrap-guidance-batch")', main)
        self.assertIn('data-managed-host-copy-batch-bootstrap', js)
        self.assertIn('data-managed-host-batch-verify', js)
        self.assertIn('managedHostSetup.candidates=null;', js)
        self.assertIn('data-managed-host-show-bootstrap', js)
        self.assertIn('bootstrapCollapsed=true', js)
