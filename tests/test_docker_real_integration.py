"""Real Docker integration, only enabled by explicit CI job opt-in."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from default_deployer.docker_test_runner import DockerTestRunner
from default_deployer.recovery import assess_recovery
from default_deployer.test_coordinator import run_disposable_operation
from default_deployer.transaction import TransactionError

COMPOSE = """services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 2; done"]
    volumes:
      - ./version.txt:/fixture/version.txt:ro
    healthcheck:
      test: ["CMD", "sh", "-c", "grep -qx v1 /fixture/version.txt"]
      interval: 1s
      timeout: 1s
      retries: 1
      start_period: 1s
"""

@unittest.skipUnless(os.environ.get("PCC_RUN_REAL_DOCKER_TESTS") == "1",
                     "Real Docker tests require explicit CI opt-in")
class RealDockerIntegration(unittest.TestCase):
    def test_success_then_failed_upgrade_restores_previous_container(self):
        with tempfile.TemporaryDirectory(prefix="pcc-docker-it-") as tmp:
            root = Path(tmp)
            state = root / "state"
            state.mkdir(mode=0o700)
            dest = root / "app"
            dest.mkdir()
            (dest / "compose.yaml").write_text(COMPOSE)
            (dest / "version.txt").write_text("v1\n")
            (dest / "data").mkdir()
            (dest / "data" / "important.txt").write_text("preserved")
            source = root / "source"
            source.mkdir()
            (source / "compose.yaml").write_text(COMPOSE)
            (source / "version.txt").write_text("v2\n")
            project = "pcc-test-ci-" + root.name[-8:].replace("_", "-").lower()
            runner = DockerTestRunner(root, project, execute=True, timeout=20)
            try:
                self.assertTrue(runner.start(dest))
                self.assertTrue(runner.health(dest))
                with self.assertRaises(TransactionError):
                    run_disposable_operation(
                        state, "fixture", "qa", "operation_0001", "a" * 40,
                        source, dest, ["data"], runner, execute=True)
                self.assertEqual((dest / "version.txt").read_text(), "v1\n")
                self.assertEqual((dest / "data" / "important.txt").read_text(), "preserved")
                self.assertTrue(runner.health(dest))
                self.assertEqual(assess_recovery(state, "fixture", "qa")["last_state"],
                                 "rolled_back")
            finally:
                subprocess.run(["docker", "compose", "-p", project,
                                "-f", str(dest / "compose.yaml"), "down",
                                "--remove-orphans"], cwd=dest, timeout=60, check=False)

if __name__ == "__main__":
    unittest.main()
