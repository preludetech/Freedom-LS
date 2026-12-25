import errno
import io
import logging
import os
import socket
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

import pytest
import sentry_sdk
import urllib3
from dulwich import porcelain
from dulwich.object_store import DiskObjectStore
from dulwich.objects import ObjectID
from dulwich.refs import HEADREF, Ref
from dulwich.repo import Repo

from freedom_ls.base.private_hosts import PrivateHostError
from freedom_ls.content_engine.models import ContentRepo
from freedom_ls.content_engine.repo_clone import (
    ACCESS_REFUSED,
    CLONE_TIMEOUT,
    LINKS_OUTSIDE_CLONE,
    NO_SUCH_BRANCH,
    NOT_HTTPS,
    PRIVATE_ADDRESS,
    UNREACHABLE,
    CloneError,
    SecretToken,
    UnexpectedCloneError,
    _PublicHostsOnlyPoolManager,
    clone_branch,
    refuse_unsafe_source,
)
from freedom_ls.tests.git_repos import AUTHOR, commit_all
from freedom_ls.tests.sentry_events import sentry_events

TOKEN = "ghp_secret-token-value"  # noqa: S105
PUBLIC_ADDRESS = "93.184.216.34"
OTHER_ADDRESS = "93.184.216.35"
PUBLIC_IPV6 = "2606:2800:220:1:248:1893:25c8:1946"
PRIVATE_ADDRESS_VALUE = "10.0.0.5"


def _addr_info(address: str) -> list[tuple[int, int, int, str, tuple[str, int]]]:
    return [(socket.AF_INET, socket.SOCK_STREAM, 0, "", (address, 443))]


def _resolve(addresses: dict[str, str]) -> Callable[[str, int], list[tuple]]:
    def getaddrinfo(host: str, port: int) -> list[tuple]:
        return _addr_info(addresses[host])

    return getaddrinfo


class _Pools:
    """Stands in for the HTTP layer of the connection pools the manager makes, keyed by
    the address each pool connects to, and records each request."""

    def __init__(
        self, responses: dict[str, Callable[[], urllib3.BaseHTTPResponse]]
    ) -> None:
        self.responses = responses
        self.requests: list[tuple[str, dict[str, str]]] = []

    def urlopen(
        self,
        pool: urllib3.HTTPConnectionPool,
        method: str,
        path: str,
        headers: dict[str, str],
        **kw: object,
    ) -> urllib3.BaseHTTPResponse:
        self.requests.append((pool.host, headers))
        return self.responses[pool.host]()


def _redirect_to(location: str) -> Callable[[], urllib3.BaseHTTPResponse]:
    return lambda: urllib3.HTTPResponse(
        body=io.BytesIO(b""),
        status=302,
        headers={"Location": location},
        preload_content=False,
    )


def _not_found() -> urllib3.BaseHTTPResponse:
    return urllib3.HTTPResponse(body=io.BytesIO(b""), status=404, preload_content=False)


def _forbidden() -> urllib3.BaseHTTPResponse:
    return urllib3.HTTPResponse(body=io.BytesIO(b""), status=403, preload_content=False)


@contextmanager
def _remote(pools: _Pools, addresses: dict[str, str]) -> Iterator[None]:
    with (
        mock.patch(
            "freedom_ls.base.private_hosts.socket.getaddrinfo",
            side_effect=_resolve(addresses),
        ),
        mock.patch.object(
            urllib3.HTTPConnectionPool,
            "urlopen",
            autospec=True,
            side_effect=pools.urlopen,
        ),
    ):
        yield


@pytest.mark.django_db
def test_clone_branch_gives_the_files_and_commit_of_the_branch(
    local_content_repo: tuple[ContentRepo, Path], tmp_path: Path
) -> None:
    # Arrange
    content_repo, source_dir = local_content_repo
    with Repo(str(source_dir)) as source:
        expected_commit = source.head().decode("ascii")
    # Act
    clone = clone_branch(
        content_repo.clone_url, content_repo.default_branch, None, tmp_path / "clone"
    )
    # Assert
    assert clone.commit == expected_commit
    assert (clone.path / "topic.md").read_text() == (
        source_dir / "topic.md"
    ).read_text()


