"""Clone one branch of a content repo into a directory."""

from __future__ import annotations

import io
import os
import socket
from collections.abc import Mapping
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import cast
from urllib.parse import urlparse

import urllib3
from dulwich import porcelain
from dulwich.client import HTTPProxyUnauthorized, HTTPUnauthorized
from dulwich.config import ConfigDict
from dulwich.errors import GitProtocolError, NotGitRepository
from dulwich.index import build_index_from_tree
from dulwich.objects import Commit
from dulwich.refs import Ref
from dulwich.repo import Repo
from urllib3.exceptions import HTTPError as Urllib3HTTPError
from urllib3.util import parse_url

from django.conf import settings

from freedom_ls.base.private_hosts import PrivateHostError, public_addresses

ACCESS_REFUSED = "The git host refused access or has no such repo. Check the clone URL and the token."
NO_SUCH_BRANCH = "The repo has no branch named “{branch}”."
NO_SUCH_CONTENT_PATH = "The branch “{branch}” has no folder “{content_path}”."
UNREACHABLE = "The git host could not be reached. Try again later."
PRIVATE_ADDRESS = "The clone URL points to a private network address, which this site does not clone from."
NOT_HTTPS = "The clone URL must start with https://."
LINKS_OUTSIDE_CLONE = (
    "The branch holds links to files outside the repo, which a save does not follow:"
)

CLONE_TIMEOUT = urllib3.Timeout(connect=10, read=60)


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


def _address_to_connect_to(host: str, port: int) -> str:
    """The checked address to connect to for `host`, or `host` itself under `DEBUG`."""
    if settings.DEBUG:
        return host
    addresses = public_addresses(host, port)
    if not addresses:
        raise socket.gaierror(socket.EAI_NONAME, "no address")
    return addresses[0]


