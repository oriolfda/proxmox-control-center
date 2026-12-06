"""Project-first Dev-Projects UI regression tests."""
import unittest
from pathlib import Path
JS=(Path(__file__).resolve().parents[1]/"static/js/default-qa.js").read_text()
class ProjectFirstTests(unittest.TestCase):
    def test_unified_inventory(self):
        self.assertIn('get("/api/projects/source",',JS)
        self.assertIn('if(!source.source?.configured)return {projects:[]}',JS)
        self.assertIn('get("/api/projects",',JS)
        self.assertIn('discovered.map(project=>({project,engine:"O01",configured:null}))',JS)
        self.assertIn('item.engine==="Default"&&item.project.id===entry.binding.project_id&&item.configured?.binding.target_id===entry.binding.target_id',JS)
        self.assertIn('engine+(b&&engine==="Default"?" · "+b.target_id:"")',JS)
        self.assertNotIn('configuredById=new Map',JS)
        for label in ("Projecte","Orquestrador","Git / branca","Versió desplegada","Estat","Accions"):
            self.assertIn('"'+label+'"',JS)
    def test_o01_actions_reuse_existing_api(self):
        self.assertIn('p.available_actions',JS)
        self.assertIn('"/api/projects/"+encodeURIComponent(p.id)+"/"+action',JS)
        self.assertIn('expected_sha:expectedSha',JS)
        self.assertIn('response.status!==202',JS)
    def test_operation_follow_up_in_same_screen(self):
        self.assertIn('"/api/projects/operations/"+encodeURIComponent(id)',JS)
        self.assertIn('sessionStorage.getItem(pendingKey)',JS)
        self.assertIn('writePending(next)',JS)
        self.assertIn('state.textContent=window.PCCI18n.t("Operació {status} · {id}",{status:window.PCCI18n.t(operation.status),id:p.id})',JS)
        self.assertIn('state.setAttribute("role","status")',JS)
    def test_no_browser_alerts_and_dialog_is_used(self):
        self.assertNotIn("window.alert(",JS)
        self.assertNotIn("window.prompt(",JS)
        self.assertNotIn("window.confirm(",JS)
        self.assertIn('d.showModal()',JS)
        self.assertIn('function notice(',JS)
    def test_live_operation_progress_banner(self):
        self.assertIn('scheduleOperationRefresh()',JS)
        self.assertIn('setTimeout(',JS)
        self.assertIn('lastOperationMessage',JS)
        self.assertIn('setAttribute("aria-live","polite")',JS)
    def test_progress_is_rendered_in_active_project_row(self):
        self.assertIn('function paintProjectProgress(row,label)',JS)
        self.assertIn('paintProjectProgress(rowFor(id)',JS)
        self.assertIn('progress.setAttribute("role","progressbar")',JS)
        self.assertIn('cell.colSpan=4',JS)
        self.assertIn('recordRowResult(mount,id,status.status==="succeeded"',JS)
        self.assertNotIn('function progressBanner(',JS)
    def test_default_inflight_is_indeterminate_not_fake_percentage(self):
        self.assertIn('const defaultInFlight=new Map()',JS)
        self.assertIn('defaultOperationBanner(mount)',JS)
        self.assertIn('iterations:Infinity',JS)
        self.assertNotIn('aria-valuenow',JS)
        self.assertIn('paintProjectProgress(row,',JS)
        self.assertIn('beginDefaultOperation(mount,operationKey,"Desplegament")',JS)
        self.assertIn('beginDefaultOperation(mount,operationKey,"Validació")',JS)
        self.assertIn('finishDefaultOperation(mount,operationKey,true',JS)
    def test_discovery_only_from_real_configured_inventory(self):
        self.assertIn('const defaultConfigured=inventory.configured===true',JS)
        self.assertIn('if(!defaultConfigured)',JS)
        self.assertIn('registrar un binding en un sandbox aprovat',JS)
        self.assertIn('for(const entry of statuses)',JS)
        self.assertNotIn('default-deployer.config.example.json',JS)
    def test_default_remains_disposable(self):
        self.assertIn('b.project_id.startsWith("test-")',JS)
        self.assertIn('b.target_id.startsWith("test-")',JS)
        self.assertNotIn('"/promote"',JS)
if __name__=="__main__":unittest.main()
