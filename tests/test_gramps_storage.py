"""Exercise the actual managed host wrapper in a disposable storage root."""
import subprocess
import tempfile
import unittest
from pathlib import Path


class GrampsStorageTest(unittest.TestCase):
    def test_private_shared_mounts(self):
        wrapper = Path(__file__).resolve().parents[1] / "app/assets/controlcenter-install"
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            script = root / "install"
            source = wrapper.read_text().replace("/opt/$app", work + "/$app")
            source = source.replace("/etc/proxmox-control-center/managed-host.env", work + "/unused")
            script.write_text(source)
            project = root / "gramps-web"
            project.mkdir()
            (project / ".pcc-managed").touch()
            storage = root / "storage" / "gramps-web"
            storage.mkdir(parents=True)

            def create(name):
                return subprocess.run(
                    ["sh", str(script), "mkdir-storage", "gramps-web", "data/" + name],
                    env={"PCC_MANAGED_STORAGE_ROOT": str(root / "storage"), "PATH": "/usr/bin:/bin"},
                    capture_output=True, text=True,
                )

            for name in ("users", "index", "thumbnail_cache", "cache", "media", "grampsdb"):
                result = create(name)
                self.assertEqual(result.returncode, 0, result.stderr)
                leaf = storage / "data" / name
                self.assertEqual(leaf.stat().st_mode & 0o777, 0o700)
                self.assertEqual(leaf.stat().st_uid, root.stat().st_uid)
                (leaf / "probe").touch()
                self.assertEqual(list(leaf.iterdir()), [leaf / "probe"])
            self.assertNotEqual(create("grampsdb").returncode, 0)
            self.assertTrue((leaf / "probe").exists())
            (storage / "data").rename(storage / "saved")
            (storage / "data").symlink_to(root)
            self.assertNotEqual(create("media").returncode, 0)
            self.assertFalse((root / "media").exists())


if __name__ == "__main__":
    unittest.main()
