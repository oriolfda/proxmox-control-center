"""PCC uses a unified Projectes view."""
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class ProjectsPanelTests(unittest.TestCase):
    def test_navigation_has_unified_projects(self):
        html=(ROOT/"static/index.html").read_text()
        self.assertIn('data-page="projects"',html)
        self.assertNotIn('data-page="dev-projects"',html)
    def test_router_renders_projects(self):
        js=(ROOT/"static/js/control-center.js").read_text()
        self.assertIn('currentPage==="projects"',js)
        self.assertIn("window.renderDevProjectsPage?.()",js)
    def test_original_projects_no_longer_injects_deployer(self):
        js=(ROOT/"static/js/projects.js").read_text()
        self.assertNotIn("renderDefaultQAPanel",js)
    def test_deployer_actions_remain_gated(self):
        js=(ROOT/"static/js/default-qa.js").read_text()
        self.assertIn("!!s?.requires_manual_recovery",js)
        self.assertIn("Desplegar prova",js)
        self.assertIn("window.renderDevProjectsPage",js)
    def test_production_recovery_does_not_hide_qa_actions(self):
        js=(ROOT/"static/js/default-qa.js").read_text()
        self.assertIn("const qaRecovery=",js)
        self.assertIn('!qaRecovery&&(["deploy","approve","promote"].includes(x.dataset.actionKind))',js)
        self.assertNotIn('/^(Desplegar|Validar)/',js)
        self.assertIn('if(result&&!busy&&!actions.querySelector("button"))',js)
    def test_empty_state_explains_configuration(self):
        js=(ROOT/"static/js/default-qa.js").read_text()
        self.assertIn("Gestió del cicle de desplegament",js)
        self.assertIn('get("/api/projects/source",',js)
        self.assertIn("if(!source.source?.configured)return {projects:[]}",js)
        self.assertIn('get("/api/projects",',js)
        self.assertIn("if(unified.size){layout.appendChild(detail)",js)
        self.assertIn("if(!projects.length)",js)

if __name__=="__main__":
    unittest.main()
