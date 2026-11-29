import os,tempfile,unittest
from unittest.mock import patch
from app.deployer_git_services import save,services,credentials_for

class GitInfrastructureTests(unittest.TestCase):
    def test_service_without_credentials(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ,{"PCC_DEPLOYER_CONFIG_FILE":root+"/config.json"}):
            save({"id":"forgejo","url":"ssh://git@example.org:2222"})
            self.assertEqual(services()["forgejo"]["identities"],{})
            with self.assertRaises(ValueError):
                credentials_for("ssh://git@example.org:2222/org/repo.git","test-lab")
