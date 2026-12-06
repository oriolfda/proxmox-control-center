"""Regression checks for the Default Deployer projects table."""
import unittest
from pathlib import Path
JS=(Path(__file__).resolve().parents[1]/"static/js/default-qa.js").read_text()

class ProjectsTableTests(unittest.TestCase):
    def test_table_has_required_columns(self):
        for label in ("Projecte","Orquestrador","Git / branca","Versió desplegada","Estat","Accions"):
            self.assertIn('"'+label+'"',JS)
    def test_each_binding_gets_status_independently(self):
        self.assertIn("Promise.all((inventory.bindings||[]).map",JS)
        self.assertIn("catch(error){return {binding:b,error:error.message}",JS)
    def test_actions_and_disposable_limit(self):
        self.assertIn('approve.textContent=window.PCCI18n.t("Validar {target}",{target:targetLabel(b)})',JS)
        self.assertIn('confirmLabel:window.PCCI18n.t("Validar {target}",{target:targetLabel(b)})',JS)
        self.assertIn('const targetLabel=b=>b.target_id.replace(/^(test|prod)-/,"").toUpperCase();',JS)
        self.assertNotIn('approve.textContent="Validar QA"',JS)
        self.assertIn("Desplegar prova",JS)
        self.assertIn('b.project_id.startsWith("test-")',JS)
        self.assertIn('b.target_id.startsWith("test-")',JS)
        self.assertIn("requires_manual_recovery",JS)
    def test_effective_orchestrator_is_shared(self):
        self.assertEqual(JS.count('const engine=effectiveEngine(id,routes);'),2)
        self.assertIn('routes.filter(x=>x.engine===engine)',JS)
        self.assertIn('const engines=activeEngines(id,routes);',JS)

    def test_read_only_discovery_from_existing_pcc_projects(self):
        self.assertIn('get("/api/projects/source",',JS)
        self.assertIn('if(!source.source?.configured)return {projects:[]}',JS)
        self.assertIn('get("/api/projects",',JS)
        self.assertIn('discovered.map(project=>({project,engine:"O01",configured:null}))',JS)
        self.assertIn('item.engine==="Default"&&item.project.id===entry.binding.project_id&&item.configured?.binding.target_id===entry.binding.target_id',JS)
        self.assertIn('engine==="O01"',JS)
        self.assertIn('if(!projects.length)',JS)

    def test_lab_candidate_is_not_an_active_binding(self):
        self.assertIn('if(!statuses.some(entry=>entry.binding.project_id==="test-qa-suite-default-lab"&&entry.binding.target_id==="test-qa"))', JS)
        self.assertIn("Laboratori candidat: qa-suite-default-lab", JS)
        self.assertIn("No registrat · Sense accions de desplegament", JS)
        self.assertNotIn('projects.push({project:{id:"test-qa-suite-default-lab"', JS)

    def test_candidate_physical_status_is_separate_and_disabled(self):
        self.assertIn("physicalStatus=preview.physical_isolation", JS)
        self.assertIn("physicalLabels[physicalStatus]||physicalLabels.not_checked", JS)
        self.assertIn("Aïllament físic no verificat", JS)
        self.assertIn("Registre desactivat", JS)

    def test_simulation_requires_verified_backend_phases(self):
        for fragment in ('get("/api/deployer/lab-simulation",{method:"POST"})',
                         'result.mode!=="synthetic_transaction"',
                         'result.filesystem_transaction_checked!==true',
                         'result.temporary_isolation_checked!==true',
                         'result.restored_exactly!==true',
                         'result.steps.join(",")!==Object.keys(phases).join(",")',
                         'result.steps.map(step=>phases[step])',
                         'Simulació no confirmada'):
            self.assertIn(fragment, JS)

    def test_no_production_promotion(self):
        self.assertNotIn('"/promote"',JS)
        self.assertNotIn("localStorage",JS)

if __name__=="__main__":
    unittest.main()
