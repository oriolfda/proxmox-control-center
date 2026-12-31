"""Exercise the actual managed host wrapper in a disposable storage root."""
import subprocess
import tempfile
import unittest
from pathlib import Path


from app.install_storage_policy import private_mount_images


class StoragePolicyTest(unittest.TestCase):
    def test_contract(self):
        path = "/managed/example"
        a = dict(volumes=[path + ":/one"], user="0:0", cap_drop=["ALL"])
        b = dict(volumes=[dict(type="bind", source=path, target="/two")],
                 image="example@sha256:abc", cap_drop=["ALL"])
        doc = {"services": {"first": a, "second": b}}
        self.assertEqual(private_mount_images(doc, path), (b["image"],))
        self.assertIsNone(private_mount_images(doc, "/other"))
        for override in (dict(user=123), dict(cap_add=["CHOWN"]), dict(cap_drop=[]),
                         dict(privileged=True), dict(volumes=[path + "/child:/nested"])):
            with self.subTest(override=override):
                doc["services"]["second"] = dict(b, **override)
                self.assertIsNone(private_mount_images(doc, path))
        del doc["services"]["second"]
        self.assertEqual(private_mount_images(doc, path), ())
        a["volumes"] = [path + ":/one:ro"]
        self.assertIsNone(private_mount_images(doc, path))

    def test_private_shared_mounts(self):
        wrapper = Path(__file__).resolve().parents[1] / "app/assets/controlcenter-install"
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            script = root / "install"
            source = wrapper.read_text().replace("/opt/$app", work + "/$app")
            source = source.replace("/etc/proxmox-control-center/managed-host.env", work + "/unused")
            script.write_text(source)
            project = root / "sample"
            project.mkdir()
            (project / ".pcc-managed").touch()
            storage = root / "storage" / "sample"
            storage.mkdir(parents=True)

            docker = root / "docker"
            docker.write_text("#!/bin/sh\n[ \"$2\" = inspect ] || exit 1\necho 0:0\n")
            docker.chmod(0o755)

            def create(name):
                return subprocess.run(
                    ["sh", str(script), "mkdir-storage", "sample", "data/" + name, "private-if-root", "sample:1"],
                    env={"PCC_MANAGED_STORAGE_ROOT": str(root / "storage"), "PATH": work + ":/usr/bin:/bin"},
                    capture_output=True, text=True,
                )

            for name in ("first", "second"):
                result = create(name)
                self.assertEqual(result.returncode, 0, result.stderr)
                leaf = storage / "data" / name
                self.assertEqual(leaf.stat().st_mode & 0o777, 0o700)
                self.assertEqual(leaf.stat().st_uid, root.stat().st_uid)
                (leaf / "probe").touch()
                self.assertEqual(list(leaf.iterdir()), [leaf / "probe"])
            self.assertNotEqual(create("second").returncode, 0)
            self.assertTrue((leaf / "probe").exists())
            (storage / "data").rename(storage / "saved")
            (storage / "data").symlink_to(root)
            self.assertNotEqual(create("third").returncode, 0)
            self.assertFalse((root / "third").exists())


if __name__ == "__main__":
    unittest.main()
