import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from installer import pcc_installer


class FakeRunner:
    def __init__(self, failures=None):
        self.failures = failures or {}
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append(list(args))
        key = tuple(args)
        returncode = self.failures.get(key, 0)
        stdout = ""
        if args[:2] != ["docker", "ps"]:
            stdout = "" if returncode else "ok"
        return pcc_installer.CommandResult(
            returncode=returncode,
            stdout=stdout,
            stderr="mock failure" if returncode else "",
        )


class ProductInstallerTests(unittest.TestCase):
    def _installer(self, root, **kwargs):
        runner = kwargs.pop("runner", FakeRunner())
        return pcc_installer.ProductInstaller(
            Path(root),
            runner=runner,
            port_checker=kwargs.pop("port_checker", lambda port: True),
            health_checker=kwargs.pop("health_checker", lambda url: True),
            output_func=kwargs.pop("output_func", lambda *args, **kwargs: None),
            sleep_func=lambda seconds: None,
            non_interactive=kwargs.pop("non_interactive", True),
            **kwargs,
        )

    def test_origin_suggestion_is_validated_and_never_overwrites_env(self):
        for origin, bootstrap, expected in (
            ("https://192.0.2.1:8006", "1", True),
            ("https://192.0.2.1:8006", "0", False),
            ("https://127.0.0.1:8006", "1", False),
            ("https://999.0.0.1:8006", "1", False),
            ("https://user:password@192.0.2.1:8006", "1", False),
            ("https://192.0.2.1:8006\nINJECTED=yes", "1", False),
        ):
            with self.subTest(origin=origin, bootstrap=bootstrap), tempfile.TemporaryDirectory() as directory:
                with mock.patch.dict(os.environ, {"PCC_BOOTSTRAP": bootstrap, "PCC_PROXMOX_ORIGIN_URL": origin}):
                    installer = self._installer(directory)
                    installer.write_local_env(8080, "pcc-test")
                    original = installer.env_path.read_text()
                    self.assertEqual("PCC_PROXMOX_ORIGIN_URL=" in original, expected)
                    self.assertNotIn("INJECTED=", original)
                    self.assertNotIn("password", original)
                    installer.write_local_env(8081, "other")
                    self.assertEqual(installer.env_path.read_text(), original)

    def test_docker_absent_fails_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = FakeRunner({
                ("docker", "info"): 1,
            })
            installer = self._installer(directory, runner=runner)

            report = installer.preflight()

            self.assertFalse(report.ok)
            self.assertIn(
                "Docker no està disponible",
                "\n".join(report.errors),
            )

    def test_compose_absent_fails_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = FakeRunner({
                ("docker", "compose", "version"): 1,
            })
            installer = self._installer(directory, runner=runner)

            report = installer.preflight()

            self.assertFalse(report.ok)
            self.assertIn(
                "Docker Compose v2 no està disponible",
                "\n".join(report.errors),
            )

    def test_unsupported_architecture_fails_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            installer = self._installer(directory)
            with mock.patch.object(pcc_installer.platform, "machine", return_value="armv7l"):
                report = installer.preflight()

            self.assertFalse(report.ok)
            self.assertIn("Arquitectura no suportada", "\n".join(report.errors))

    def test_free_default_port_is_selected(self):
        with tempfile.TemporaryDirectory() as directory:
            installer = self._installer(
                directory,
                port_checker=lambda port: port == 8080,
            )

            self.assertEqual(installer.choose_port(), 8080)

    def test_occupied_default_port_chooses_next_free_non_interactive(self):
        with tempfile.TemporaryDirectory() as directory:
            installer = self._installer(
                directory,
                port_checker=lambda port: port == 8081,
            )

            self.assertEqual(installer.choose_port(), 8081)

    def test_explicit_port_is_used(self):
        with tempfile.TemporaryDirectory() as directory:
            installer = self._installer(
                directory,
                port=9090,
                port_checker=lambda port: port == 9090,
            )

            self.assertEqual(installer.choose_port(), 9090)

    def test_unwritable_directory_fails_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            installer = self._installer(directory)
            with mock.patch.object(
                pcc_installer,
                "can_write_directory",
                return_value=False,
            ):
                report = installer.preflight()

            self.assertFalse(report.ok)
            self.assertIn("No es pot escriure", "\n".join(report.errors))

    def test_fresh_install_creates_env_and_persistent_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = FakeRunner()
            installer = self._installer(directory, runner=runner)

            report = installer.install()

            root = Path(directory)
            self.assertTrue(report.ok)
            self.assertIn("PCC_PORT=8080", (root / ".env").read_text())
            self.assertIn(
                "COMPOSE_PROJECT_NAME=proxmox-control-center",
                (root / ".env").read_text(),
            )
            for relative in pcc_installer.PERSISTENT_DIRECTORIES:
                self.assertTrue((root / relative).is_dir(), relative)

    def test_custom_instance_name_is_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            installer = self._installer(
                directory,
                instance_name="proxmox-control-center-fresh",
            )

            report = installer.install()

            env = (Path(directory) / ".env").read_text()
            self.assertEqual(
                report.instance_name,
                "proxmox-control-center-fresh",
            )
            self.assertIn("COMPOSE_PROJECT_NAME=proxmox-control-center-fresh", env)

    def test_invalid_instance_name_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            installer = self._installer(directory, instance_name="PCC Fresh!")

            with self.assertRaises(pcc_installer.InstallerError):
                installer.choose_instance_name()

    def test_existing_install_reuses_persisted_instance_name(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env").write_text(
                "PCC_PORT=8181\nCOMPOSE_PROJECT_NAME=pcc-existing\n"
            )
            installer = self._installer(
                directory,
                instance_name="pcc-new-request",
            )

            report = installer.preflight()

            self.assertTrue(report.existing_install)
            self.assertEqual(report.port, 8181)
            self.assertEqual(report.instance_name, "pcc-existing")

    def test_same_instance_name_collision_is_rejected_for_fresh_install(self):
        class CollisionRunner(FakeRunner):
            def __call__(self, args, **kwargs):
                if args[:2] == ["docker", "ps"]:
                    return pcc_installer.CommandResult(
                        returncode=0,
                        stdout="abc123\n",
                    )
                return super().__call__(args, **kwargs)

        with tempfile.TemporaryDirectory() as directory:
            installer = self._installer(
                directory,
                runner=CollisionRunner(),
                instance_name="proxmox-control-center",
            )

            report = installer.preflight()

            self.assertFalse(report.ok)
            self.assertIn("COMPOSE_PROJECT_NAME=proxmox-control-center", "\n".join(report.errors))

    def test_existing_install_allows_its_own_instance_name(self):
        class CollisionRunner(FakeRunner):
            def __call__(self, args, **kwargs):
                if args[:2] == ["docker", "ps"]:
                    return pcc_installer.CommandResult(
                        returncode=0,
                        stdout="abc123\n",
                    )
                return super().__call__(args, **kwargs)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env").write_text(
                "PCC_PORT=8181\nCOMPOSE_PROJECT_NAME=pcc-existing\n"
            )
            (root / "data").mkdir()
            installer = self._installer(directory, runner=CollisionRunner())

            report = installer.preflight()

            self.assertTrue(report.ok)
            self.assertTrue(report.existing_install)
            self.assertEqual(report.instance_name, "pcc-existing")

    def test_distinct_instance_names_produce_distinct_env_identity(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            self._installer(first, instance_name="pcc-one", port=18081).install()
            self._installer(second, instance_name="pcc-two", port=18082).install()

            self.assertIn("COMPOSE_PROJECT_NAME=pcc-one", (Path(first) / ".env").read_text())
            self.assertIn("COMPOSE_PROJECT_NAME=pcc-two", (Path(second) / ".env").read_text())
            self.assertNotEqual(
                (Path(first) / ".env").read_text(),
                (Path(second) / ".env").read_text(),
            )

    def test_existing_install_preserves_env_and_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env").write_text("PCC_PORT=8181\nKEEP=yes\n")
            (root / "data" / "site").mkdir(parents=True)
            marker = root / "data" / "site" / "site-config.json"
            marker.write_text('{"schema_version":1}')

            installer = self._installer(directory)
            report = installer.install()

            self.assertTrue(report.existing_install)
            self.assertIn("KEEP=yes", (root / ".env").read_text())
            self.assertTrue(marker.exists())

    def test_failed_deployment_does_not_remove_preexisting_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env").write_text("PCC_PORT=8080\n")
            (root / "data" / "site").mkdir(parents=True)
            marker = root / "data" / "site" / "site-config.json"
            marker.write_text("preserve")
            runner = FakeRunner({
                ("docker", "compose", "build"): 1,
            })
            installer = self._installer(directory, runner=runner)

            with self.assertRaises(pcc_installer.InstallerError):
                installer.install()

            self.assertTrue(marker.exists())
            self.assertEqual(marker.read_text(), "preserve")

    def test_failed_fresh_deployment_rolls_back_created_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runner = FakeRunner({
                ("docker", "compose", "up", "-d"): 1,
            })
            installer = self._installer(directory, runner=runner)

            with self.assertRaises(pcc_installer.InstallerError):
                installer.install()

            self.assertFalse((root / ".env").exists())
            self.assertFalse((root / "data").exists())

    def test_compose_has_no_uriester_runtime_requirements(self):
        compose = (Path(__file__).resolve().parents[1] / "compose.yml").read_text(
            encoding="utf-8",
        )

        for forbidden in (
            "env_file:",
            "container_name:",
            "/root/.ssh/controlcenter_ed25519",
            "/root/.ssh/known_hosts",
            "/var/run/docker.sock",
            "/opt/infra/npm/data/database.sqlite",
            "/npm/database.sqlite",
            "uriester-control-center",
            "uriester-renderer",
        ):
            self.assertNotIn(forbidden, compose)

        self.assertIn("${PCC_PORT:-8080}:8080", compose)

    def test_fresh_boot_reaches_setup_required(self):
        script = """
import json
import os
import tempfile
from fastapi.testclient import TestClient

with tempfile.TemporaryDirectory() as site_dir:
    os.environ["PCC_SITE_CONFIG_DIR"] = site_dir
    os.environ["PCC_CREDENTIAL_STORE_DIR"] = tempfile.mkdtemp()
    os.environ["PCC_STATIC_ROOT"] = "static"
    os.environ["PCC_ENV_FILE"] = "/tmp/proxmox-control-center-missing.env"
    import app.main as main
    with TestClient(main.app) as client:
        print(json.dumps(client.get("/api/setup/status").json()))
"""
        result = pcc_installer.subprocess.run(
            [sys.executable, "-c", script],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True,
            text=True,
            timeout=30,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            __import__("json").loads(result.stdout)["status"],
            "setup_required",
        )


if __name__ == "__main__":
    unittest.main()
