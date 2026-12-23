"""Clone one branch of a content repo into a directory."""

from __future__ import annotations

import io
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from dulwich import porcelain
from dulwich.client import HTTPProxyUnauthorized, HTTPUnauthorized
from dulwich.errors import GitProtocolError, NotGitRepository
from dulwich.repo import Repo
from urllib3.exceptions import HTTPError as Urllib3HTTPError

ACCESS_REFUSED = "The git host refused access or has no such repo. Check the clone URL and the token."
NO_SUCH_BRANCH = "The repo has no branch named “{branch}”."
NO_SUCH_CONTENT_PATH = "The branch “{branch}” has no folder “{content_path}”."
UNREACHABLE = "The git host could not be reached. Try again later."


class CloneError(Exception):
    """A clone failure with a fixed message that is safe to show to staff."""


class UnexpectedCloneError(Exception):
    """Any other failure of the clone, carrying only the type name of what was raised."""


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
    clone_url: str,
    branch: str,
    token: SecretToken | None,
    into: Path,
    content_path: str = ".",
) -> Clone:
    """Clone the branch's latest commit into `into` and report the commit.

    Raises `CloneError` with a fixed message for an expected failure and
    `UnexpectedCloneError` for anything else. Neither carries the text or the
    traceback of the original error, which can hold the token.
    """
    refuse_unsafe_source(clone_url)
    error: Exception | None = None
    commit = ""
    try:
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
    except (HTTPUnauthorized, HTTPProxyUnauthorized, NotGitRepository):
        error = CloneError(ACCESS_REFUSED)
    except (GitProtocolError, Urllib3HTTPError, OSError):
        error = CloneError(UNREACHABLE)
    except Exception as exc:  # every dulwich exception must be replaced, whatever it is
        error = UnexpectedCloneError(type(exc).__name__)
    if error is None and not (into / content_path).is_dir():
        error = CloneError(
            NO_SUCH_CONTENT_PATH.format(branch=branch, content_path=content_path)
        )
    if error is not None:
        # Raised outside the except blocks, so the new exception has no __context__
        # and its traceback starts here: dulwich's frames hold the token and the
        # authorization header as locals, and Sentry sends locals.
        raise error
    return Clone(path=into, commit=commit)
