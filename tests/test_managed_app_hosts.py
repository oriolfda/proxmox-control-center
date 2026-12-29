import json
import os
import subprocess
import tempfile
import unittest
import asyncio
from pathlib import Path
from unittest.mock import patch


_IMPORT_SITE_DIR = tempfile.mkdtemp(prefix="pcc-managed-host-test-")
os.environ.setdefault("PCC_SITE_CONFIG_DIR", _IMPORT_SITE_DIR)

from app.managed_host_ssh import inspection_command
from app.managed_app_hosts import (
    ConfirmationRequiredError,
    HostPolicyDeniedError,
    PreparationBlockedError,
    assert_preparation_authorized,
    build_candidates,
    build_preflight,
    build_preparation_plan,
    managed_site_host,
    lxc_features_assisted_command,
    merged_lxc_features,
    resource_identity,
    suggested_ssh_addresses,
)
from app.managed_host_prepare import new_progress, run_preparation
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


def resource(vmid=200, *, node="pve-a", resource_type="lxc", status="running"):
    return {
        "id": f"{resource_type}/{vmid}",
        "vmid": vmid,
        "node": node,
        "type": resource_type,
        "name": f"guest-{vmid}",
        "status": status,
        "maxmem": 8 * 1024 ** 3,
        "maxdisk": 64 * 1024 ** 3,
    }


def site(*hosts):
    return SiteConfig(site_id="test", hosts=tuple(hosts))


def policy_host(item, mode, reason=None):
    return SiteHost(
        id=resource_identity(item),
        provider="docker",
        host_type=item["type"],
        display_name=item["name"],
        vmid=item["vmid"],
        policy=HostPolicy(mode, reason=reason),
    )


def ready_guest(**overrides):
    values = {
        "accessible": True,
        "restricted_access": True,
        "architecture": "x86_64",
        "os_id": "debian",
        "os_version": "12",
        "docker": True,
        "compose_v2": True,
        "lifecycle_wrapper": True,
        "storage_ready": True,
        "permissions_ready": True,
        "free_bytes": 50 * 1024 ** 3,
        "storage_root": "/srv/pcc/apps",
    }
    values.update(overrides)
    return values


