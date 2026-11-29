import unittest
from copy import deepcopy

from default_deployer.core import ConfigError, parse_config
from examples.qa_suite_default_lab_registration import prepare_candidate, LAB_ID, TARGET_ID


def existing(root="/srv/other"):
    return {"schema_version": 1, "targets": [{
        "id": "other", "environment": "test",
        "deployment_root": root + "/deployments",
        "runtime_root": root + "/runtime",
    }], "projects": []}


class LabRegistrationTests(unittest.TestCase):
    def test_candidate_preserves_input_and_is_inert(self):
        active = existing()
        original = deepcopy(active)
        result = prepare_candidate(active)
        self.assertEqual(active, original)
        self.assertFalse(result["registered"])
        self.assertFalse(result["deployable"])
        targets, projects = parse_config(result["candidate"])
        self.assertIn("other", targets)
        project = projects[LAB_ID, TARGET_ID]
        self.assertEqual(project.branch, "qa")
        self.assertEqual(project.persistence, ())
        self.assertIn(".invalid/", project.repository)

    def test_rejects_existing_lab(self):
        with self.assertRaises(ConfigError):
            prepare_candidate(prepare_candidate(existing())["candidate"])

    def test_rejects_overlapping_roots(self):
        for root in ("/srv/pcc-disposable-lab", "/srv/pcc-disposable-lab/nested"):
            with self.subTest(root=root), self.assertRaises(ConfigError):
                prepare_candidate(existing(root))

    def test_rejects_ancestor_root(self):
        active = existing()
        active["targets"][0]["deployment_root"] = "/srv"
        with self.assertRaises(ConfigError):
            prepare_candidate(active)

    def test_rejects_target_identity_collision(self):
        active = existing()
        active["targets"][0]["id"] = TARGET_ID
        with self.assertRaises(ConfigError):
            prepare_candidate(active)
