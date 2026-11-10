"""Regression guard for session-scoped orchestrator connectivity status."""
from pathlib import Path
import unittest


JS = Path(__file__).resolve().parents[1] / "static/js/control-center.js"


class OrchestratorSettingsUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = JS.read_text(encoding="utf-8")

    def test_session_state_and_last_check(self):
        self.assertIn("let projectsOrchestratorCheck=null;", self.source)
        self.assertIn("Última comprovació:", self.source)
        self.assertIn('check.status==="reachable"', self.source)

    def test_check_is_explicit_and_read_only(self):
        self.assertIn('fetch("/api/orchestrators/check",{cache:"no-store"})', self.source)
        self.assertIn('data-orchestrator-endpoint="${esc(item.endpoint)}"', self.source)
        self.assertIn('if(overviewSettingsTab==="orchestrators")renderSettings();', self.source)

    def test_native_checks_do_not_overwrite_existing_projects_status(self):
        self.assertIn("if(native)nativeOrchestratorChecks.set(orchestratorId,checkResult);", self.source)
        self.assertIn("else projectsOrchestratorCheck=checkResult;", self.source)
        self.assertIn("rememberOrchestratorChecks();", self.source)
        self.assertIn("const nativeCount=items.filter(item=>item.adapter_kind", self.source)
        self.assertIn("Orquestradors natius registrats:", self.source)

    def test_discovery_proof_is_distinct_from_runtime_identity(self):
        self.assertIn("result.discovery_verified===true", self.source)
        self.assertIn("result.protocol_identity_verified===true", self.source)
        self.assertIn("identitat del runtime i procedència de la versió pendents", self.source)

    def test_no_local_storage_of_result(self):
        section = self.source.split("function settingsOrchestratorsHtml(data){", 1)[1].split("function settingsFeaturesHtml", 1)[0]
        self.assertNotIn("localStorage", section)
        self.assertNotIn("sessionStorage", section)


if __name__ == "__main__":
    unittest.main()
