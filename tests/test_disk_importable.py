import unittest
from app.disk_topology import enrich, associate_unimported

class ImportablePoolTests(unittest.TestCase):
    def test_duplicate_pool_names_do_not_assign_unrelated_devices(self):
        result = {"disks":[{"devpath":"/dev/nvme2n1"}]}
        block = {"blockdevices":[{"path":"/dev/nvme2n1","children":[{"path":"/dev/nvme2n1p3","fstype":"zfs_member"}]}]}
        enrich(result, block)
        associate_unimported(result, block, """pool: boot-pool
state: ONLINE
config:
 boot-pool ONLINE
 nvme2n1p3 ONLINE
pool: boot-pool
state: UNAVAIL
config:
 boot-pool UNAVAIL
 pve-vm--100--disk--1 UNAVAIL
""")
        disk = result["disks"][0]
        self.assertEqual(disk["role"], "boot-pool · No importat")
        self.assertEqual(len(disk["storage_associations"]), 1)
        self.assertIsNone(disk.get("usage_pct"))
