"""Tests for `CurrentSiteMiddleware`'s handling of the ambient request.

The thread local itself is what is under test here, so these tests plant and
inspect it directly rather than going through `mock_site_context`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest

from django.contrib.sites.models import Site
from django.http import HttpRequest, HttpResponse
from django.test import Client, RequestFactory
from django.urls import reverse

from freedom_ls.site_aware_models.middleware import CurrentSiteMiddleware
from freedom_ls.site_aware_models.models import _thread_locals
from freedom_ls.tests.factories import SiteFactory

if TYPE_CHECKING:
    from pytest_django.fixtures import SettingsWrapper

FORCED = "freedom_ls.site_aware_models.middleware.ForcedSiteHostMiddleware"
CURRENT = "freedom_ls.site_aware_models.middleware.CurrentSiteMiddleware"


@pytest.fixture
def request_factory() -> RequestFactory:
    return RequestFactory()


def test_an_outer_request_is_restored_after_a_nested_call(
    request_factory: RequestFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A request already on the thread is back in place once the middleware returns."""
    outer = request_factory.get("/outer/")
    monkeypatch.setattr(_thread_locals, "request", outer, raising=False)

    inner = request_factory.get("/inner/")
    seen: list[HttpRequest] = []

    def get_response(request: HttpRequest) -> HttpResponse:
        seen.append(getattr(_thread_locals, "request", None))
        return HttpResponse()

    CurrentSiteMiddleware(get_response)(inner)

    assert seen == [inner]
    assert _thread_locals.request is outer


def test_the_thread_local_is_cleared_when_nothing_was_ambient(
    request_factory: RequestFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no request on the thread beforehand, none is left behind."""
    monkeypatch.delattr(_thread_locals, "request", raising=False)

    CurrentSiteMiddleware(lambda request: HttpResponse())(request_factory.get("/"))

    assert not hasattr(_thread_locals, "request")


def test_an_outer_request_is_restored_when_the_view_raises(
    request_factory: RequestFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An exception below the middleware must not leave the wrong request behind."""
    outer = request_factory.get("/outer/")
    monkeypatch.setattr(_thread_locals, "request", outer, raising=False)

    def get_response(request: HttpRequest) -> HttpResponse:
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        CurrentSiteMiddleware(get_response)(request_factory.get("/inner/"))

    assert _thread_locals.request is outer


def test_the_thread_local_is_cleared_when_the_view_raises(
    request_factory: RequestFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An exception with nothing ambient beforehand leaks nothing onto the thread."""
    monkeypatch.delattr(_thread_locals, "request", raising=False)

    def get_response(request: HttpRequest) -> HttpResponse:
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        CurrentSiteMiddleware(get_response)(request_factory.get("/"))

    assert not hasattr(_thread_locals, "request")


@pytest.fixture
def forced_site_on_another_port(settings: SettingsWrapper) -> Site:
    """Pin FORCE_SITE_NAME to a Site whose domain is not the host the test requests."""
    stack = [name for name in settings.MIDDLEWARE if name != FORCED]
    stack.insert(stack.index(CURRENT), FORCED)
    settings.MIDDLEWARE = stack
    settings.ALLOWED_HOSTS = ["127.0.0.1"]
    settings.FORCE_SITE_NAME = "Forced"
    return cast(Site, SiteFactory(name="Forced", domain="127.0.0.1:8000"))


@pytest.mark.django_db
@pytest.mark.parametrize(
    "url_name",
    ["account_login", "account_signup", "account_reset_password", "admin:login"],
)
def test_page_using_get_current_site_loads_on_a_port_the_forced_site_does_not_list(
    forced_site_on_another_port: Site, url_name: str
) -> None:
    """These pages reach Django's `get_current_site`, which matches the host by domain.

    If they fail after a Django upgrade, seeding `SITE_CACHE` no longer reaches
    that lookup.
    """
    response = Client().get(reverse(url_name), HTTP_HOST="127.0.0.1:8791")

    assert response.status_code == 200
