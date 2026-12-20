import unittest

from github_write_gateway import guarded_contents_write, WriteVerificationError
from test_write_branch_guard import UnsafeBranchTarget


class FakeGitHub:
    def __init__(self):
        self.head = "a" * 64
        self.files = {}
        self.commits = {}
        self.mutations = 0

    def resolve_branch(self, branch):
        return {"name": branch, "head_sha": self.head}

    def mutate(self, *, path, content, message, branch):
        self.mutations += 1
        self.asserted_branch = branch
        commit_sha = "c" * 64
        blob_sha = "d" * 64
        self.files[(branch, path)] = {"content": content, "sha": blob_sha}
        self.commits[commit_sha] = {"parents": [{"sha": self.head}]}
        self.head = commit_sha
        return {"commit_sha": commit_sha}

    def read_file(self, *, path, ref):
        return self.files[(ref, path)]

    def read_commit(self, sha):
        return self.commits[sha]

    def read_branch_head(self, branch):
        return self.head

    def invoke(self, branch="work/safe-task"):
        return guarded_contents_write(
            branch=branch,
            default_branch="main",
            path="docs/test.txt",
            content="safe content\n",
            message="test: exercise guarded write",
            resolve_branch=self.resolve_branch,
            mutate=self.mutate,
            read_file=self.read_file,
            read_commit=self.read_commit,
            read_branch_head=self.read_branch_head,
        )


class GitHubWriteGatewayTests(unittest.TestCase):
    def test_positive_explicit_task_branch_write_and_readback(self):
        gh = FakeGitHub()
        receipt = gh.invoke()
        self.assertEqual(gh.mutations, 1)
        self.assertEqual(gh.asserted_branch, "work/safe-task")
        self.assertEqual(receipt.branch, "work/safe-task")
        self.assertEqual(receipt.before_sha, "a" * 64)
        self.assertEqual(receipt.commit_sha, "c" * 64)
        self.assertEqual(receipt.blob_sha, "d" * 64)

    def test_missing_branch_rejected_before_resolution_or_mutation(self):
        gh = FakeGitHub()
        with self.assertRaises(UnsafeBranchTarget):
            gh.invoke(None)
        self.assertEqual(gh.mutations, 0)

    def test_main_rejected_before_mutation(self):
        gh = FakeGitHub()
        with self.assertRaises(UnsafeBranchTarget):
            gh.invoke("main")
        self.assertEqual(gh.mutations, 0)

    def test_default_branch_alias_rejected_before_mutation(self):
        gh = FakeGitHub()
        with self.assertRaises(UnsafeBranchTarget):
            guarded_contents_write(
                branch="stable", default_branch="stable", path="x", content="x", message="x",
                resolve_branch=gh.resolve_branch, mutate=gh.mutate, read_file=gh.read_file,
                read_commit=gh.read_commit, read_branch_head=gh.read_branch_head,
            )
        self.assertEqual(gh.mutations, 0)

    def test_wrong_commit_parent_is_detected(self):
        gh = FakeGitHub()
        gh.read_commit = lambda sha: {"parents": [{"sha": "e" * 64}]}
        with self.assertRaises(WriteVerificationError):
            gh.invoke()
        self.assertEqual(gh.mutations, 1)

    def test_content_mismatch_is_detected(self):
        gh = FakeGitHub()
        gh.read_file = lambda *, path, ref: {"content": "tampered", "sha": "d" * 64}
        with self.assertRaises(WriteVerificationError):
            gh.invoke()

    def test_wrong_branch_head_is_detected(self):
        gh = FakeGitHub()
        gh.read_branch_head = lambda branch: "f" * 64
        with self.assertRaises(WriteVerificationError):
            gh.invoke()

    def test_missing_commit_sha_is_detected(self):
        gh = FakeGitHub()
        gh.mutate = lambda **kwargs: {"commit_sha": None}
        with self.assertRaises(WriteVerificationError):
            gh.invoke()


if __name__ == "__main__":
    unittest.main()
