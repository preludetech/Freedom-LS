"""Educator pages carry no ad pixel."""

from django.test import RequestFactory, override_settings
from django.urls import resolve

from freedom_ls.base.analytics_events import ad_pixels_allowed


@override_settings(VISITOR_COUNTRY_HEADER="X-Visitor-Country")
def test_the_pixels_are_refused_on_an_educator_page() -> None:
    path = "/educator/organisations/some-org/cohorts"
    request = RequestFactory().get(path, HTTP_X_VISITOR_COUNTRY="ZA")
    request.resolver_match = resolve(path)

    assert ad_pixels_allowed(request) is False
