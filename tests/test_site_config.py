import atexit
import json
import os
import shutil
import tempfile
import unittest

_TEST_SITE_CONFIG_DIR = tempfile.mkdtemp(
    prefix="pcc-site-config-import-"
)
os.environ.setdefault("PCC_SITE_CONFIG_DIR", _TEST_SITE_CONFIG_DIR)
atexit.register(
    shutil.rmtree,
    _TEST_SITE_CONFIG_DIR,
    ignore_errors=True,
)

from app.install_planner import build_install_plan
from app.site_config import (
    HostPolicy,
    POLICY_LIMITED,
    POLICY_MANAGED,
    POLICY_READONLY,
    SITE_CONFIG_FILENAME,
    SITE_CONFIG_SCHEMA_VERSION,
    SiteConfig,
    SiteHost,
    empty_site_config,
    load_site_config,
    save_site_config,
    uriester_bootstrap_site_config,
)


class SiteConfigTests(unittest.TestCase):
    def test_fresh_install_creates_empty_persistent_site_config(self):
        with tempfile.TemporaryDirectory() as directory:
            result = load_site_config(root=directory)

            self.assertEqual(result.status, "fresh")
            self.assertEqual(result.config.hosts, ())
            self.assertEqual(result.config.providers, {})
            self.assertEqual(result.config.schema_version, 1)

            path = os.path.join(directory, SITE_CONFIG_FILENAME)
            self.assertTrue(os.path.isfile(path))

            with open(path, "r", encoding="utf-8") as handle:
                data = json.dumps(
                    json.load(handle),
                    sort_keys=True,
                )

            for forbidden in (
                "CT110",
                "CT111",
                "CT112",
                "CT113",
                "192.168.0.",
                "/apps/uriester-managed",
                "/mnt/nvme2-apps",
                "/opt/uriester-managed-storage",
                "PVE_TOKEN_SECRET",
                "PVE_TOKEN_ID",
                "root_password",
                "password",
                "PRIVATE=",
            ):
                self.assertNotIn(forbidden, data)

    def test_persistent_site_config_survives_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            config = SiteConfig(
                site_id="persisted",
                hosts=(
                    SiteHost(
                        id="host-without-vmid",
                        provider="docker",
                        host_type="ssh-host",
                        display_name="external",
                        addresses=("10.20.30.40",),
                        policy=HostPolicy(POLICY_READONLY),
                    ),
                ),
            )

            save_site_config(config, root=directory)
            result = load_site_config(root=directory)

            self.assertEqual(result.status, "valid")
            self.assertEqual(result.config.site_id, "persisted")
            self.assertEqual(result.config.hosts[0].id, "host-without-vmid")
            self.assertIsNone(result.config.hosts[0].vmid)

    def test_schema_version_is_serialized(self):
        data = empty_site_config().to_dict()

        self.assertEqual(
            data["schema_version"],
            SITE_CONFIG_SCHEMA_VERSION,
        )

    def test_unknown_schema_is_rejected_explicitly(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, SITE_CONFIG_FILENAME)
            os.makedirs(directory, exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(
                    {
                        "schema_version": 999,
                        "site_id": "future",
                        "hosts": [],
                        "providers": {},
                    },
                    handle,
                )

            result = load_site_config(root=directory)

            self.assertEqual(result.status, "unsupported_schema")
            self.assertTrue(os.path.isfile(path))
            self.assertIn("Unsupported", result.error)

    def test_corrupt_json_is_not_replaced_silently(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, SITE_CONFIG_FILENAME)
            os.makedirs(directory, exist_ok=True)
            original = '{"schema_version":'
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(original)

            result = load_site_config(root=directory)

            self.assertEqual(result.status, "invalid")
            with open(path, "r", encoding="utf-8") as handle:
                self.assertEqual(handle.read(), original)

    def test_uriester_bootstrap_requires_explicit_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            fresh = load_site_config(root=directory)
            compat = load_site_config(
                mode="uriester-bootstrap",
                root=directory,
            )

            self.assertEqual(fresh.config.hosts, ())
            self.assertEqual(
                {host.vmid for host in compat.config.hosts},
                {110, 111, 112, 113},
            )
            self.assertEqual(compat.status, "compatibility_bootstrap")

    def test_legacy_docker_hosts_empty_for_fresh_config(self):
        self.assertEqual(empty_site_config().legacy_docker_hosts(), [])

    def test_can_represent_more_than_four_hosts(self):
        config = SiteConfig(
            site_id="many-hosts",
            hosts=tuple(
                SiteHost(
                    id=f"host-{index}",
                    provider="docker",
                    host_type="lxc",
                    display_name=f"host-{index}",
                    vmid=200 + index,
                    addresses=(f"10.0.0.{index}",),
                    policy=HostPolicy(POLICY_MANAGED),
                )
                for index in range(1, 6)
            ),
        )

        self.assertEqual(len(config.hosts), 5)

    def test_host_identity_does_not_require_vmid(self):
        host = SiteHost(
            id="external-docker-host",
            provider="docker",
            host_type="ssh-host",
            display_name="external",
            addresses=("10.10.10.10",),
            policy=HostPolicy(POLICY_READONLY),
        )

        self.assertEqual(host.id, "external-docker-host")
        self.assertIsNone(host.vmid)

    def test_valid_host_policies(self):
        self.assertEqual(HostPolicy(POLICY_MANAGED).mode, POLICY_MANAGED)
        self.assertEqual(HostPolicy(POLICY_LIMITED).mode, POLICY_LIMITED)
        self.assertEqual(HostPolicy(POLICY_READONLY).mode, POLICY_READONLY)

    def test_unknown_policy_is_rejected(self):
        with self.assertRaises(ValueError):
            HostPolicy("trusted")

    def test_uriester_ct113_equivalent_is_readonly(self):
        config = uriester_bootstrap_site_config()
        immich = next(host for host in config.hosts if host.vmid == 113)

        self.assertEqual(immich.display_name, "immich")
        self.assertEqual(immich.policy.mode, POLICY_READONLY)
        self.assertFalse(immich.install_placement_allowed)

    def test_readonly_is_not_install_placement_eligible(self):
        host = SiteHost(
            id="readonly-host",
            provider="docker",
            host_type="lxc",
            display_name="readonly",
            vmid=301,
            addresses=("10.0.0.31",),
            capabilities=("docker",),
            policy=HostPolicy(POLICY_READONLY),
        )

        config = SiteConfig(site_id="readonly", hosts=(host,))

        self.assertEqual(config.install_placement_hosts("docker"), [])

    def test_limited_is_not_install_placement_eligible(self):
        host = SiteHost(
            id="limited-host",
            provider="docker",
            host_type="lxc",
            display_name="limited",
            vmid=302,
            addresses=("10.0.0.32",),
            capabilities=("docker",),
            policy=HostPolicy(POLICY_LIMITED),
        )

        config = SiteConfig(site_id="limited", hosts=(host,))

        self.assertEqual(config.install_placement_hosts("docker"), [])

    def test_managed_can_be_install_placement_eligible(self):
        host = SiteHost(
            id="managed-host",
            provider="docker",
            host_type="lxc",
            display_name="managed",
            vmid=303,
            addresses=("10.0.0.33",),
            capabilities=("docker",),
            policy=HostPolicy(POLICY_MANAGED),
        )

        config = SiteConfig(site_id="managed", hosts=(host,))

        self.assertEqual(config.install_placement_hosts("docker"), [host])

    def test_planner_excludes_limited_and_readonly_hosts(self):
        config = SiteConfig(
            site_id="planner-policy",
            hosts=(
                SiteHost(
                    id="managed-host",
                    provider="docker",
                    host_type="lxc",
                    display_name="managed",
                    vmid=401,
                    addresses=("10.0.0.41",),
                    capabilities=("docker",),
                    policy=HostPolicy(POLICY_MANAGED),
                ),
                SiteHost(
                    id="limited-host",
                    provider="docker",
                    host_type="lxc",
                    display_name="limited",
                    vmid=402,
                    addresses=("10.0.0.42",),
                    capabilities=("docker",),
                    policy=HostPolicy(POLICY_LIMITED),
                ),
                SiteHost(
                    id="readonly-host",
                    provider="docker",
                    host_type="lxc",
                    display_name="readonly",
                    vmid=403,
                    addresses=("10.0.0.43",),
                    capabilities=("docker",),
                    policy=HostPolicy(POLICY_READONLY),
                ),
            ),
        )

        plan = build_install_plan(
            {"catalog_name": "demo", "categories": []},
            config.legacy_docker_hosts(),
            requirements={"capabilities": [], "configuration": []},
        )

        self.assertEqual(plan["recommended_target"]["vmid"], 401)
        self.assertEqual(
            [item["vmid"] for item in plan["placement_candidates"]],
            [401],
        )
        self.assertEqual(
            sorted(item["vmid"] for item in plan["excluded_targets"]),
            [402, 403],
        )

    def test_site_config_serialization_contains_no_known_secret_values(self):
        config = uriester_bootstrap_site_config()
        data = json.dumps(config.to_dict(), sort_keys=True)

        self.assertNotEqual(
            config.provider_config("docker")["credential_ref"],
            config.provider_config("proxmox")["network_ssh"][
                "credential_ref"
            ],
        )

        for forbidden in (
            "PVE_TOKEN_SECRET",
            "PVE_TOKEN_ID",
            "root_password",
            "password",
            "PRIVATE=",
        ):
            self.assertNotIn(forbidden, data)

    def test_uriester_bootstrap_reproduces_baseline_hosts(self):
        config = uriester_bootstrap_site_config()
        hosts = {
            host.vmid: host
            for host in config.hosts
        }

        self.assertEqual(set(hosts), {110, 111, 112, 113})
        self.assertEqual(hosts[110].display_name, "infra")
        self.assertEqual(hosts[110].primary_address, "192.168.0.215")
        self.assertEqual(hosts[111].display_name, "webapps")
        self.assertEqual(hosts[111].primary_address, "192.168.0.216")
        self.assertEqual(
            hosts[111].managed_storage_root,
            "/apps/uriester-managed",
        )
        self.assertEqual(hosts[112].display_name, "media")
        self.assertEqual(hosts[112].primary_address, "192.168.0.217")
        self.assertEqual(
            hosts[112].managed_storage_root,
            "/mnt/nvme2-apps",
        )
        self.assertEqual(hosts[113].display_name, "immich")
        self.assertEqual(hosts[113].primary_address, "192.168.0.218")
        self.assertEqual(hosts[113].policy.mode, POLICY_READONLY)


if __name__ == "__main__":
    unittest.main()
