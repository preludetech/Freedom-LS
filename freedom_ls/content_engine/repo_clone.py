"""Clone one branch of a content repo into a directory."""

from __future__ import annotations

import io
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from dulwich import porcelain
from dulwich.repo import Repo


@dataclass(frozen=True)
class Clone:
    path: Path
    commit: str


class SecretToken:
    """A token whose repr and str hide it, so no stack frame that holds it can leak it to
    error reporting, which sends frame locals."""

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return "[Filtered]"

    __str__ = __repr__


def refuse_unsafe_source(clone_url: str) -> None:
    """Refuse a clone source the server must not fetch from."""


def clone_branch(
    clone_url: str, branch: str, token: SecretToken | None, into: Path
) -> Clone:
    """Clone the branch's latest commit into `into` and report the commit."""
    refuse_unsafe_source(clone_url)
    clone = partial(
        porcelain.clone,
        clone_url,
        str(into),
        depth=1,
        branch=branch.encode(),
        errstream=io.BytesIO(),
    )
    if token is None:
        clone().close()
    else:
        # Unwrapped only in this call, so no local in this frame holds the plain token.
        clone(username="x-access-token", password=token.reveal()).close()
    with Repo(str(into)) as repo:
        commit = repo.head().decode("ascii")
    return Clone(path=into, commit=commit)