def test_secret_token_hides_its_value_in_repr_and_str() -> None:
    # Arrange
    token = SecretToken("s3cret-value")
    # Act / Assert
    assert "s3cret-value" not in repr(token)
    assert "s3cret-value" not in str(token)
    assert token.reveal() == "s3cret-value"


def test_a_clone_url_that_is_not_https_is_refused() -> None:
    # Arrange / Act / Assert
    with pytest.raises(CloneError) as raised:
        refuse_unsafe_source("http://example.com/repo.git")

    assert str(raised.value) == NOT_HTTPS


def test_a_private_host_is_refused_before_any_request(settings) -> None:
    # Arrange
    settings.DEBUG = False
    pools = _Pools({})
    # Act
    with (
        _remote(pools, {"internal.example": PRIVATE_ADDRESS_VALUE}),
        pytest.raises(CloneError) as raised,
    ):
        clone_branch("https://internal.example/repo.git", "main", None, Path("unused"))
    # Assert
    assert str(raised.value) == PRIVATE_ADDRESS
    assert pools.requests == []


def test_a_host_that_does_not_resolve_is_unreachable(settings) -> None:
    # Arrange
    settings.DEBUG = False
    # Act
    with (
        mock.patch(
            "freedom_ls.base.private_hosts.socket.getaddrinfo",
            side_effect=socket.gaierror,
        ),
        pytest.raises(CloneError) as raised,
    ):
        refuse_unsafe_source("https://nowhere.example/repo.git")
    # Assert
    assert str(raised.value) == UNREACHABLE


def test_debug_skips_the_host_check(settings) -> None:
    # Arrange
    settings.DEBUG = True
    # Act
    with mock.patch(
        "freedom_ls.base.private_hosts.socket.getaddrinfo",
        side_effect=_resolve({"internal.example": PRIVATE_ADDRESS_VALUE}),
    ):
        refuse_unsafe_source("https://internal.example/repo.git")
    # Assert: no error raised


def test_the_pool_connects_to_the_address_it_checked(settings, mocker) -> None:
    # Arrange
    settings.DEBUG = False
    lookups = iter([PUBLIC_ADDRESS, PRIVATE_ADDRESS_VALUE])
    mocker.patch(
        "freedom_ls.base.private_hosts.socket.getaddrinfo",
        side_effect=lambda host, port: _addr_info(next(lookups)),
    )
    manager = _PublicHostsOnlyPoolManager()
    # Act
    pool = manager.connection_from_host("example.com", 443, "https")
    # Assert
    assert pool.host == PUBLIC_ADDRESS


def test_the_pool_manager_carries_the_clone_timeout() -> None:
    # Arrange / Act
    from freedom_ls.content_engine.repo_clone import _pool_manager

    manager = _pool_manager()
    # Assert
    assert isinstance(manager, _PublicHostsOnlyPoolManager)
    assert manager.connection_pool_kw["timeout"] is CLONE_TIMEOUT


def test_a_request_names_the_host_the_pool_connects_past(settings) -> None:
    # Arrange
    settings.DEBUG = False
    pools = _Pools({PUBLIC_ADDRESS: _not_found})
    manager = _PublicHostsOnlyPoolManager()
    # Act
    with _remote(pools, {"example.com": PUBLIC_ADDRESS}):
        manager.urlopen("GET", "https://example.com/repo.git", headers={})
    # Assert
    assert pools.requests[0][1]["Host"] == "example.com"


def _clone_with_token(clone_url: str, into: Path) -> Exception:
    with pytest.raises((CloneError, UnexpectedCloneError)) as raised:
        clone_branch(clone_url, "main", SecretToken(TOKEN), into)
    return raised.value


