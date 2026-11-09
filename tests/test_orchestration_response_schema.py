import copy
import unittest

from app.orchestration.response_schema import ResponseSchemaError, validate_snapshot


SNAPSHOT = {
    "orchestrator_id": "lab",
    "health": {
        "protocol_version": "1.0", "orchestrator_id": "lab",
        "status": "configuration_valid", "live_target_verified": False,
    },
    "capabilities": {
        "protocol_version": "1.0", "orchestrator_id": "lab",
        "adapter_kinds": ["ssh"], "actions": ["prepare", "deploy", "approve"],
        "operation_states": ["queued", "running", "succeeded", "failed", "unknown", "cancelled"],
        "features": {
            "read_only_discovery": True, "execution_api_available": False,
            "approval_api_available": False, "idempotent_operations": False,
        },
    },
    "projects": {
        "schema_version": 1,
        "bindings": [{
            "project_id": "pcc", "environment_id": "qa", "target_id": "t01",
            "repository_url": "https://forgejo.example.internal/org/pcc.git",
            "branch": "qa", "allowed_actions": ["prepare", "deploy"],
        }],
    },
}


class ResponseSchemaTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate_snapshot(copy.deepcopy(SNAPSHOT), "lab")["orchestrator_id"], "lab")

    def test_identity_mismatch(self):
        with self.assertRaises(ResponseSchemaError):
            validate_snapshot(copy.deepcopy(SNAPSHOT), "another")

    def test_reject_unknown_fields(self):
        value = copy.deepcopy(SNAPSHOT)
        value["health"]["secret"] = "leak"
        with self.assertRaises(ResponseSchemaError):
            validate_snapshot(value, "lab")

    def test_reject_future_execution_advertisement(self):
        value = copy.deepcopy(SNAPSHOT)
        value["capabilities"]["features"]["execution_api_available"] = True
        with self.assertRaises(ResponseSchemaError):
            validate_snapshot(value, "lab")

    def test_duplicate_binding(self):
        value = copy.deepcopy(SNAPSHOT)
        value["projects"]["bindings"].append(copy.deepcopy(value["projects"]["bindings"][0]))
        with self.assertRaises(ResponseSchemaError):
            validate_snapshot(value, "lab")

    def test_binding_action_escalation(self):
        value = copy.deepcopy(SNAPSHOT)
        value["capabilities"]["actions"] = ["prepare"]
        with self.assertRaises(ResponseSchemaError):
            validate_snapshot(value, "lab")

    def test_reject_credentials_in_repo_url(self):
        value = copy.deepcopy(SNAPSHOT)
        value["projects"]["bindings"][0]["repository_url"] = "https://token@example.internal/repo"
        with self.assertRaises(ResponseSchemaError):
            validate_snapshot(value, "lab")

    def test_reject_bool_schema_version(self):
        value = copy.deepcopy(SNAPSHOT)
        value["projects"]["schema_version"] = True
        with self.assertRaises(ResponseSchemaError):
            validate_snapshot(value, "lab")


if __name__ == "__main__":
    unittest.main()
