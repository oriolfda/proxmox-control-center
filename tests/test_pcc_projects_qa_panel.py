"""Lightweight regression checks for the PCC Projects QA panel integration."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class ProjectsPanelTests(unittest.TestCase):
    def test_projects_recreates_panel_after_paint(self):
        js = (ROOT / "static/js/projects.js").read_text()
        start = js.index("function paint(data)")
        end = js.index("function confirmProjectAction", start)
        self.assertIn("window.renderDefaultQAPanel()", js[start:end])

    def test_selection_persists_across_renders(self):
        js = (ROOT / "static/js/default-qa.js").read_text()
        self.assertIn("let selectedBinding=null", js)
        self.assertIn("selectedBinding=select.value;render()", js)
        self.assertNotIn("mount.dataset.binding", js)

    def test_deploy_disabled_on_recovery(self):
        js = (ROOT / "static/js/default-qa.js").read_text()
        self.assertIn("status.requires_manual_recovery", js)
        self.assertIn("Desplegar prova QA", js)

if __name__ == "__main__":
    unittest.main()