class ManagedAppHostModelTests(unittest.TestCase):
    def test_ssh_address_prefers_proxmox_nic_and_excludes_docker_bridge(self):
        addresses = suggested_ssh_addresses(
            {
                "net0": (
                    "name=eth0,bridge=vmbr0,hwaddr=BC:24:11:FA:4D:A4,"
                    "ip=dhcp,type=veth"
                ),
            },
            [
                {
                    "name": "lo",
                    "hwaddr": "00:00:00:00:00:00",
                    "inet": "127.0.0.1/8",
                    "inet6": "::1/128",
                },
                {
                    "name": "eth0",
                    "hwaddr": "bc:24:11:fa:4d:a4",
                    "inet": "192.0.2.10/24",
                    "inet6": "fe80::be24:11ff:fefa:4da4/64",
                },
                {
                    "name": "docker0",
                    "hwaddr": "4e:7a:50:40:d2:4e",
                    "inet": "172.17.0.1/16",
                },
            ],
        )
        self.assertEqual(addresses, ["192.0.2.10"])

    def test_ssh_address_fallback_filters_internal_guest_interfaces(self):
        addresses = suggested_ssh_addresses(
            {},
            [
                {"name": "docker0", "inet": "172.17.0.1/16"},
                {"name": "br-012345abcdef", "inet": "172.18.0.1/16"},
                {"name": "ens18", "inet": "198.51.100.20/24"},
            ],
        )
        self.assertEqual(addresses, ["198.51.100.20"])

    def test_discovered_resource_is_not_managed_or_placement_candidate(self):
        item = resource()
        candidates = build_candidates([item], site())
        self.assertEqual(candidates[0]["classification"], "candidate")
        self.assertTrue(candidates[0]["selectable"])
        self.assertEqual(site().install_placement_hosts("docker"), [])

    def test_limited_readonly_and_protected_are_never_selectable(self):
        items = [resource(201), resource(202), resource(203)]
        config = site(
            policy_host(items[0], POLICY_LIMITED),
            policy_host(items[1], POLICY_READONLY),
            policy_host(items[2], POLICY_READONLY, "Protegit per política local"),
        )
        candidates = build_candidates(items, config)
        self.assertEqual(
            [item["classification"] for item in candidates],
            ["limited", "readonly", "protected"],
        )
        self.assertFalse(any(item["selectable"] for item in candidates))
        for item in items:
            with self.assertRaises(HostPolicyDeniedError):
                build_preflight(item, config, guest=ready_guest())

    def test_discovered_resource_policy_is_enforced_before_host_registration(self):
        item = resource(204)
        identity = resource_identity(item)
        config = site().with_resource_policy(
            identity,
            HostPolicy(POLICY_READONLY, reason="Protected workload"),
        )
        candidate = build_candidates([item], config)[0]
        self.assertEqual(candidate["classification"], "protected")
        self.assertFalse(candidate["selectable"])
        self.assertEqual(config.hosts, ())
        with self.assertRaises(HostPolicyDeniedError):
            build_preflight(item, config, guest=ready_guest())

    def test_proxmox_policy_tags_are_generic_and_recommendation_needs_opt_in(self):
        protected = {**resource(205), "tags": "pcc-protected;production"}
        candidate = {**resource(206), "tags": "pcc-app-host-candidate"}
        ordinary = resource(207)
        items = build_candidates([protected, ordinary, candidate], site())
        by_vmid = {item["resource"]["vmid"]: item for item in items}
        self.assertEqual(by_vmid[205]["classification"], "protected")
        self.assertFalse(by_vmid[205]["selectable"])
        self.assertFalse(by_vmid[207]["recommended"])
        self.assertTrue(by_vmid[206]["recommended"])

    def test_preflight_is_pure_and_classifies_actions(self):
        item = resource()
        config = site()
        before = json.dumps(config.to_dict(), sort_keys=True)
        preflight = build_preflight(
            item,
            config,
            guest=ready_guest(
                restricted_access=False,
                docker=False,
                compose_v2=False,
                lifecycle_wrapper=False,
                storage_ready=False,
                permissions_ready=False,
            ),
            pve_config={"features": "nesting=1"},
        )
        after = json.dumps(config.to_dict(), sort_keys=True)
        self.assertEqual(before, after)
        self.assertEqual(preflight["status"], "needs_prepare")
        self.assertGreaterEqual(preflight["summary"]["needs_prepare"], 6)

    def test_missing_lxc_features_are_manual_without_provider_permission(self):
        item = resource()
        preflight = build_preflight(
            item,
            site(),
            guest=ready_guest(),
            pve_config={"features": "keyctl=1"},
        )
        plan = build_preparation_plan(preflight, address="192.0.2.10")
        self.assertFalse(plan["executable"])
        self.assertFalse(plan["blockers"])
        self.assertTrue(any(item["id"] == "lxc_features" for item in plan["manual_steps"]))
        self.assertEqual(preflight["next_action"]["id"], "assisted_step")
        action = preflight["next_action"]["assisted_action"]
        self.assertEqual(action["kind"], "copy_paste")
        self.assertEqual(action["vmid"], 200)
        self.assertIn("pct config \"$vmid\"", action["command"])
        self.assertIn("pct set \"$vmid\" -features \"$current\"", action["command"])
        self.assertIn("Options → Features", " ".join(action["manual_alternative"]))
        with self.assertRaises(PreparationBlockedError):
            assert_preparation_authorized(item, site(), plan, plan["plan_id"])

    def test_missing_lxc_features_are_automatic_with_scoped_permissions(self):
        item = resource()
        preflight = build_preflight(
            item,
            site(),
            guest=ready_guest(),
            pve_config={"features": "fuse=1", "digest": "abc", "unprivileged": 1},
            provider_capabilities={
                "configure_lxc_features": True,
                "power_management": True,
            },
        )
        check = next(item for item in preflight["checks"] if item["id"] == "lxc_features")
        self.assertEqual(check["resolution"], "automatic")
        self.assertEqual(check["action"]["before"], "fuse=1")
        self.assertEqual(check["action"]["after"], "fuse=1,keyctl=1,nesting=1")
        plan = build_preparation_plan(preflight, address="192.0.2.10")
        self.assertTrue(plan["executable"])
        self.assertFalse(plan["manual_steps"])
        self.assertEqual(plan["actions"][0]["scope"], "proxmox")

    def test_feature_merge_preserves_existing_lxc_capabilities(self):
        self.assertEqual(
            merged_lxc_features("mount=nfs;cifs,fuse=1", unprivileged=False),
            "fuse=1,mount=nfs;cifs,nesting=1",
        )

    def test_assisted_feature_command_preserves_unknown_features_and_uses_resource_vmid(self):
        command = lxc_features_assisted_command(
            resource(237),
            require_keyctl=True,
        )
        syntax = subprocess.run(
            ["bash", "-n"],
            input=command,
            text=True,
            capture_output=True,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            state_path = temp_path / "features"
            state_path.write_text("fuse=1,mount=nfs;cifs,nesting=0\n", encoding="utf-8")
            pct_path = temp_path / "pct"
            pct_path.write_text(
                "#!/bin/sh\n"
                "test \"$2\" = 237 || exit 91\n"
                "case \"$1\" in\n"
                "  config) printf 'features: %s\\n' \"$(cat \"$PCC_TEST_FEATURES\")\" ;;\n"
                "  set) test \"$3\" = -features || exit 92; printf '%s\\n' \"$4\" > \"$PCC_TEST_FEATURES\" ;;\n"
                "  *) exit 93 ;;\n"
                "esac\n",
                encoding="utf-8",
            )
            pct_path.chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = f"{temp_dir}:{env['PATH']}"
            env["PCC_TEST_FEATURES"] = str(state_path)
            result = subprocess.run(
                ["bash", "-c", command],
                env=env,
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            merged = state_path.read_text(encoding="utf-8").strip().split(",")
            self.assertCountEqual(
                merged,
                ["fuse=1", "mount=nfs;cifs", "nesting=1", "keyctl=1"],
            )
        self.assertNotIn("115", command)

    def test_guest_bootstrap_is_manual_not_incompatibility(self):
        item = resource()
        preflight = build_preflight(
            item,
            site(),
            guest={},
            pve_config={"features": "nesting=1,keyctl=1", "unprivileged": 1},
        )
        access = next(item for item in preflight["checks"] if item["id"] == "restricted_access")
        self.assertEqual(access["resolution"], "manual")
        self.assertEqual(preflight["summary"]["blocker"], 0)
        self.assertGreater(preflight["summary"]["manual"], 0)
        self.assertEqual(preflight["next_action"]["id"], "temporary_access")
        self.assertEqual(preflight["next_action"]["title"], "Cal habilitar un accés temporal")
        self.assertEqual(preflight["next_action"]["primary_label"], "Generar instruccions")
        self.assertEqual(preflight["next_action"]["tone"], "attention")
        self.assertEqual(preflight["next_action"]["actor"], "user")
        deferred = [item for item in preflight["checks"] if item["status"] == "deferred"]
        self.assertEqual(len(deferred), 8)
        self.assertEqual(preflight["summary"]["deferred"], 8)
        self.assertTrue(all(item["depends_on"] == ["restricted_access"] for item in deferred))
        self.assertTrue(all(item["blocked_by"] == ["restricted_access"] for item in deferred))

    def test_accessible_guest_guides_to_preparation_plan_without_deferred_warnings(self):
        preflight = build_preflight(
            resource(),
            site(),
            guest=ready_guest(
                docker=False,
                compose_v2=False,
                lifecycle_wrapper=False,
                storage_ready=False,
                permissions_ready=False,
            ),
            pve_config={"features": "nesting=1,keyctl=1", "unprivileged": 1},
        )
        self.assertEqual(preflight["next_action"]["id"], "review_plan")
        self.assertEqual(preflight["summary"]["deferred"], 0)
        self.assertFalse(any(item["status"] == "warning" for item in preflight["checks"]))

    def test_inspection_validates_permissions_through_restricted_sudo(self):
        command = inspection_command()
        self.assertIn("permissions_ready=yes", command)
        self.assertIn("sudo -n /usr/local/sbin/controlcenter-install inventory", command)
        self.assertNotIn("test -f /etc/sudoers.d/proxmox-control-center", command)

    def test_exact_confirmation_is_required(self):
        item = resource(resource_type="qemu")
        preflight = build_preflight(
            item,
            site(),
            guest=ready_guest(docker=False),
        )
        plan = build_preparation_plan(preflight, address="192.0.2.10")
        self.assertTrue(plan["executable"])
        with self.assertRaises(ConfirmationRequiredError):
            assert_preparation_authorized(item, site(), plan, "yes")
        self.assertTrue(
            assert_preparation_authorized(item, site(), plan, plan["plan_id"])
        )

    def test_validation_is_required_before_managed_persistence(self):
        item = resource(resource_type="qemu")
        failed = build_preflight(
            item,
            site(),
            guest=ready_guest(compose_v2=False),
        )
        with self.assertRaises(PreparationBlockedError):
            managed_site_host(
                item,
                failed,
                address="192.0.2.10",
                credential_ref="credential:ssh/pve-a-qemu-200",
            )

        passed = build_preflight(item, site(), guest=ready_guest())
        host = managed_site_host(
            item,
            passed,
            address="192.0.2.10",
            credential_ref="credential:ssh/pve-a-qemu-200",
            now=123,
        )
        self.assertEqual(host.policy.mode, POLICY_MANAGED)
        self.assertTrue(host.install_placement_allowed)
        self.assertNotIn("secret", json.dumps(host.to_dict()).lower())
        self.assertEqual(host.managed_app_host["validated_at"], 123)

    def test_managed_host_persists_and_reloads_as_ready(self):
        item = resource(resource_type="qemu")
        passed = build_preflight(item, site(), guest=ready_guest())
        host = managed_site_host(
            item,
            passed,
            address="192.0.2.10",
            credential_ref="credential:ssh/pve-a-qemu-200",
            now=123,
        )
        config = site().with_host(host)
        with tempfile.TemporaryDirectory() as directory:
            save_site_config(config, root=directory)
            loaded = load_persistent_site_config(root=directory, create=False)
        self.assertEqual(loaded.status, "valid")
        self.assertEqual(len(loaded.config.install_placement_hosts("docker")), 1)
        self.assertEqual(
            loaded.config.hosts[0].managed_app_host["resource"]["node"],
            "pve-a",
        )

    def test_identity_is_generic_and_node_scoped(self):
        first = resource(200, node="pve-a")
        second = resource(200, node="pve-b")
        self.assertNotEqual(resource_identity(first), resource_identity(second))
        serialized = json.dumps(build_candidates([first, second], site()))
        self.assertNotIn("113", serialized)
        self.assertNotIn("192.168.", serialized)

    def test_runtime_uses_verified_repository_and_no_docker_group_shortcut(self):
        from app.managed_host_runtime import (
            apply_preparation_with_private_key,
            cleanup_bootstrap_with_private_key,
            lxc_bootstrap_command,
            preparation_script,
            rollback_preparation_with_bootstrap_key,
        )

        script = preparation_script("ssh-ed25519 AAAA test", "/srv/pcc/apps")
        self.assertIn("9DC858229FC7DD38854AE2D88D81803C0EBFCD88", script)
        self.assertNotIn("curl | sh", script)
        self.assertNotIn("usermod -aG docker", script)
        self.assertIn("/etc/sudoers.d/proxmox-control-center", script)
        adoption = preparation_script(
            "ssh-ed25519 AAAA test", "/srv/pcc/apps", adopt_existing_runtime=True
        )
        self.assertIn("adopt_existing_runtime=yes", adoption)
        self.assertIn('if [ "$adopt_existing_runtime" = no ]; then', adoption)
        self.assertIn("PCC_HOST_MODE=adopt_existing_runtime", adoption)
        self.assertIn('if [ "$adopt_existing_runtime" = yes ]; then', adoption)
        self.assertNotIn("usermod -aG docker", adoption)
        wrapper = (
            Path(__file__).resolve().parents[1]
            / "app/assets/controlcenter-install"
        ).read_text(encoding="utf-8")
        self.assertIn('"$action" = "inventory"', wrapper)
        self.assertIn('"$action" = "cleanup-bootstrap"', wrapper)
        self.assertIn("userdel -r pcc-bootstrap", wrapper)
        self.assertIn("groupdel pcc-bootstrap", wrapper)
        self.assertNotIn("userdel -r pcc-bootstrap", script)
        self.assertIn("project-action)", wrapper)
        bootstrap = lxc_bootstrap_command(200, "ssh-ed25519 AAAA test")
        self.assertIn("pct exec 200", bootstrap)
        self.assertIn("pcc-bootstrap", bootstrap)
        self.assertIn("NOPASSWD: /bin/sh -s", bootstrap)
        self.assertIn("/proc/[0-9]*/status", bootstrap)
        self.assertIn('useradd --system --uid "$bootstrap_uid"', bootstrap)
        self.assertIn("userdel -f -r pcc-bootstrap", wrapper)
        self.assertNotIn("pkill", wrapper)
        self.assertNotIn("killall", wrapper)
        self.assertNotIn("curl | sh", bootstrap)

        with patch(
            "app.managed_host_runtime._run_private_script",
            return_value="prepared",
        ) as prepare_call:
            result = apply_preparation_with_private_key(
                {"address": "host", "port": 22},
                "bootstrap-private",
                "known-hosts",
                "ssh-ed25519 permanent-public",
                "/srv/pcc/apps",
            )
        self.assertEqual(result, "prepared")
        prepare_call.assert_called_once()
        with patch(
            "app.managed_host_runtime.run_with_private_key",
            return_value="clean",
        ) as cleanup_call:
            cleanup_bootstrap_with_private_key(
                {"address": "host", "port": 22},
                "permanent-private",
                "known-hosts",
            )
        self.assertEqual(
            cleanup_call.call_args.args[4],
            "sudo -n /usr/local/sbin/controlcenter-install cleanup-bootstrap",
        )
        with patch(
            "app.managed_host_runtime._run_private_script",
            return_value="rolled-back",
        ) as rollback_call:
            rollback_preparation_with_bootstrap_key(
                {"address": "host", "port": 22},
                "bootstrap-private",
                "known-hosts",
                "ssh-ed25519 permanent-public",
                "/srv/pcc/apps",
            )
        self.assertEqual(rollback_call.call_args.args[1], "pcc-bootstrap")
        self.assertEqual(rollback_call.call_args.args[2], "bootstrap-private")
        self.assertIn(
            "/etc/sudoers.d/proxmox-control-center",
            rollback_call.call_args.args[4],
        )

    def test_automatic_proxmox_identity_has_lxc_option_permission_only(self):
        from app.proxmox_bootstrap import PCC_PRIVILEGES

        self.assertIn("VM.Config.Options", PCC_PRIVILEGES)
        self.assertNotIn("VM.GuestAgent.Unrestricted", PCC_PRIVILEGES)
        self.assertNotIn("Administrator", PCC_PRIVILEGES)

    def test_preparation_is_confirmed_idempotent_and_validated_before_register(self):
        item = resource(resource_type="qemu")
        initial = build_preflight(item, site(), guest=ready_guest(docker=False))
        plan = build_preparation_plan(initial, address="192.0.2.10")
        calls = []
        registered = []
        session = {
            "id": "prepare-test",
            "status": "created",
            "progress": new_progress(),
            "console": [],
            "error": None,
        }

        async def apply_action(action):
            calls.append(action["id"])
            return action["id"] not in calls[:-1]

        async def validate():
            calls.append("validate")
            return build_preflight(item, site(), guest=ready_guest())

        async def register(postflight):
            self.assertTrue(postflight["ready"])
            registered.append(True)
            return {"id": resource_identity(item), "policy": "managed"}

        async def rollback(applied):
            return {"ok": True, "applied": applied}

        async def changed(_session):
            serialized = json.dumps(_session)
            self.assertNotIn("TEMPORARY_PASSWORD", serialized)

        asyncio.run(run_preparation(
            session,
            resource=item,
            site_config=site(),
            plan=plan,
            confirmation=plan["plan_id"],
            apply_action=apply_action,
            validate=validate,
            register=register,
            rollback=rollback,
            on_change=changed,
        ))
        self.assertEqual(session["status"], "completed")
        self.assertEqual(calls[-1], "validate")
        self.assertEqual(registered, [True])
        self.assertTrue(all(item["status"] == "completed" for item in session["progress"]))

    def test_failed_post_validation_rolls_back_and_never_registers(self):
        item = resource(resource_type="qemu")
        initial = build_preflight(item, site(), guest=ready_guest(docker=False))
        plan = build_preparation_plan(initial, address="192.0.2.10")
        registered = []
        rolled_back = []
        session = {"id": "prepare-fail", "status": "created", "progress": new_progress()}

        async def apply_action(action):
            return True

        async def validate():
            return initial

        async def register(postflight):
            registered.append(postflight)

        async def rollback(applied):
            rolled_back.extend(applied)
            return {"ok": True}

        async def changed(_session):
            pass

        asyncio.run(run_preparation(
            session,
            resource=item,
            site_config=site(),
            plan=plan,
            confirmation=plan["plan_id"],
            apply_action=apply_action,
            validate=validate,
            register=register,
            rollback=rollback,
            on_change=changed,
        ))
        self.assertEqual(session["status"], "failed")
        self.assertFalse(registered)
        self.assertTrue(rolled_back)
        self.assertTrue(any(item["status"] == "failed" for item in session["progress"]))


if __name__ == "__main__":
    unittest.main()

class ManagedAppHostAdoptionTests(unittest.TestCase):
    def test_prepared_host_low_space_preserves_mode_and_requires_runtime(self):
        for overrides, expected in [
            ({}, "warning"), ({"docker": False}, "blocker"),
            ({"compose_v2": False}, "blocker"), ({"storage_ready": False}, "blocker"),
            ({"host_mode": ""}, "blocker"), ({"free_bytes": 10 * 1024 ** 3}, "ok"),
        ]:
            with self.subTest(overrides=overrides):
                guest = ready_guest(host_mode="prepare_host", free_bytes=9 * 1024 ** 3)
                guest.update(overrides)
                result = build_preflight(resource(213), site(), guest=guest,
                                         pve_config={"features": "nesting=1"})
                self.assertEqual(result["mode"], "prepare_host")
                check = next(c for c in result["checks"] if c["id"] == "free_space")
                self.assertEqual(check["status"], expected)
                if expected == "warning":
                    self.assertEqual(result["summary"]["blocker"], 0)

    def test_existing_docker_host_with_low_space_is_adoptable_without_storage_changes(self):
        item = resource(213)
        preflight = build_preflight(
            item,
            site(),
            guest=ready_guest(
                restricted_access=False,
                lifecycle_wrapper=False,
                permissions_ready=False,
                storage_ready=False,
                free_bytes=6 * 1024 ** 3,
            ),
            pve_config={"features": "nesting=1"},
        )
        self.assertEqual(preflight["mode"], "adopt_existing_runtime")
        free = next(c for c in preflight["checks"] if c["id"] == "free_space")
        storage = next(c for c in preflight["checks"] if c["id"] == "storage")
        self.assertEqual(free["status"], "warning")
        self.assertEqual(free["resolution"], "ready")
        self.assertEqual(storage["status"], "warning")
        self.assertEqual(storage["resolution"], "ready")
        self.assertEqual(preflight["summary"]["blocker"], 0)

        plan = build_preparation_plan(preflight, address="192.0.2.13")
        self.assertEqual(plan["mode"], "adopt_existing_runtime")
        ids = [action["id"] for action in plan["actions"]]
        self.assertNotIn("runtime_dependencies", ids)
        self.assertNotIn("docker", ids)
        self.assertNotIn("compose", ids)
        self.assertNotIn("storage", ids)

    def test_adopted_host_is_managed_and_allows_install_placement(self):
        item = resource(214, resource_type="qemu")
        preflight = build_preflight(
            item,
            site(),
            guest=ready_guest(storage_ready=False, free_bytes=6 * 1024 ** 3),
        )
        self.assertTrue(preflight["ready"])
        host = managed_site_host(
            item,
            preflight,
            address="192.0.2.14",
            credential_ref="credential:ssh/test",
        )
        self.assertEqual(host.policy.mode, POLICY_MANAGED)
        self.assertNotIn("managed_storage", host.capabilities)
        self.assertTrue(host.install_placement_allowed)

    def test_partial_legacy_adoption_with_empty_storage_remains_adoptable(self):
        item = resource()
        preflight = build_preflight(
            item,
            site(),
            guest=ready_guest(
                host_mode=None,
                storage_ready=True,
                storage_empty=True,
                free_bytes=6 * 1024 ** 3,
            ),
        )
        self.assertEqual(preflight["mode"], "adopt_existing_runtime")
        free = next(c for c in preflight["checks"] if c["id"] == "free_space")
        self.assertEqual(free["status"], "warning")
        self.assertTrue(preflight["ready"])

    def test_adoption_marker_keeps_mode_after_a_storage_directory_exists(self):
        item = resource(215)
        preflight = build_preflight(
            item,
            site(),
            guest=ready_guest(
                host_mode="adopt_existing_runtime",
                storage_ready=True,
                free_bytes=6 * 1024 ** 3,
            ),
            pve_config={"features": "nesting=1"},
        )
        self.assertEqual(preflight["mode"], "adopt_existing_runtime")
        self.assertTrue(preflight["ready"])
        free = next(c for c in preflight["checks"] if c["id"] == "free_space")
        self.assertEqual(free["status"], "warning")

class ManagedAdoptedCandidateRegressionTests(unittest.TestCase):
    def test_adopted_ready_host_is_managed_and_installable_without_precreated_storage(self):
        item = resource(resource_type="lxc")
        adopted_preflight = build_preflight(
            item,
            site(),
            guest={**ready_guest(), "host_mode": "adopt_existing_runtime"},
        )
        host = managed_site_host(
            item,
            adopted_preflight,
            address="192.0.2.10",
            credential_ref="credential:ssh/adopted",
            now=123,
        )
        self.assertTrue(host.install_placement_allowed)
        candidates = build_candidates([item], site().with_host(host))
        self.assertEqual(candidates[0]["classification"], "managed")
        self.assertTrue(candidates[0]["selectable"])
