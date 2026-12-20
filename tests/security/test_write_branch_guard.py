"""Fail-closed branch target guard for agent-assisted GitHub writes.

This is a local policy gate. It does not protect GitHub refs from other credentials,
connectors, collaborators, or direct API calls that bypass this adapter.
"""
from dataclasses import dataclass
from typing import Callable, TypeVar

T = TypeVar("T")


class UnsafeBranchTarget(ValueError):
    """Raised before mutation when a write target is unsafe or unresolved."""


@dataclass(frozen=True)
class BranchContext:
    name: str
    head_sha: str


def validate_write_target(
    branch: str | None,
    *,
    default_branch: str,
    resolved: dict[str, str],
) -> BranchContext:
    """Require a known, explicit, non-default, non-main branch and known head SHA."""
    if not isinstance(branch, str) or not branch.strip():
        raise UnsafeBranchTarget("An explicit non-empty branch is required.")
    target = branch.strip()
    if target.casefold() == "main":
        raise UnsafeBranchTarget("Direct development writes to main are forbidden.")
    if target.casefold() == default_branch.casefold():
        raise UnsafeBranchTarget("Writes to the repository default branch are forbidden.")
    head = resolved.get(target)
    if not head:
        raise UnsafeBranchTarget("Branch is unknown or unresolved; refusing fallback.")
    return BranchContext(name=target, head_sha=head)


def guarded_write(
    branch: str | None,
    *,
    default_branch: str,
    resolved: dict[str, str],
    mutate: Callable[[BranchContext], T],
) -> T:
    """Validate before invoking the mutation callback; never infer a fallback branch."""
    context = validate_write_target(
        branch, default_branch=default_branch, resolved=resolved
    )
    return mutate(context)
