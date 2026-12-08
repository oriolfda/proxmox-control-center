import json
import unittest
from unittest.mock import patch
from installer import proxmox_bootstrap as b

class BootstrapTests(unittest.TestCase):
    def test_all_prompt_translations(self):
        for values in b.WORDS.values():
            self.assertEqual(len(values), len(b.LANGS))
            self.assertTrue(all(values))

    def test_empty_selection_fails(self):
        with self.assertRaises(RuntimeError):
            b.choose("select", [])

    def test_invalid_selection_fails(self):
        with patch("builtins.input", return_value="0"):
            with self.assertRaises(ValueError):
                b.choose("select", ["one"])

    def test_integer_validation(self):
        with patch("builtins.input", return_value="65536"):
            with self.assertRaises(ValueError):
                b.integer("port", 0, 0, 65535)

    def test_existing_ct_transport(self):
        with patch.object(b, "run") as run:
            b.ct(123, "test", "!", "-e", b.DEST)
            run.assert_called_once_with("pct", "exec", 123, "--", "env", "LC_ALL=C", "LANG=C", "LANGUAGE=C", "test", "!", "-e", b.DEST, capture=True)

    def test_static_network(self):
        with patch.object(b, "ask", side_effect=["2", "192.0.2.10/24", "192.0.2.1"]):
            self.assertEqual(b.network_config("vmbr0"), "name=eth0,bridge=vmbr0,ip=192.0.2.10/24,gw=192.0.2.1")

    def test_static_gateway_outside_subnet_rejected(self):
        with patch.object(b, "ask", side_effect=["2", "192.0.2.10/24", "198.51.100.1"]):
            with self.assertRaises(ValueError):
                b.network_config("vmbr0")

    def test_dhcp(self):
        with patch.object(b, "ask", return_value="1"):
            self.assertEqual(b.network_config("vmbr0"), "name=eth0,bridge=vmbr0,ip=dhcp")

    def test_template_filter(self):
        self.assertTrue(b.debian_template("local:vztmpl/debian-12-standard_12.7-1_amd64.tar.zst"))
        self.assertTrue(b.debian_template("debian-13-standard_13.1-1_amd64.tar.zst"))
        self.assertFalse(b.debian_template("debian-11-standard_11.1-1_amd64.tar.zst"))
        self.assertFalse(b.debian_template("ubuntu-24.04-standard_amd64.tar.zst"))

    def test_ipv4_filter(self):
        self.assertTrue(b.usable_ipv4("192.0.2.1"))
        for ip in ("127.0.0.1", "169.254.1.1", "::1", "0.0.0.0"):
            self.assertFalse(b.usable_ipv4(ip))

    def test_existing_docker_not_replaced(self):
        with patch.object(b, "verify_debian", return_value="bookworm"), patch.object(b, "docker_absent", return_value=False), patch.object(b, "ct") as ct:
            with self.assertRaises(RuntimeError):
                b.prepare_docker(123)
            ct.assert_not_called()

    def test_resume_rejects_foreign_marker(self):
        import subprocess
        failure = subprocess.CalledProcessError(1, ["test"])
        with patch.object(b, "ct", side_effect=[failure, "", "", '{"owner":"other"}']):
            with self.assertRaises(RuntimeError):
                b.read_resume(123)

    def test_resume_uses_pinned_source(self):
        import subprocess
        import json
        state = {"owner": "pcc-bootstrap-v1", "sha": "a"*40, "port": 8080, "phase": "deploy"}
        with patch.object(b, "ct", side_effect=[subprocess.CalledProcessError(1, ["test"]), "", "", json.dumps(state)]):
            self.assertEqual(b.read_resume(123), state)

    def test_completed_install_is_not_redeployed(self):
        import subprocess
        import json
        state = {"owner": "pcc-bootstrap-v1", "sha": "a"*40, "port": 8080, "phase": "complete"}
        with patch.object(b, "ct", side_effect=[subprocess.CalledProcessError(1, ["test"]), "", "", json.dumps(state)]):
            with self.assertRaises(RuntimeError):
                b.read_resume(123)

