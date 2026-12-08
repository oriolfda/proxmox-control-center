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
            run.assert_called_once_with("pct", "exec", 123, "--", "test", "!", "-e", b.DEST, capture=True)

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
