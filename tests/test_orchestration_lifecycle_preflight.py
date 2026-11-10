import unittest

from app.orchestration.component_manifest import parse_component_manifest
from app.orchestration.lifecycle_preflight import InstanceObservation, assess_instance

MANIFEST = parse_component_manifest({
    "schema_version": 1,
    "component": {"id": "pcc-orchestrator", "kind": "orchestrator"},
    "release": {"version": "0.2.0", "source_commit": "b" * 40},
    "lifecycle": {"operations": ["adopt", "upgrade", "rollback"],
                  "requires_manual_approval": True},
    "health": {"path": "/v1/health"},
})


def observation(**overrides):
    fields = dict(instance_id="o01", component_id="pcc-orchestrator",
                  version="0.1.0", source_commit="a" * 40,
                  protocol_version="1.0", health="healthy",
                  authenticated=True, runtime_verified=True, backup_verified=True)
    fields.update(overrides)
    return InstanceObservation(**fields)


class LifecyclePreflightTests(unittest.TestCase):
    def test_verified_instance_can_be_assessed_but_never_authorized(self):
        result = assess_instance(MANIFEST, observation())
        self.assertTrue(result.eligible_for_adoption)
        self.assertTrue(result.eligible_for_upgrade)
        self.assertFalse(result.execution_authorized)

    def test_unverified_identity_blocks_both(self):
        result = assess_instance(MANIFEST, observation(authenticated=False))
        self.assertFalse(result.eligible_for_adoption)
        self.assertFalse(result.eligible_for_upgrade)
        self.assertIn("identity_not_authenticated", result.blockers)

    def test_existing_instance_without_backup_may_be_adopted_not_upgraded(self):
        result = assess_instance(MANIFEST, observation(backup_verified=False))
        self.assertTrue(result.eligible_for_adoption)
        self.assertFalse(result.eligible_for_upgrade)

    def test_unverified_runtime_blocks_both(self):
        result = assess_instance(MANIFEST, observation(runtime_verified=False))
        self.assertFalse(result.eligible_for_adoption)
        self.assertFalse(result.eligible_for_upgrade)

    def test_unknown_version_blocks_both(self):
        result = assess_instance(MANIFEST, observation(version=None))
        self.assertFalse(result.eligible_for_adoption)
        self.assertFalse(result.eligible_for_upgrade)

    def test_no_upgrade_if_already_at_target_commit(self):
        result = assess_instance(MANIFEST, observation(source_commit="b" * 40))
        self.assertFalse(result.eligible_for_upgrade)

    def test_incompatible_protocol_blocks_both(self):
        result = assess_instance(MANIFEST, observation(protocol_version="legacy"))
        self.assertFalse(result.eligible_for_adoption)
        self.assertFalse(result.eligible_for_upgrade)


if __name__ == "__main__":
    unittest.main()
