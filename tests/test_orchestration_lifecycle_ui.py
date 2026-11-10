"""Regression tests for visible, read-only orchestrator lifecycle status."""
from pathlib import Path
import unittest

JS = Path(__file__).resolve().parents[1] / "static/js/control-center.js"


class OrchestratorLifecycleUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = JS.read_text(encoding="utf-8")

    def test_lifecycle_rendered_in_orchestrator_settings(self):
        self.assertIn("function orchestratorLifecycleHtml(item){", self.source)
        section = self.source.split("function settingsOrchestratorsHtml(data){", 1)[1].split("function settingsFeaturesHtml", 1)[0]
        self.assertIn("${orchestratorLifecycleHtml(item)}".replace("\\", ""), section)

    def test_unknown_backend_does_not_fake_readiness(self):
        self.assertIn("dades encara no disponibles", self.source)
        self.assertIn("Cicle de vida · només lectura", self.source)
        self.assertIn("No hi ha accions d'instal·lació ni d'actualització habilitades.", self.source)

    def test_lifecycle_does_not_add_mutating_button(self):
        section = self.source.split("function orchestratorLifecycleHtml(item){", 1)[1].split("function settingsOrchestratorsHtml(data){", 1)[0]
        self.assertNotIn("<button", section)
        self.assertNotIn("fetch(", section)


if __name__ == "__main__":
    unittest.main()
