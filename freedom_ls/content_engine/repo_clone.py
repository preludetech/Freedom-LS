"""Clone one branch of a content repo into a directory."""

from __future__ import annotations

import os
import socket
import ssl
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import urllib3
from dulwich.client import (
    HTTPProxyUnauthorized,
    HTTPUnauthorized,
    get_transport_and_path,
)
from dulwich.config import ConfigDict
from dulwich.errors import GitProtocolError, NotGitRepository
from dulwich.index import build_index_from_tree
from dulwich.objects import Commit, ObjectID
from dulwich.refs import HEADREF, Ref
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

CONNECT_TIMEOUT = 10
CLONE_TIMEOUT = urllib3.Timeout(connect=CONNECT_TIMEOUT, read=60)

# Not all of OSError, which also covers a full disk on this server.
NETWORK_ERRORS = (
    GitProtocolError,
    Urllib3HTTPError,
    ConnectionError,
    TimeoutError,
    socket.gaierror,
    ssl.SSLError,
)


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
    # getaddrinfo repeats an address for each socket type.
    addresses = list(dict.fromkeys(public_addresses(host, port)))
    if not addresses:
        raise socket.gaierror(socket.EAI_NONAME, "no address")
    if len(addresses) == 1:
        return addresses[0]
    # A pool holds one address, so it cannot fall back to the host's others itself.
    for address in addresses:
        try:
            socket.create_connection((address, port), timeout=CONNECT_TIMEOUT).close()
        except OSError:
            continue
        return address
    raise CloneError(UNREACHABLE)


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
        self._chosen_addresses: dict[tuple[str, int], str] = {}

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
        response = super().urlopen(method, url, redirect, headers=headers, **kw)
        if response.status == 403:
            # dulwich reports a 403 as a protocol error, like a failing server.
            response.close()
            raise CloneError(ACCESS_REFUSED)
        return response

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
        origin = (host, port or 443)
        if origin not in self._chosen_addresses:
            self._chosen_addresses[origin] = _address_to_connect_to(*origin)
        address = self._chosen_addresses[origin]
        kwargs = {
            **(pool_kwargs or {}),
            "server_hostname": host,
            "assert_hostname": host,
        }
        return super().connection_from_host(address, port, scheme, kwargs)


def _pool_manager() -> _PublicHostsOnlyPoolManager:
    """The pool manager for the clone's HTTP requests."""
    return _PublicHostsOnlyPoolManager(
        timeout=CLONE_TIMEOUT,
        headers={"User-agent": "freedom-ls"},
        cert_reqs="CERT_REQUIRED",
    )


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


def _fetch_branch(
    clone_url: str, branch: str, token: SecretToken | None, into: Path
) -> str:
    """Fetch only the branch's latest commit into a new repo at `into`, check it out, and
    return the commit.

    `porcelain.clone` fetches every branch and tag of the remote, so this fetches with the
    client instead. The client holds the plain token, so it must stay inside this frame,
    which `clone_branch` drops from every error it raises.
    """
    ref = Ref(b"refs/heads/" + branch.encode())

    def only_the_branch(
        refs: Mapping[Ref, ObjectID], depth: int | None = None
    ) -> list[ObjectID]:
        if ref not in refs:
            raise CloneError(NO_SUCH_BRANCH.format(branch=branch))
        return [refs[ref]]

    # The empty config keeps the server user's git config out.
    client, path = get_transport_and_path(
        clone_url,
        config=ConfigDict(),
        username="x-access-token" if token else None,
        password=token.reveal() if token else None,
        pool_manager=_pool_manager(),
    )
    with Repo.init(str(into), mkdir=True) as repo:
        # A server may ignore the prefix, and it also matches longer branch names, so
        # `only_the_branch` makes the exact choice.
        result = client.fetch(
            path, repo, determine_wants=only_the_branch, depth=1, ref_prefix=[ref]
        )
        commit_id = result.refs[ref]
        commit = repo.get_object(commit_id) if commit_id else None
        if commit_id is None or not isinstance(commit, Commit):
            raise CloneError(NO_SUCH_BRANCH.format(branch=branch))
        repo.refs[ref] = commit_id
        repo.refs.set_symbolic_ref(HEADREF, ref)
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
        commit = _fetch_branch(clone_url, branch, token, into)
    except CloneError as exc:
        error = CloneError(str(exc))
    except PrivateHostError:
        error = CloneError(PRIVATE_ADDRESS)
    except (HTTPUnauthorized, HTTPProxyUnauthorized, NotGitRepository):
        error = CloneError(ACCESS_REFUSED)
    except NETWORK_ERRORS:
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
