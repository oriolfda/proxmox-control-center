import unittest

from app.orchestration.contracts import (
    ContractError, ProjectBinding, authorize_plan, resolve_binding,
)


class OrchestrationContractTests(unittest.TestCase):
    def setUp(self):
        self.binding = ProjectBinding(
            "pcc", "qa", "t01", "https://example.invalid/pcc.git",
            "qa", frozenset({"prepare", "deploy", "approve"}),
        )

    def test_exact_binding(self):
        self.assertIs(resolve_binding([self.binding], "pcc", "qa"), self.binding)

    def test_missing_and_duplicate_bindings_fail_closed(self):
        for bindings in ([], [self.binding, self.binding]):
            with self.subTest(bindings=len(bindings)):
                with self.assertRaises(ContractError):
                    resolve_binding(bindings, "pcc", "qa")

    def test_deploy_requires_exact_commit(self):
        for commit in (None, "a" * 39, "A" * 40, "latest"):
            with self.subTest(commit=commit):
                with self.assertRaises(ContractError):
                    authorize_plan(self.binding, "deploy", commit)
        self.assertTrue(authorize_plan(self.binding, "deploy", "a" * 40))

    def test_prepare_must_not_carry_commit(self):
        self.assertTrue(authorize_plan(self.binding, "prepare"))
        with self.assertRaises(ContractError):
            authorize_plan(self.binding, "prepare", "a" * 40)

    def test_unadvertised_action_denied(self):
        restricted = ProjectBinding(
            "pcc", "qa", "t01", "https://example.invalid/pcc.git",
            "qa", frozenset({"prepare"}),
        )
        with self.assertRaises(ContractError):
            authorize_plan(restricted, "approve", "a" * 40)


if __name__ == "__main__":
    unittest.main()
