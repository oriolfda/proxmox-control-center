import unittest
from unittest.mock import patch
from types import SimpleNamespace
from app.orchestration.lifecycle import coordinate

class LifecycleTests(unittest.TestCase):
    def test_live_binding_policy(self):
        qa = SimpleNamespace(id="demo", target_id="test-t01", branch="qa", repository="repo")
        prod = SimpleNamespace(id="demo", target_id="prod-p01", branch="main", repository="repo")
        bindings = {(p.id,p.target_id):p for p in (qa,prod)}
        with patch("app.orchestration.lifecycle.load_config", return_value=({},bindings)):
            intent = dict(project_id="demo", target_id="test-t01", action="deploy", commit="a"*40)
            self.assertTrue(coordinate("unused",intent)["accepted"])
            with self.assertRaises(ValueError):
                coordinate("unused",{**intent,"target_id":"prod-p01"})
            self.assertTrue(coordinate("unused",{**intent,"target_id":"prod-p01","action":"promote"})["accepted"])
            with self.assertRaises(ValueError):
                coordinate("unused",{**intent,"commit":"abc"})
