"""Tests for `CurrentSiteMiddleware`'s handling of the ambient request.

The thread local itself is what is under test here, so these tests plant and
inspect it directly rather than going through `mock_site_context`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest

from django.contrib.sites import models as sites_models
from django.contrib.sites.models import Site
from django.contrib.sites.shortcuts import get_current_site
from django.http import HttpRequest, HttpResponse
from django.test import Client, RequestFactory
from django.urls import reverse

from freedom_ls.site_aware_models.middleware import (
    CurrentSiteMiddleware,
    ForcedSiteHostMiddleware,
)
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


def _run_forced_site_host_middleware(request: HttpRequest) -> list[HttpRequest]:
    """Run the middleware on `request` and return the requests `get_response` saw."""
    seen: list[HttpRequest] = []

    def get_response(received: HttpRequest) -> HttpResponse:
        seen.append(received)
        return HttpResponse()

    ForcedSiteHostMiddleware(get_response)(request)
    return seen


@pytest.mark.django_db
def test_forced_site_wins_over_an_exact_host_match(
    request_factory: RequestFactory, settings: SettingsWrapper
) -> None:
    """The pinned Site answers the host lookup even when another Site owns the host."""
    settings.ALLOWED_HOSTS = ["127.0.0.1"]
    settings.FORCE_SITE_NAME = "Forced"
    forced = SiteFactory(name="Forced", domain="forced.example.com")
    SiteFactory(name="Other", domain="127.0.0.1:8791")
    request = request_factory.get("/", HTTP_HOST="127.0.0.1:8791")

    _run_forced_site_host_middleware(request)

    assert get_current_site(request) == forced


@pytest.mark.django_db
def test_nothing_is_seeded_without_a_forced_site_name(
    request_factory: RequestFactory, settings: SettingsWrapper
) -> None:
    """With no pin, the cache stays empty and the host decides the Site."""
    settings.ALLOWED_HOSTS = ["127.0.0.1"]
    settings.FORCE_SITE_NAME = ""
    SiteFactory(name="Forced", domain="forced.example.com")
    matching = SiteFactory(name="Other", domain="127.0.0.1:8791")
    request = request_factory.get("/", HTTP_HOST="127.0.0.1:8791")

    _run_forced_site_host_middleware(request)
    cache_after_middleware = dict(sites_models.SITE_CACHE)

    assert cache_after_middleware == {}
    assert get_current_site(request) == matching


@pytest.mark.django_db
def test_a_renamed_forced_site_is_served_on_the_next_request(
    request_factory: RequestFactory, settings: SettingsWrapper
) -> None:
    """Changing the forced Site's domain does not leave the old row under the host key."""
    settings.ALLOWED_HOSTS = ["127.0.0.1"]
    settings.FORCE_SITE_NAME = "Forced"
    forced = SiteFactory(name="Forced", domain="before.example.com")
    first = request_factory.get("/", HTTP_HOST="127.0.0.1:8791")
    _run_forced_site_host_middleware(first)
    forced.domain = "after.example.com"
    forced.save()
    second = request_factory.get("/", HTTP_HOST="127.0.0.1:8791")

    _run_forced_site_host_middleware(second)

    assert get_current_site(second).domain == "after.example.com"


@pytest.mark.django_db
def test_seeding_after_clear_cache_lands_in_the_cache_django_reads(
    request_factory: RequestFactory, settings: SettingsWrapper
) -> None:
    """`clear_cache()` rebinds the module global, so the seed must follow the rebind."""
    settings.ALLOWED_HOSTS = ["127.0.0.1"]
    settings.FORCE_SITE_NAME = "Forced"
    SiteFactory(name="Forced", domain="forced.example.com")
    _run_forced_site_host_middleware(
        request_factory.get("/", HTTP_HOST="127.0.0.1:8791")
    )
    Site.objects.clear_cache()

    _run_forced_site_host_middleware(
        request_factory.get("/", HTTP_HOST="127.0.0.1:8791")
    )

    assert "127.0.0.1:8791" in sites_models.SITE_CACHE


@pytest.mark.django_db
def test_a_disallowed_host_seeds_nothing_and_still_calls_get_response(
    request_factory: RequestFactory, settings: SettingsWrapper
) -> None:
    """Django's own handling rejects the host, so the middleware only steps aside."""
    settings.ALLOWED_HOSTS = ["127.0.0.1"]
    settings.FORCE_SITE_NAME = "Forced"
    SiteFactory(name="Forced", domain="forced.example.com")
    request = request_factory.get("/", HTTP_HOST="evil.example.com")

    seen = _run_forced_site_host_middleware(request)

    assert "evil.example.com" not in sites_models.SITE_CACHE
    assert seen == [request]


@pytest.mark.django_db
def test_a_disallowed_host_through_the_full_stack_is_a_400(
    forced_site_on_another_port: Site,
) -> None:
    """The middleware does not turn a disallowed host into a served page."""
    response = Client().get(reverse("account_login"), HTTP_HOST="evil.example.com")

    assert response.status_code == 400


@pytest.mark.django_db
def test_a_forced_name_matching_no_site_raises_does_not_exist(
    request_factory: RequestFactory, settings: SettingsWrapper
) -> None:
    """A pin that names no Site fails loudly instead of falling back to host matching."""
    settings.ALLOWED_HOSTS = ["127.0.0.1"]
    settings.FORCE_SITE_NAME = "Missing"
    SiteFactory(name="Forced", domain="forced.example.com")
    request = request_factory.get("/", HTTP_HOST="127.0.0.1:8791")

    with pytest.raises(Site.DoesNotExist, match="Available sites"):
        _run_forced_site_host_middleware(request)