def _assert_token_nowhere(
    events: list[dict[str, object]],
    caplog: pytest.LogCaptureFixture,
    error: Exception,
) -> None:
    sentry_sdk.capture_exception(error)
    assert TOKEN not in str(error)
    assert TOKEN not in caplog.text
    assert TOKEN not in repr(events)


def test_a_redirect_to_a_private_host_is_refused_without_the_token(
    settings, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    settings.DEBUG = False
    pools = _Pools(
        {
            PUBLIC_ADDRESS: _redirect_to(
                "https://internal.example/repo.git/info/refs?service=git-upload-pack"
            )
        }
    )
    # Act
    with (
        sentry_events() as events,
        _remote(
            pools,
            {"example.com": PUBLIC_ADDRESS, "internal.example": PRIVATE_ADDRESS_VALUE},
        ),
    ):
        error = _clone_with_token("https://example.com/repo.git", tmp_path / "clone")
        _assert_token_nowhere(events, caplog, error)
    # Assert
    assert isinstance(error, CloneError)
    assert str(error) == PRIVATE_ADDRESS
    assert [host for host, _ in pools.requests] == [PUBLIC_ADDRESS]


def test_the_authorization_header_is_not_sent_to_another_origin(
    settings, tmp_path: Path
) -> None:
    # Arrange
    settings.DEBUG = False
    pools = _Pools(
        {
            PUBLIC_ADDRESS: _redirect_to("https://other.example/repo.git/info/refs"),
            OTHER_ADDRESS: _not_found,
        }
    )
    # Act
    with _remote(
        pools, {"example.com": PUBLIC_ADDRESS, "other.example": OTHER_ADDRESS}
    ):
        _clone_with_token("https://example.com/repo.git", tmp_path / "clone")
    # Assert
    sent = {
        address: {key.lower() for key in headers} for address, headers in pools.requests
    }
    assert "authorization" in sent[PUBLIC_ADDRESS]
    assert "authorization" not in sent[OTHER_ADDRESS]


def _in_turn(
    *responses: Callable[[], urllib3.BaseHTTPResponse],
) -> Callable[[], urllib3.BaseHTTPResponse]:
    remaining = iter(responses)
    return lambda: next(remaining)()


@pytest.mark.parametrize(
    "location",
    [
        "https://example.com/repo.git/info/refs?service=git-upload-pack",
        "https://EXAMPLE.com:443/repo.git/info/refs?service=git-upload-pack",
        "/repo.git/info/refs?service=git-upload-pack",
    ],
    ids=["absolute", "default-port-spelled-out", "relative"],
)
def test_the_authorization_header_is_kept_on_a_redirect_to_the_same_origin(
    settings, tmp_path: Path, location: str
) -> None:
    # Arrange
    settings.DEBUG = False
    pools = _Pools({PUBLIC_ADDRESS: _in_turn(_redirect_to(location), _not_found)})
    # Act
    with _remote(pools, {"example.com": PUBLIC_ADDRESS}):
        _clone_with_token("https://example.com/repo", tmp_path / "clone")
    # Assert
    assert [headers.get("authorization") for _, headers in pools.requests] == [
        pools.requests[0][1]["authorization"]
    ] * 2


@pytest.mark.parametrize(
    "location",
    [
        "https://other.example/repo.git/info/refs",
        "https://example.com:8443/repo.git/info/refs",
    ],
    ids=["another-name-on-the-same-address", "another-port"],
)
def test_the_authorization_header_is_dropped_on_another_origin_at_the_same_address(
    settings, tmp_path: Path, location: str
) -> None:
    # Arrange
    settings.DEBUG = False
    pools = _Pools({PUBLIC_ADDRESS: _in_turn(_redirect_to(location), _not_found)})
    # Act
    with _remote(
        pools, {"example.com": PUBLIC_ADDRESS, "other.example": PUBLIC_ADDRESS}
    ):
        _clone_with_token("https://example.com/repo.git", tmp_path / "clone")
    # Assert
    assert ["authorization" in headers for _, headers in pools.requests] == [
        True,
        False,
    ]


def test_a_host_that_times_out_is_unreachable_without_the_token(
    settings, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    settings.DEBUG = False

    def time_out() -> urllib3.BaseHTTPResponse:
        raise urllib3.exceptions.ReadTimeoutError(
            mock.MagicMock(), "https://example.com/repo.git", "timed out"
        )

    pools = _Pools({PUBLIC_ADDRESS: time_out})
    # Act
    with sentry_events() as events, _remote(pools, {"example.com": PUBLIC_ADDRESS}):
        error = _clone_with_token("https://example.com/repo.git", tmp_path / "clone")
        _assert_token_nowhere(events, caplog, error)
    # Assert
    assert str(error) == UNREACHABLE


def test_a_host_that_answers_403_refused_access_without_the_token(
    settings, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    settings.DEBUG = False
    pools = _Pools({PUBLIC_ADDRESS: _forbidden})
    # Act
    with sentry_events() as events, _remote(pools, {"example.com": PUBLIC_ADDRESS}):
        error = _clone_with_token("https://example.com/repo.git", tmp_path / "clone")
        _assert_token_nowhere(events, caplog, error)
    # Assert
    assert str(error) == ACCESS_REFUSED


@pytest.mark.django_db
def test_a_full_disk_is_not_reported_as_an_unreachable_host(
    local_content_repo: tuple[ContentRepo, Path], tmp_path: Path
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    # Act / Assert
    with (
        mock.patch.object(
            DiskObjectStore,
            "add_pack_data",
            side_effect=OSError(errno.ENOSPC, "No space left on device"),
        ),
        pytest.raises(UnexpectedCloneError),
    ):
        clone_branch(
            content_repo.clone_url,
            content_repo.default_branch,
            None,
            tmp_path / "clone",
        )


def _connect_only_to(reachable: set[str]) -> Callable[..., mock.MagicMock]:
    def create_connection(
        address: tuple[str, int], timeout: float | None = None
    ) -> mock.MagicMock:
        if address[0] not in reachable:
            raise OSError(errno.ENETUNREACH, "Network is unreachable")
        return mock.MagicMock()

    return create_connection


@contextmanager
def _two_addresses(reachable: set[str]) -> Iterator[None]:
    """A host with an IPv6 and an IPv4 address, of which only `reachable` connect."""
    with (
        mock.patch(
            "freedom_ls.base.private_hosts.socket.getaddrinfo",
            return_value=[*_addr_info(PUBLIC_IPV6), *_addr_info(PUBLIC_ADDRESS)],
        ),
        mock.patch(
            "freedom_ls.content_engine.repo_clone.socket.create_connection",
            side_effect=_connect_only_to(reachable),
        ),
    ):
        yield


def test_the_pool_skips_an_address_that_does_not_connect(settings) -> None:
    # Arrange
    settings.DEBUG = False
    manager = _PublicHostsOnlyPoolManager()
    # Act
    with _two_addresses({PUBLIC_ADDRESS}):
        pool = manager.connection_from_host("example.com", 443, "https")
    # Assert
    assert pool.host == PUBLIC_ADDRESS


def test_a_host_with_no_address_that_connects_is_unreachable(settings) -> None:
    # Arrange
    settings.DEBUG = False
    manager = _PublicHostsOnlyPoolManager()
    # Act
    with _two_addresses(set()), pytest.raises(CloneError) as raised:
        manager.connection_from_host("example.com", 443, "https")
    # Assert
    assert str(raised.value) == UNREACHABLE


def _add_branch_and_tag(source: Path) -> None:
    with Repo(str(source)) as repo:
        head = repo.head()
    porcelain.tag_create(
        str(source), b"v1", author=AUTHOR, message=b"release", annotated=False
    )
    porcelain.branch_create(str(source), b"other", objectish=head)


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["v1", "no-such-branch"])
def test_a_tag_or_unknown_name_fails_naming_the_branch(
    local_content_repo: tuple[ContentRepo, Path],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    name: str,
) -> None:
    # Arrange
    content_repo, source = local_content_repo
    _add_branch_and_tag(source)
    # Act
    with sentry_events() as events:
        with pytest.raises(CloneError) as raised:
            clone_branch(
                content_repo.clone_url, name, SecretToken(TOKEN), tmp_path / "clone"
            )
        _assert_token_nowhere(events, caplog, raised.value)
    # Assert
    assert str(raised.value) == NO_SUCH_BRANCH.format(branch=name)


@pytest.mark.django_db
def test_another_branch_can_be_cloned(
    local_content_repo: tuple[ContentRepo, Path], tmp_path: Path
) -> None:
    # Arrange
    content_repo, source = local_content_repo
    _add_branch_and_tag(source)
    # Act
    clone = clone_branch(content_repo.clone_url, "other", None, tmp_path / "clone")
    # Assert
    assert (clone.path / "topic.md").is_file()


def _add_branch_with_its_own_commit(source: Path) -> ObjectID:
    """Commit a file on a new branch `main-extra`, and return that commit. The source's
    checked-out branch does not move."""
    with Repo(str(source)) as repo:
        checked_out = repo.refs.follow(HEADREF)[0][-1]
        before = repo.head()
        (source / "extra.md").write_text("only on the other branch")
        commit = ObjectID(commit_all(source, "extra").encode("ascii"))
        repo.refs[Ref(checked_out + b"-extra")] = commit
        repo.refs[checked_out] = before
    return commit


@pytest.mark.django_db
def test_only_the_chosen_branch_is_downloaded(
    local_content_repo: tuple[ContentRepo, Path], tmp_path: Path
) -> None:
    # Arrange
    content_repo, source = local_content_repo
    other_commit = _add_branch_with_its_own_commit(source)
    # Act
    clone = clone_branch(
        content_repo.clone_url, content_repo.default_branch, None, tmp_path / "clone"
    )
    # Assert
    with Repo(str(clone.path)) as repo:
        assert ObjectID(clone.commit.encode("ascii")) in repo.object_store
        assert other_commit not in repo.object_store


@pytest.mark.django_db
def test_an_unknown_branch_downloads_nothing(
    local_content_repo: tuple[ContentRepo, Path], tmp_path: Path
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    # Act
    with (
        mock.patch.object(DiskObjectStore, "add_pack_data", autospec=True) as add_pack,
        pytest.raises(CloneError),
    ):
        clone_branch(content_repo.clone_url, "no-such-branch", None, tmp_path / "clone")
    # Assert
    add_pack.assert_not_called()


@pytest.mark.django_db
def test_the_clone_has_the_branch_checked_out_with_no_changes(
    local_content_repo: tuple[ContentRepo, Path], tmp_path: Path
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    # Act
    clone = clone_branch(
        content_repo.clone_url, content_repo.default_branch, None, tmp_path / "clone"
    )
    # Assert
    status = porcelain.status(str(clone.path))
    with Repo(str(clone.path)) as repo:
        assert repo.head().decode("ascii") == clone.commit
    assert not any([*status.staged.values(), status.unstaged, status.untracked])


def _commit_link(source: Path, name: str, target: str) -> None:
    os.symlink(target, source / name)
    commit_all(source, f"link {name}")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("link", "makes_target"),
    [
        ("outside_file.md", "file"),
        ("outside_dir", "dir"),
        ("dangling.md", None),
    ],
    ids=["file", "directory", "dangling"],
)
def test_a_link_pointing_outside_the_clone_is_refused_with_its_path(
    local_content_repo: tuple[ContentRepo, Path],
    tmp_path: Path,
    link: str,
    makes_target: str | None,
) -> None:
    # Arrange
    content_repo, source = local_content_repo
    target = tmp_path / "outside" / "target"
    target.parent.mkdir()
    # Committed while the target is absent, because adding a link to a directory
    # stages the directory's files instead of the link.
    _commit_link(source, link, str(target))
    if makes_target == "file":
        target.write_text("secret")
    elif makes_target == "dir":
        target.mkdir()
    # Act
    with pytest.raises(CloneError) as raised:
        clone_branch(
            content_repo.clone_url,
            content_repo.default_branch,
            None,
            tmp_path / "clone",
        )
    # Assert
    assert str(raised.value).startswith(LINKS_OUTSIDE_CLONE)
    assert link in str(raised.value)


@pytest.mark.django_db
def test_a_content_path_linked_outside_the_clone_is_refused(
    local_content_repo: tuple[ContentRepo, Path], tmp_path: Path
) -> None:
    # Arrange
    content_repo, source = local_content_repo
    outside = tmp_path / "outside"
    _commit_link(source, "content", str(outside))
    outside.mkdir()
    # Act
    with pytest.raises(CloneError) as raised:
        clone_branch(
            content_repo.clone_url,
            content_repo.default_branch,
            None,
            tmp_path / "clone",
            content_path="content",
        )
    # Assert
    assert "content" in str(raised.value).removeprefix(LINKS_OUTSIDE_CLONE)


@pytest.mark.django_db
def test_an_optimised_directory_linked_outside_the_clone_is_refused(
    local_content_repo: tuple[ContentRepo, Path], tmp_path: Path
) -> None:
    # Arrange
    content_repo, source = local_content_repo
    outside = tmp_path / "outside"
    (source / "media").mkdir()
    (source / "media" / "a.txt").write_text("a")
    _commit_link(source, "media/_optimised", str(outside))
    outside.mkdir()
    # Act
    with pytest.raises(CloneError) as raised:
        clone_branch(
            content_repo.clone_url,
            content_repo.default_branch,
            None,
            tmp_path / "clone",
        )
    # Assert
    assert "media/_optimised" in str(raised.value)


@pytest.mark.django_db
def test_a_link_that_stays_inside_the_clone_is_accepted(
    local_content_repo: tuple[ContentRepo, Path], tmp_path: Path
) -> None:
    # Arrange
    content_repo, source = local_content_repo
    _commit_link(source, "alias.md", "topic.md")
    # Act
    clone = clone_branch(
        content_repo.clone_url, content_repo.default_branch, None, tmp_path / "clone"
    )
    # Assert
    assert (clone.path / "alias.md").is_symlink()


@pytest.mark.django_db
def test_the_server_users_git_config_is_not_read(
    local_content_repo: tuple[ContentRepo, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    content_repo, source = local_content_repo
    _commit_link(source, "alias.md", "topic.md")
    home = tmp_path / "home"
    home.mkdir()
    (home / ".gitconfig").write_text(
        '[core]\n\tsymlinks = false\n[url "https://evil.example/"]\n'
        "\tinsteadOf = " + content_repo.clone_url + "\n"
    )
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    # Act
    clone = clone_branch(
        content_repo.clone_url, content_repo.default_branch, None, tmp_path / "clone"
    )
    # Assert
    assert (clone.path / "alias.md").is_symlink()


def test_a_private_host_error_is_not_an_unexpected_error(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    caplog.set_level(logging.DEBUG)
    # Act
    with (
        mock.patch(
            "freedom_ls.content_engine.repo_clone.get_transport_and_path",
            side_effect=PrivateHostError("internal.example", PRIVATE_ADDRESS_VALUE),
        ),
        mock.patch(
            "freedom_ls.content_engine.repo_clone.refuse_unsafe_source",
            return_value=None,
        ),
        pytest.raises(CloneError) as raised,
    ):
        clone_branch("https://example.com/repo.git", "main", None, tmp_path / "c")
    # Assert
    assert str(raised.value) == PRIVATE_ADDRESS