def refuse_unsafe_source(clone_url: str) -> None:
    """Refuse a clone source the server must not fetch from."""
    parsed = urlparse(clone_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise CloneError(NOT_HTTPS)
    try:
        if not settings.DEBUG:
            public_addresses(parsed.hostname, parsed.port or 443)
    except PrivateHostError:
        raise CloneError(PRIVATE_ADDRESS) from None
    except socket.gaierror:
        raise CloneError(UNREACHABLE) from None


class _NamedHostPool(urllib3.HTTPSConnectionPool):
    """A pool for one host name that connects to an address of that host."""

    def is_same_host(self, url: str) -> bool:
        # urllib3 drops the Authorization header on a redirect to another host, and
        # would compare the redirect's host name with this pool's address.
        if url.startswith("/"):
            return True
        parsed = parse_url(url)
        return (parsed.scheme, parsed.host, parsed.port or 443) == (
            self.scheme,
            self.assert_hostname,
            self.port,
        )


class _PublicHostsOnlyPoolManager(urllib3.PoolManager):
    """A pool manager that connects only to public addresses, on every redirect hop."""

    def __init__(
        self,
        num_pools: int = 10,
        headers: Mapping[str, str] | None = None,
        **connection_pool_kw: object,
    ) -> None:
        super().__init__(num_pools, headers, **connection_pool_kw)
        self.pool_classes_by_scheme = {
            **self.pool_classes_by_scheme,
            "https": _NamedHostPool,
        }

    def urlopen(
        self, method: str, url: str, *args: object, **kw: object
    ) -> urllib3.BaseHTTPResponse:
        # urllib3's two stub signatures for urlopen disagree, so the arguments are taken
        # loosely; urllib3 itself passes everything after the url by keyword.
        if args:
            raise TypeError("urlopen takes its options by keyword")
        # PoolManager follows a redirect by calling urlopen again, so every hop passes here.
        parsed = parse_url(url)
        if parsed.scheme != "https" or not parsed.host:
            raise CloneError(NOT_HTTPS)
        # The pool connects to an address, so the request must still name the host.
        given = kw.pop("headers", None)
        headers = dict(given) if isinstance(given, Mapping) else dict(self.headers)
        headers["Host"] = (
            parsed.host if parsed.port is None else f"{parsed.host}:{parsed.port}"
        )
        redirect = bool(kw.pop("redirect", True))
        return super().urlopen(method, url, redirect, headers=headers, **kw)

    def connection_from_host(
        self,
        host: str | None,
        port: int | None = None,
        scheme: str | None = "http",
        pool_kwargs: dict[str, object] | None = None,
    ) -> urllib3.HTTPConnectionPool:
        # Connect to the address that passed the check, not to a second lookup, so a host
        # whose DNS answer changes between the two cannot reach a private address. TLS
        # still verifies the certificate against the host name.
        if host is None:
            raise CloneError(NOT_HTTPS)
        address = _address_to_connect_to(host, port or 443)
        kwargs = {
            **(pool_kwargs or {}),
            "server_hostname": host,
            "assert_hostname": host,
        }
        return super().connection_from_host(address, port, scheme, kwargs)


def _pool_manager() -> str:
    """The pool manager for the clone's HTTP requests.

    `porcelain.clone` annotates its pass-through keyword arguments as refspecs, but
    forwards `pool_manager` to the transport, so the cast to `str` only sets that
    annotation aside.
    """
    pool_manager = _PublicHostsOnlyPoolManager(
        timeout=CLONE_TIMEOUT,
        headers={"User-agent": "freedom-ls"},
        cert_reqs="CERT_REQUIRED",
    )
    return cast("str", pool_manager)


def _links_outside(root: Path) -> list[str]:
    """Repo-relative paths of links under `root` whose target is outside it."""
    real_root = os.path.realpath(root)
    outside: list[str] = []
    for directory, subdirs, files in os.walk(root, followlinks=False):
        if directory == str(root) and ".git" in subdirs:
            subdirs.remove(".git")
        for name in [*subdirs, *files]:
            path = Path(directory) / name
            if not path.is_symlink():
                continue
            target = os.path.realpath(path)
            if os.path.commonpath([real_root, target]) != real_root:
                outside.append(path.relative_to(root).as_posix())
    return sorted(outside)


def _checkout_branch(into: Path, branch: str) -> str:
    """Build the working tree from the remote branch and return its commit."""
    ref = Ref(b"refs/remotes/origin/" + branch.encode())
    with Repo(str(into)) as repo:
        if ref not in repo.refs:
            raise CloneError(NO_SUCH_BRANCH.format(branch=branch))
        commit_id = repo.refs[ref]
        commit = repo.get_object(commit_id)
        if not isinstance(commit, Commit):
            raise CloneError(NO_SUCH_BRANCH.format(branch=branch))
        # Reads no git config, unlike a porcelain checkout, which reads the server user's.
        build_index_from_tree(
            str(into), repo.index_path(), repo.object_store, commit.tree
        )
        return commit_id.decode("ascii")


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
            checkout=False,
            config=ConfigDict(),
            errstream=io.BytesIO(),
            pool_manager=_pool_manager(),
        )
        if token is None:
            clone().close()
        else:
            # Unwrapped only in this call, so no local in this frame holds the plain token.
            clone(username="x-access-token", password=token.reveal()).close()
        commit = _checkout_branch(into, branch)
    except CloneError as exc:
        error = CloneError(str(exc))
    except PrivateHostError:
        error = CloneError(PRIVATE_ADDRESS)
    except ValueError as exc:
        if "is not a valid branch or tag" not in str(exc):
            error = UnexpectedCloneError(type(exc).__name__)
        else:
            error = CloneError(NO_SUCH_BRANCH.format(branch=branch))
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
    if error is None:
        outside = _links_outside(into)
        if outside:
            error = CloneError("\n".join([LINKS_OUTSIDE_CLONE, *outside]))
    if error is not None:
        # Raised outside the except blocks, so the new exception has no __context__
        # and its traceback starts here: dulwich's frames hold the token and the
        # authorization header as locals, and Sentry sends locals.
        raise error
    return Clone(path=into, commit=commit)
