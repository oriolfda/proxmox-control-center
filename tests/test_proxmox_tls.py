import os
import ssl
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.proxmox_tls import proxmox_verify


class ProxmoxTrustTests(unittest.TestCase):
    def test_persistent_ca_is_additive_and_scoped(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, PCC_SITE_CONFIG_DIR=tmp):
            ca = Path(tmp) / "proxmox-ca.pem"
            self.assertIs(proxmox_verify(True), True)
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                            "-subj", "/CN=Test CA", "-addext", "basicConstraints=critical,CA:TRUE",
                            "-keyout", str(Path(tmp) / "key"), "-out", str(ca)],
                           check=True, capture_output=True)
            der = ssl.PEM_cert_to_DER_cert(ca.read_text())
            context = proxmox_verify(True)
            self.assertTrue(context.check_hostname)
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
            roots = context.get_ca_certs(binary_form=True)
            self.assertIn(der, roots)
            self.assertGreater(len(roots), 1)
            self.assertNotIn(der, ssl.create_default_context().get_ca_certs(binary_form=True))
            ca.write_text("invalid")
            with self.assertRaises(ssl.SSLError):
                proxmox_verify(True)
            self.assertIs(proxmox_verify(False), False)