class InstallerBlockATests(unittest.TestCase):
    def test_confirm(self):
        for answer in ("y", "yes", "sí", "si", "sim", "bai"):
            with patch("builtins.input", side_effect=["?", answer]):
                self.assertTrue(b.confirm_plan())
        for answer in ("", "no", "non", "ez"):
            with patch("builtins.input", return_value=answer):
                self.assertFalse(b.confirm_plan())

    def test_ct_addresses(self):
        links = [{"ifname": name, "addr_info": [{"local": ip}]}
                 for name, ip in [("eth0", "172.20.1.2"),
                                  ("eth1", "192.168.1.2"),
                                  ("docker0", "172.17.0.1")]]
        with patch.object(b, "run", return_value="net0: name=eth0,bridge=vmbr0\nnet1: name=eth1,bridge=vmbr1"), patch.object(b, "ct", return_value=json.dumps(links)):
            self.assertEqual(b.ct_addresses(100), ["172.20.1.2", "192.168.1.2"])

    def test_storage(self):
        row = {"storage": "test", "type": "lvmthin", "avail": 10 * 1024**3, "total": 20 * 1024**3}
        with patch("builtins.print") as output:
            b.check_storage(row, 8)
            output.assert_any_call(b.tr("thin_warning"))
            with self.assertRaises(RuntimeError):
                b.check_storage(row, 16)

    def test_absent_docker_not_executed(self):
        with patch.object(b, "ct", return_value="") as command:
            self.assertFalse(b.docker_ready(100))
            self.assertEqual(command.call_count, 1)

    def test_locale(self):
        with patch.object(b.subprocess, "run") as run:
            b.run("true")
            self.assertEqual(run.call_args.kwargs["env"]["LC_ALL"], "C")
        with patch.object(b, "run") as run:
            b.ct(100, "true")
            self.assertIn("LC_ALL=C", run.call_args.args)

    def test_projected_thin_allocation(self):
        gib = 1024**3
        row = {"storage": "test", "type": "lvmthin", "avail": 10*gib, "total": 20*gib}
        volumes = [{"vg_name": "vg", "lv_name": name, "pool_lv": pool, "lv_size": str(size*gib)}
                   for name, pool, size in [("pool", "", 20), ("vm-a", "pool", 40),
                                            ("vm-b", "pool", 30), ("other", "otherpool", 99)]]
        with patch.object(b, "api", return_value={"vgname": "vg", "thinpool": "pool"}), patch.object(b, "run", return_value=json.dumps({"report": [{"lv": volumes}]})), patch("builtins.print") as output:
            b.check_storage(row, 8, "node")
            output.assert_any_call("vg/pool: 70.00 + 8 = 78.00 GiB / 20.00 GiB (390.0%)")

    def test_thin_allocation_unavailable(self):
        row = {"storage": "test", "type": "lvmthin", "avail": 10*1024**3, "total": 20*1024**3}
        with patch.object(b, "api", return_value={}), patch("builtins.print") as output:
            b.check_storage(row, 8, "node")
            output.assert_any_call(b.tr("thin_unknown"))


class OriginAndRepoTests(unittest.TestCase):
    def test_origin_requires_unique_direct_route(self):
        for routes, expected in (
            ([{"prefsrc": "192.0.2.1"}], "https://192.0.2.1:8006"),
            ([{"prefsrc": "192.0.2.1", "gateway": "192.0.2.254"}], ""),
            ([{"prefsrc": "127.0.0.1"}], ""),
            ([{"prefsrc": "192.0.2.10"}], ""),
            ([], ""),
        ):
            with self.subTest(routes=routes), patch.object(b, "ct_addresses", return_value=["192.0.2.10"]), patch.object(b, "run", return_value=json.dumps(routes)):
                self.assertEqual(b.proxmox_origin_url(100), expected)

    def test_origin_rejects_multiple_sources(self):
        with patch.object(b, "ct_addresses", return_value=["192.0.2.10", "198.51.100.10"]), patch.object(b, "run", side_effect=[json.dumps([{"prefsrc": "192.0.2.1"}]), json.dumps([{"prefsrc": "198.51.100.1"}])]):
            self.assertEqual(b.proxmox_origin_url(100), "")

    def test_origin_detection_failure_is_optional(self):
        with patch.object(b, "ct_addresses", side_effect=b.subprocess.CalledProcessError(1, ["pct"])):
            self.assertEqual(b.proxmox_origin_url(100), "")

    def test_existing_apt_file_blocks_install(self):
        with patch.object(b, "ct", side_effect=b.subprocess.CalledProcessError(1, ["test"])) as command:
            with self.assertRaises(RuntimeError) as error:
                b.check_docker_repo(100)
            self.assertIn("/etc/apt/sources.list.d/pcc-docker.list", str(error.exception))
            self.assertEqual(command.call_count, 1)
