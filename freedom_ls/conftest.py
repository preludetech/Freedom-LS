"""Shared pytest fixtures for all tests."""

import tempfile
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlparse

import pytest

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.core.cache import cache
from django.test import Client, override_settings
from django.urls import reverse

from freedom_ls.tests.current_site import django_current_site
from freedom_ls.tests.factories import SiteFactory

# Playwright tests in every app's tests/playwright/ directory, and downstream projects
# that star-import this module, reach these fixtures through the root conftest. Naming
# them keeps the module's own imports (Page, Client, ...) from travelling too.
from freedom_ls.tests.playwright_fixtures import (
    playwright,
    reset_local_storage,
)
from freedom_ls.tests.users import create_user_on

_MD5_HASHER = (
    "django.contrib.auth.hashers.MD5PasswordHasher"  # pragma: allowlist secret
)

if TYPE_CHECKING:
    from pytest_django.fixtures import SettingsWrapper
    from pytest_django.live_server_helper import LiveServer


@pytest.fixture(scope="module", autouse=True)
def _disable_force_site_name() -> Iterator[None]:
    """Ensure FORCE_SITE_NAME is always None during tests.

    Module-scoped, not per test: the live server answers requests on its own
    threads, and one still in flight as a test ends would otherwise read the
    dev settings' pinned name between tests. A read that straddles the next
    test's override also leaves that name cached on `django.conf.settings`
    for the whole of that test, so its requests fail to resolve a site.

    Not session-scoped: in a concrete project this file is a subdirectory
    conftest, and a session fixture would keep the override for the project's
    own tests that run after FLS's. `freedom_ls/` is not a Python package, so
    package scope would fall back to session too.
    """
    with override_settings(FORCE_SITE_NAME=None):
        yield


@pytest.fixture(autouse=True)
def _clear_django_cache() -> Iterator[None]:
    """Empty the cache around every test.

    The API throttles count requests in the cache, and the default LocMemCache
    lives for the whole test process, so counts would otherwise carry from one
    test into the next.
    """
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def _clear_site_cache() -> Iterator[None]:
    """Empty Django's Site cache around every test.

    ForcedSiteHostMiddleware seeds it under the request host, and the cache
    is process-global, so a seeded host would otherwise answer a later test's
    host lookup with the wrong Site.
    """
    Site.objects.clear_cache()
    yield
    Site.objects.clear_cache()


@pytest.fixture(autouse=True)
def _isolate_media_root(settings, tmp_path):
    """Redirect MEDIA_ROOT to a per-test tmp dir.

    Without this, every test that saves a file (an organisation logo, for
    example) writes into the real working-tree media/ directory. upload_to
    keys on a fresh UUID pk, so those files are never overwritten and never
    cleaned up — media/ is gitignored, so the growth is invisible until the
    disk fills up.
    """
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture(autouse=True)
def _disable_preview_overrides(settings):
    """Force both course-access preview overrides off by default.

    settings_dev turns OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE and
    OVERRIDE_COURSE_ACCESS_TO_FREE on for manual QA of the preview modes. Tests run
    under settings_dev, so without this the whole suite would inherit the previews
    and exercise the wrong branch. Pinning them off makes the default contract
    deterministic; tests that need a preview on opt in via override_settings(...).
    """
    settings.OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE = False
    settings.OVERRIDE_COURSE_ACCESS_TO_FREE = False


