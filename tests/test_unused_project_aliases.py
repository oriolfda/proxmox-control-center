import unittest
from types import SimpleNamespace
from app.deployer_capabilities import unused_project_aliases

class UnusedProjectAliasesTests(unittest.TestCase):
    def test_unused_extra_production_binding(self):
        def project(id,target,branch):
            return SimpleNamespace(id=id,target_id=target,branch=branch,repository="ssh://git/example")
        items=[project("pcc","test-t01","qa"),project("test-pcc","test-t01","qa"),project("test-pcc","prod-p01","main")]
        projects={(p.id,p.target_id):p for p in items}
        rows=[dict(project_id=p.id,target_id=p.target_id,adoption={} if p.id!="pcc" else {"path":"/opt/pcc"},operations=[],last_state=None,requires_manual_recovery=False) for p in items]
        self.assertEqual(unused_project_aliases(projects,rows),["test-pcc"])
        rows[-1]["operations"]=[{"state":"succeeded"}]
        self.assertEqual(unused_project_aliases(projects,rows),[])
