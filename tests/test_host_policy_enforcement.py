import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from app.host_authorization import (
    HostOperationDeniedError,
    assert_host_operation,
    authorize_host_operation,
)
from app.site_config import (
    HostPolicy,
    POLICY_LIMITED,
    POLICY_MANAGED,
    POLICY_READONLY,
    SiteConfig,
    SiteHost,
    load_persistent_site_config,
    save_site_config,
)


ROOT = Path(__file__).resolve().parents[1]


def host(mode, *, allowed=(), readiness=None):
    managed_app_host = {}
    if readiness is not None:
        managed_app_host = {
            "schema_version": 1,
            "readiness": readiness,
            "validated_at": 123 if readiness == "ready" else None,
        }
    return SiteHost(
        id=f"docker-{mode}",
        provider="docker",
        host_type="lxc",
        display_name=mode,
        vmid=120,
        addresses=("192.0.2.120",),
        capabilities=("docker",),
        policy=HostPolicy(mode, allowed_operations=allowed),
        managed_app_host=managed_app_host,
    )


class HostAuthorizationModelTests(unittest.TestCase):
    def test_managed_policy_allows_supported_operations(self):
        item = host(POLICY_MANAGED)
        for operation in (
            "inventory", "status", "logs", "start", "stop", "restart",
            "install", "update", "uninstall", "prepare_host",
        ):
            self.assertTrue(
                authorize_host_operation(item, operation)["allowed"],
                operation,
            )

    def test_limited_policy_allows_safe_operations(self):
        item = host(POLICY_LIMITED)

        for operation in ("inventory", "status", "logs", "start", "stop", "restart", "update"):
            self.assertTrue(authorize_host_operation(item, operation)["allowed"])

        for operation in ("install", "uninstall", "prepare_host"):
            self.assertFalse(authorize_host_operation(item, operation)["allowed"])

    def test_readonly_policy_allows_reads_and_rejects_every_write(self):
        item = host(POLICY_READONLY)

        for operation in ("inventory", "status", "logs"):
            self.assertTrue(authorize_host_operation(item, operation)["allowed"])

        for operation in ("start", "stop", "restart", "install", "update", "uninstall", "prepare_host"):
            self.assertFalse(authorize_host_operation(item, operation)["allowed"])

        with self.assertRaises(HostOperationDeniedError):
            assert_host_operation(item, "restart")

    def test_unvalidated_managed_host_is_not_install_eligible(self):
        item = host(POLICY_MANAGED, readiness="pending")
        self.assertFalse(authorize_host_operation(item, "install")["allowed"])
        self.assertTrue(authorize_host_operation(item, "restart")["allowed"])

    def test_allowed_operations_survive_persistent_roundtrip(self):
        with tempfile.TemporaryDirectory() as root:
            config = SiteConfig(
                site_id="policy-roundtrip",
                hosts=(host(POLICY_LIMITED, allowed=("start", "restart")),),
            )
            save_site_config(config, root=root)
            loaded = load_persistent_site_config(root=root, create=False)

            self.assertEqual(loaded.status, "valid")
            self.assertEqual(
                loaded.config.hosts[0].policy.allowed_operations,
                ("start", "restart"),
            )


class HostAuthorizationApiTests(unittest.TestCase):
    def test_backend_denies_writes_before_executor_and_exposes_ui_decisions(self):
        script = r'''
import asyncio
import json
import app.main as main
import app.site_config as store
from app.site_config import HostPolicy, SiteConfig, SiteHost

def make(mode, allowed=()):
    return SiteHost(
        id='policy-host', provider='docker', host_type='lxc',
        display_name='policy-host', vmid=120, addresses=('192.0.2.120',),
        capabilities=('docker',),
        policy=HostPolicy(mode, allowed_operations=allowed),
    )

def activate(mode, allowed=()):
    config = SiteConfig(site_id='policy-api', hosts=(make(mode, allowed),))
    store.activate_site_config(config)
    main.reload_docker_hosts()
    main.state['apps'] = [{
        'ct': 120, 'name': 'demo', 'host': 'policy-host',
        'components': [{'name': 'demo', 'state': 'running'}],
    }]

async def run():
    calls = []
    main.docker_project_action = lambda *args: calls.append(args) or ''
    main.restart_compose_app = lambda *args: calls.append(args) or ''
    main.docker_component_logs = lambda *args: 'readable logs'
    main.docker_live_app_status = lambda item: dict(item)

    activate('readonly')
    start = await main.start_app(120, 'demo')
    stop = await main.stop_app(120, 'demo')
    restart = await main.restart_app(120, 'demo')
    update = await main.create_prepare_session(120, 'demo')
    uninstall = await main.create_uninstall_session(120, 'demo', None)
    logs = await main.app_logs(120, 'demo', 'demo', 20)
    status = await main.live_app_status(120, 'demo')
    listed = await main.apps()

    activate('limited')
    limited_start = await main.start_app(120, 'demo')
    limited_stop = await main.stop_app(120, 'demo')
    limited_update = await main.create_prepare_session(120, 'demo')

    print(json.dumps({
        'start': start, 'stop': stop, 'restart': restart, 'update': update,
        'uninstall': uninstall,
        'logs': logs, 'status': status, 'listed': listed['apps'][0],
        'limited_start': limited_start, 'limited_stop': limited_stop,
        'limited_update': limited_update,
        'calls': len(calls),
    }))

asyncio.run(run())
'''
        with tempfile.TemporaryDirectory() as site_dir:
            env = os.environ.copy()
            env["PCC_SITE_CONFIG_DIR"] = site_dir
            env["PCC_STATIC_ROOT"] = str(ROOT / "static")
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["PYTHONPATH"] = str(ROOT)
            result = subprocess.run(
                [sys.executable, "-c", script],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)

        for operation in ("start", "stop", "restart", "update", "uninstall"):
            self.assertEqual(data[operation]["code"], "policy_denied")
        self.assertTrue(data["logs"]["ok"])
        self.assertNotEqual(data["status"].get("ok"), False)
        self.assertTrue(data["listed"]["authorization"]["logs"]["allowed"])
        self.assertFalse(data["listed"]["authorization"]["uninstall"]["allowed"])
        self.assertNotEqual(data["limited_start"].get("code"), "policy_denied")
        self.assertNotEqual(data["limited_stop"].get("code"), "policy_denied")
        self.assertNotEqual(data["limited_update"].get("code"), "policy_denied")
        self.assertEqual(data["calls"], 2)

    def test_frontend_uses_backend_authorization_reasons(self):
        source = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("appOperationDecision", source)
        self.assertIn("blockedAppAction", source)
        self.assertIn("authorization", source)
        self.assertIn('window.PCCI18n.t("Policy {policy} · {reason}",{policy:lifecyclePolicy.policy,reason:window.PCCI18n.t(lifecyclePolicy.reason', source)


if __name__ == "__main__":
    unittest.main()
