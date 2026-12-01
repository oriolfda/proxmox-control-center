import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class FirstProductionTests(unittest.TestCase):
    def test_explicit_install_and_no_overwrite(self):
        source=(ROOT/"app/first_production.py").read_text()
        self.assertIn('test ! -e "$path" && test ! -L "$path"',source)
        self.assertIn('q.get("validated_commit")!=commit',source)
        self.assertIn('git("merge-base","--is-ancestor","pcc-prod",commit)',source)
        self.assertIn('HTTPS required for production secrets',source)
        self.assertIn('PCC_INSTALLED=',source)
    def test_ui(self):
        source=(ROOT/"static/js/default-qa.js").read_text()
        self.assertIn('/api/deployer/install-production',source)
        self.assertIn('confirmed:true',source)
