import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from default_deployer.docker_runner import DockerComposeRunner
from default_deployer.transaction import TransactionError

class DockerRunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "compose.yml").write_text("services: {}\n")
        self.runner = DockerComposeRunner("example")

    @patch("default_deployer.docker_runner.subprocess.run")
    def test_stop_uses_no_down(self, run):
        run.return_value = SimpleNamespace(returncode=0)
        self.runner.stop(self.root)
        self.assertEqual(run.call_args.args[0][-1], "stop")

    @patch("default_deployer.docker_runner.subprocess.run")
    def test_start_disables_build(self, run):
        run.return_value = SimpleNamespace(returncode=0)
        self.assertTrue(self.runner.start(self.root))
        self.assertEqual(run.call_args.args[0][-3:], ["-d", "--no-build", "--no-recreate"])

    def test_health_fails_closed(self):
        self.assertFalse(self.runner.health(self.root))

    def test_missing_compose(self):
        (self.root / "compose.yml").unlink()
        with self.assertRaises(TransactionError):
            self.runner.stop(self.root)

if __name__ == "__main__":
    unittest.main()
