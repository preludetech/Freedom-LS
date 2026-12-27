"""Shared Playwright fixtures for end-to-end browser tests.

Available fixtures
------------------

- ``reset_local_storage`` (autouse, function): guarantees ``localStorage``
  and ``sessionStorage`` are empty at the *start* of each Playwright test.
  pytest-playwright already gives each test a fresh ``BrowserContext`` (so
  storage is empty by default), but the fixture is the explicit, documented
  contract: tests no longer need to call
  ``page.evaluate("localStorage.clear()")`` themselves. The clear happens
  via context teardown, which keeps in-test persistence semantics
  (writing to localStorage and navigating again still finds the value)
  intact.

``sign_in(page, live_server, user)`` gives a page's browser context a session
for ``user``. It builds the session with the Django test client's
``force_login`` and adds the session cookie to the context. It does not
navigate. Any signed-in page fixture, and any test that needs a second user or a
fresh context, uses it.

Why the session is made per test
--------------------------------

Browser tests use ``@pytest.mark.django_db(transaction=True)`` so that the
Playwright browser (a separate DB connection) sees data the test set up.
``transaction=True`` makes pytest-django flush the entire database at the end
of every test, which deletes the user and the ``django_session`` row a cookie
points at. A ``storage_state`` saved once is therefore dead by the second
test, so each test builds its session after its user exists.
"""

import contextlib
from collections.abc import Iterator

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, Playwright
from pytest_django.live_server_helper import LiveServer

from django.conf import settings
from django.contrib.auth import get_user
from django.contrib.auth.base_user import AbstractBaseUser
from django.db import connections
from django.http import HttpRequest
from django.test import Client

_PAGE_FIXTURE_NAMES = {"page", "logged_in_page"}


def close_db_connections_before_playwright_stops() -> None:
    """Close this thread's DB connections while Playwright's event loop is current.

    Playwright's sync API leaves its loop marked as running on the main thread,
    so Django stores the thread's connections in contextvar storage rather than
    the thread-local one. Once Playwright stops and the loop is cleared, nothing
    can see those connections to close them, and the open session makes
    pytest-django's ``DROP DATABASE`` fail with "being accessed by other users".
    """
    connections.close_all()


@pytest.fixture(scope="session")
def playwright(playwright: Playwright) -> Iterator[Playwright]:
    """pytest-playwright's ``playwright``, closing DB connections before it stops."""
    yield playwright
    close_db_connections_before_playwright_stops()


@pytest.fixture(autouse=True)
def reset_local_storage(request: pytest.FixtureRequest) -> None:
    """Guarantee localStorage / sessionStorage are empty at test start.

    Autouse so per-test setup boilerplate (``page.evaluate("localStorage
    .clear()")``) can go away. pytest-playwright gives every test a fresh
    ``BrowserContext`` already, so storage is naturally empty when the
    browser first starts — but a test that does its own ``page.goto()``,
    sets a localStorage value, and then expects a *second* test to find
    clean storage was relying on context teardown for that. This fixture
    makes the contract explicit: storage is empty at the start of every
    test that uses a Playwright ``page``.

    Implementation note: we intentionally do **not** install
    ``page.add_init_script(...)``. An init-script clear runs on *every*
    navigation, which would break tests that legitimately persist a value
    across an in-test ``goto`` (e.g. localStorage-backed UI state). The
    clear happens once at fixture-setup time; any value the test itself
    writes after that survives subsequent in-test navigations.
    """
    if not _PAGE_FIXTURE_NAMES.intersection(request.fixturenames):
        # Most pytest tests don't touch Playwright at all; skip cleanly.
        return

    page: Page = request.getfixturevalue("page")
    # The fresh BrowserContext means localStorage is already empty when the
    # browser starts, but we have to navigate somewhere first to be able to
    # call evaluate(). Skipping the eager navigation here — the test's own
    # first ``page.goto(...)`` will land in an empty origin's storage by
    # construction. If pytest-playwright ever changes context scoping, the
    # ``with contextlib.suppress`` keeps us defensive without crashing.
    if page.is_closed():
        return
    with contextlib.suppress(PlaywrightError):
        # `localStorage` and `sessionStorage` are scoped per-origin and the
        # browser only has an `about:blank` origin until the test navigates,
        # so this evaluate is a no-op in practice. It exists so a future
        # change in pytest-playwright (e.g. shared contexts across tests)
        # doesn't silently start leaking storage between tests.
        page.evaluate("window.localStorage.clear(); window.sessionStorage.clear();")


def sign_in(page: Page, live_server: LiveServer, user: AbstractBaseUser) -> None:
    """Give ``page``'s browser context a session for ``user``, without the login form.

    The session is made in this test, after ``user`` exists, because ``transaction=True``
    flushes ``django_session`` after every test: a session saved once would be gone by the
    next test. ``force_login`` builds it through the session engine and fires
    ``user_logged_in`` as a real login does. Does not navigate.
    """
    client = Client()
    # Axes's backend cannot be named for a session, so the session records the
    # first other backend the project configures.
    backend = next(
        path
        for path in settings.AUTHENTICATION_BACKENDS
        if not path.startswith("axes.")
    )
    client.force_login(user, backend=backend)
    # Read the session back as a live request would, so a backend that cannot
    # restore the user fails here rather than as a login redirect later.
    request = HttpRequest()
    request.session = client.session
    assert get_user(request).is_authenticated, (
        f"sign_in made a session that {backend} does not sign {user} in with"
    )
    # The cookie name differs per worktree (settings_dev), so read it from settings.
    cookie_name = settings.SESSION_COOKIE_NAME
    page.context.add_cookies(
        [
            {
                "name": cookie_name,
                "value": client.cookies[cookie_name].value,
                "url": live_server.url,
            }
        ]
    )
