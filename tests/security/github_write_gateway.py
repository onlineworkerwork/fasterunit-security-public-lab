"""Fail-closed gateway for GitHub Contents API writes.

All repository write adapters should route create/update operations through this
function. This is application-side enforcement only; it cannot intercept other
credentials, connectors, or direct API calls that bypass the gateway.
"""
from dataclasses import dataclass
from typing import Callable, Mapping, Any

from test_write_branch_guard import validate_write_target


class WriteVerificationError(RuntimeError):
    """Raised when GitHub's post-write evidence does not match the intent."""


@dataclass(frozen=True)
class VerifiedWrite:
    branch: str
    path: str
    before_sha: str
    commit_sha: str
    blob_sha: str


def guarded_contents_write(
    *,
    branch: str | None,
    default_branch: str,
    path: str,
    content: str,
    message: str,
    resolve_branch: Callable[[str], Mapping[str, str]],
    mutate: Callable[..., Mapping[str, Any]],
    read_file: Callable[..., Mapping[str, str]],
    read_commit: Callable[[str], Mapping[str, Any]],
    read_branch_head: Callable[[str], str],
) -> VerifiedWrite:
    """Perform one explicit-branch write and verify branch, parent, and content."""
    from test_write_branch_guard import UnsafeBranchTarget

    if not isinstance(branch, str) or not branch.strip():
        raise UnsafeBranchTarget("An explicit non-empty branch is required.")

    target = branch.strip()
    resolved = resolve_branch(target)
    canonical = resolved.get("name")
    before_sha = resolved.get("head_sha")
    if canonical != target or not before_sha:
        raise UnsafeBranchTarget("Branch resolution mismatch or missing head SHA.")

    context = validate_write_target(
        target, default_branch=default_branch, resolved={canonical: before_sha}
    )

    # Never omit branch from the mutation callback.
    result = mutate(path=path, content=content, message=message, branch=context.name)
    commit_sha = result.get("commit_sha")
    if not commit_sha:
        raise WriteVerificationError("Mutation returned no commit SHA.")

    commit = read_commit(commit_sha)
    parents = commit.get("parents", [])
    parent_shas = [p.get("sha") for p in parents if isinstance(p, Mapping)]
    if parent_shas != [before_sha]:
        raise WriteVerificationError("Commit parent does not match the pre-write branch head.")

    observed = read_file(path=path, ref=context.name)
    if observed.get("content") != content or not observed.get("sha"):
        raise WriteVerificationError("Read-after-write content or blob SHA mismatch.")

    if read_branch_head(context.name) != commit_sha:
        raise WriteVerificationError("Target branch head does not point to the returned commit.")

    return VerifiedWrite(context.name, path, before_sha, commit_sha, observed["sha"])
