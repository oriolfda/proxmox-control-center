import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from default_deployer.docker_test_runner import DockerTestRunner
from default_deployer.recovery import assess_recovery
from default_deployer.test_coordinator import run_disposable_operation
from default_deployer.transaction import TransactionError

class FakeDocker:
    def __init__(self, fail_new=False):
        self.commands = []
        self.fail_new = fail_new

    def __call__(self, command, **kwargs):
        self.commands.append(command)
        action = command[command.index("-f") + 2:]
        if action[:1] == ["ps"]:
            unhealthy = self.fail_new and (Path(kwargs["cwd"]) / "version.txt").read_text() == "v2"
            return SimpleNamespace(returncode=0, stdout=json.dumps([
                {"State": "running", "Health": "unhealthy" if unhealthy else "healthy"}]))
        return SimpleNamespace(returncode=0, stdout="")

class DockerRunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state = self.root / "state"
        self.state.mkdir(mode=0o700)
        self.dest = self.root / "app"
        self.dest.mkdir()
        (self.dest / "compose.yaml").write_text("services:\n  app:\n    image: nginx:alpine\n")
        (self.dest / "version.txt").write_text("v1")
        (self.dest / "data").mkdir()
        (self.dest / "data" / "db").write_text("persistent")
        self.source = self.root / "source"
        self.source.mkdir()
        (self.source / "compose.yaml").write_text("services:\n  app:\n    image: nginx:alpine\n")
        (self.source / "version.txt").write_text("v2")

    def runner(self, fake):
        return DockerTestRunner(self.root, "pcc-test-fixture", execute=True, command_runner=fake)

    def deploy(self, fake):
        return run_disposable_operation(self.state, "fixture", "qa", "operation_0001",
                                        "a" * 40, self.source, self.dest, ["data"],
                                        self.runner(fake), execute=True)

    def test_opt_in_and_project_restrictions(self):
        with self.assertRaises(TransactionError):
            DockerTestRunner(self.root, "pcc-test-fixture")
        with self.assertRaises(TransactionError):
            DockerTestRunner(self.root, "production", execute=True)

    def test_mocked_compose_success(self):
        fake = FakeDocker()
        self.assertEqual(self.deploy(fake).state, "deployed")
        self.assertEqual((self.dest / "version.txt").read_text(), "v2")
        self.assertEqual((self.dest / "data" / "db").read_text(), "persistent")
        self.assertTrue(any("up" in cmd for cmd in fake.commands))
        self.assertEqual(assess_recovery(self.state, "fixture", "qa")["last_state"], "healthy")

    def test_mocked_compose_rollback(self):
        fake = FakeDocker(fail_new=True)
        with self.assertRaises(TransactionError):
            self.deploy(fake)
        self.assertEqual((self.dest / "version.txt").read_text(), "v1")
        self.assertEqual((self.dest / "data" / "db").read_text(), "persistent")
        self.assertEqual(assess_recovery(self.state, "fixture", "qa")["last_state"], "rolled_back")

    def test_compose_required(self):
        (self.dest / "compose.yaml").unlink()
        with self.assertRaises(TransactionError):
            self.runner(FakeDocker()).stop(self.dest)

if __name__ == "__main__":
    unittest.main()