@pytest.fixture(scope="session", autouse=True)
def fast_password_hasher() -> Iterator[tuple[str, ...]]:
    """Hash passwords with MD5 for the whole test session.

    Argon2 is slow on purpose, and most tests create users. MD5 goes first, so
    new hashes use it. The configured hashers stay after it, so their hashes
    still verify. Session-scoped so it is on before any fixture creates a user.
    It uses `override_settings`, whose `setting_changed` signal clears Django's
    cached hasher list. A plain assignment would leave that cache stale.

    Public, because `from freedom_ls.conftest import *` skips underscore names.
    A concrete project turns it off by defining its own `fast_password_hasher`
    after that import. A test that needs the configured hashers takes
    `production_password_hashers`.

    Yields the configured hashers.
    """
    from django.conf import settings

    # Two registrations (this file, and the root conftest's star-import) can
    # both run in one session, and the second reads the first's MD5 list.
    configured = tuple(
        hasher for hasher in settings.PASSWORD_HASHERS if hasher != _MD5_HASHER
    )
    with override_settings(PASSWORD_HASHERS=[_MD5_HASHER, *configured]):
        yield configured


@pytest.fixture
def production_password_hashers(
    settings: "SettingsWrapper", fast_password_hasher: tuple[str, ...]
) -> None:
    """Hash with the configured password hashers for one test.

    For a test that checks real hashing, such as an Argon2 hash or a hash prefix.
    pytest-django's `settings` fixture restores the MD5 list when the test ends.
    A class or module opts in with
    `@pytest.mark.usefixtures("production_password_hashers")`.
    """
    settings.PASSWORD_HASHERS = list(fast_password_hasher)


def reverse_url(
    live_server: "LiveServer",
    viewname: str,
    urlconf: str | None = None,
    args: Sequence[object] | None = None,
    kwargs: Mapping[str, object] | None = None,
    current_app: str | None = None,
) -> str:
    """Absolute URL of `viewname` on the live server.

    A plain function, not a fixture: several apps' tests import it by hand.
    """
    end = reverse(viewname, urlconf, args, kwargs, current_app)
    return f"{live_server.url}{end}"


@pytest.fixture
def site(request):
    """Create a test site. Can be parametrized with a name."""
    # Check if parametrized with a name
    if hasattr(request, "param"):
        name = request.param
        domain = name.lower()
    else:
        name = "TestSite"
        domain = "testsite"

    return SiteFactory(name=name, domain=domain)


@pytest.fixture
def make_temp_file():
    """Create a temporary YAML file and clean it up after test."""
    temp_file = None

    def _create_file(suffix, content):
        nonlocal temp_file
        with tempfile.NamedTemporaryFile(mode="w", suffix=suffix, delete=False) as f:
            f.write(content)
            temp_file = Path(f.name)
        return temp_file

    yield _create_file

    # Cleanup
    if temp_file and temp_file.exists():
        temp_file.unlink()


@pytest.fixture
def current_site(site: Site) -> Iterator[Site]:
    """Make `site` the answer to Django's own site lookups, and nothing more.

    For apps that may not use `site_aware_models`, so gives no ambient request.
    """
    with django_current_site(site):
        yield site


@pytest.fixture
def logged_in_client():
    """Factory: a Django test client logged in as the given user."""

    def _make(user: AbstractBaseUser) -> Client:
        client = Client()
        client.force_login(user)
        return client

    return _make


@pytest.fixture
def staff_client(
    site: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> Client:
    """The Django admin as a superuser -- admin classes under test here carry
    no role-based narrowing of their own.

    Sets no site context: a test that needs one asks for `mock_site_context`
    or `current_site` as well.
    """
    return logged_in_client(create_user_on(site, is_staff=True, is_superuser=True))


@pytest.fixture
def live_server_site(live_server, site):
    # Update site domain to match the live_server
    parsed_url = urlparse(live_server.url)
    site.domain = parsed_url.netloc
    site.save()
    return site


@pytest.fixture
def database_task_backend(settings) -> None:
    """Switch TASKS to the real database backend, so an enqueued task is a
    `DBTaskResult` row. The test settings default to the immediate backend,
    which runs a task inline and makes `prune_db_task_results` always raise
    `CommandError`. A test that reads the queue across commits also needs
    `transaction=True`."""
    settings.TASKS = {"default": {"BACKEND": "django_tasks_db.DatabaseBackend"}}
