import unittest
from app.backups import coverage_for

class BackupCoverageTests(unittest.TestCase):
    def test_exclusion(self):
        self.assertEqual(coverage_for({"vmid":100,"node":"pve"},[{"all":1,"exclude":"100"}]),"Exclòs")
    def test_disabled(self):
        self.assertEqual(coverage_for({"vmid":100,"node":"pve"},[{"all":1,"enabled":0}]),"Sense programació detectada")
    def test_unknown(self):
        self.assertEqual(coverage_for({"vmid":100,"node":"pve"},[],False),"No verificat")
    def test_explicit(self):
        self.assertEqual(coverage_for({"vmid":100,"node":"pve"},[{"vmid":"100,101"}]),"Programat")
