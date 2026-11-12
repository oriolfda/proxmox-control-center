"""PCC Projectes and Dev-Projects remain separate views."""
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class ProjectsPanelTests(unittest.TestCase):
    def test_navigation_has_separate_dev_projects(self):
        html=(ROOT/"static/index.html").read_text()
        self.assertIn('data-page="projects"',html)
        self.assertIn('data-page="dev-projects"',html)
    def test_router_renders_dev_projects(self):
        js=(ROOT/"static/js/control-center.js").read_text()
        self.assertIn('currentPage==="dev-projects"',js)
        self.assertIn("window.renderDevProjectsPage?.()",js)
    def test_original_projects_no_longer_injects_deployer(self):
        js=(ROOT/"static/js/projects.js").read_text()
        self.assertNotIn("renderDefaultQAPanel",js)
    def test_deployer_actions_remain_gated(self):
        js=(ROOT/"static/js/default-qa.js").read_text()
        self.assertIn("!!s?.requires_manual_recovery",js)
        self.assertIn("Desplegar prova",js)
        self.assertIn("window.renderDevProjectsPage",js)
    def test_empty_state_explains_configuration(self):
        js=(ROOT/"static/js/default-qa.js").read_text()
        self.assertIn("Default Deployer no configurat",js)
        self.assertIn("get(\"/api/projects\")",js)
        self.assertIn("if(!statuses.length)return",js)

if __name__=="__main__":
    unittest.main()
