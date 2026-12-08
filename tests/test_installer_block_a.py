import json
import unittest
from unittest.mock import patch
from installer import proxmox_bootstrap as b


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
