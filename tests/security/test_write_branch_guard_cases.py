import unittest

from test_write_branch_guard import (
    UnsafeBranchTarget,
    guarded_write,
    validate_write_target,
)


class BranchWriteGuardTests(unittest.TestCase):
    def setUp(self):
        self.refs = {
            "test/write-guard-validation-20261220": "a" * 64,
            "version/0.1": "b" * 64,
        }

    def test_explicit_known_task_branch_is_accepted(self):
        context = validate_write_target(
            "test/write-guard-validation-20261220",
            default_branch="main",
            resolved=self.refs,
        )
        self.assertEqual(context.name, "test/write-guard-validation-20261220")
        self.assertEqual(context.head_sha, "a" * 64)

    def test_missing_branch_is_rejected(self):
        with self.assertRaises(UnsafeBranchTarget):
            validate_write_target(None, default_branch="main", resolved=self.refs)

    def test_empty_branch_is_rejected(self):
        for value in ("", "   "):
            with self.subTest(value=value), self.assertRaises(UnsafeBranchTarget):
                validate_write_target(value, default_branch="main", resolved=self.refs)

    def test_main_is_rejected_case_insensitively(self):
        for value in ("main", "MAIN", "Main"):
            with self.subTest(value=value), self.assertRaises(UnsafeBranchTarget):
                validate_write_target(value, default_branch="main", resolved=self.refs)

    def test_default_branch_alias_is_rejected(self):
        with self.assertRaises(UnsafeBranchTarget):
            validate_write_target("stable", default_branch="stable", resolved={"stable": "c" * 64})

    def test_unknown_branch_is_rejected_without_fallback(self):
        with self.assertRaises(UnsafeBranchTarget):
            validate_write_target("typo-branch", default_branch="main", resolved=self.refs)

    def test_rejected_target_never_calls_mutation(self):
        calls = []
        with self.assertRaises(UnsafeBranchTarget):
            guarded_write(
                None,
                default_branch="main",
                resolved=self.refs,
                mutate=lambda context: calls.append(context),
            )
        self.assertEqual(calls, [])

    def test_accepted_target_passes_exact_branch_and_sha_to_mutation(self):
        seen = []
        result = guarded_write(
            "version/0.1",
            default_branch="main",
            resolved=self.refs,
            mutate=lambda context: seen.append(context) or "mutated",
        )
        self.assertEqual(result, "mutated")
        self.assertEqual(seen[0].name, "version/0.1")
        self.assertEqual(seen[0].head_sha, "b" * 64)


if __name__ == "__main__":
    unittest.main()
