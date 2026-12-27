"""The ambient site context that site-aware code reads, as a context manager and as fixtures."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from unittest import mock

import pytest

from django.contrib.sites.models import Site
from django.http import StreamingHttpResponse
from django.test import RequestFactory

from freedom_ls.site_aware_models.models import _thread_locals
from freedom_ls.tests.current_site import django_current_site


@contextmanager
def site_context(site: Site) -> Iterator[Site]:
    """Make `site` the ambient site for code running in this thread.

    SiteAwareModel reads the thread-local request and Django's own lookups answer
    templates, allauth and the role registry; all have to agree or a
    factory-built row lands on a different site from the one a view then reads.
    """
    had_request = hasattr(_thread_locals, "request")
    old_request = getattr(_thread_locals, "request", None) if had_request else None

    mock_request = mock.Mock()
    # A real site on the request keeps Mock objects out of ORM queries.
    mock_request._cached_site = site
    _thread_locals.request = mock_request

    try:
        with (
            django_current_site(site),
            mock.patch(
                "freedom_ls.site_aware_models.models.get_current_site",
                return_value=site,
            ),
        ):
            yield site
    finally:
        if had_request:
            _thread_locals.request = old_request
        elif hasattr(_thread_locals, "request"):
            delattr(_thread_locals, "request")


def drop_ambient_request() -> None:
    """Remove the thread-local request, as when a response is read after its view returned.

    Whatever was scoped from `site_context` keeps its mocked site lookups; only
    the request that SiteAwareModel reads goes away.
    """
    if hasattr(_thread_locals, "request"):
        delattr(_thread_locals, "request")


def streamed_without_ambient_request(response: StreamingHttpResponse) -> str:
    """A streaming response's body, read as it is in production, after its request has gone.

    The thread-local request comes back afterwards so the test can go on
    creating site-aware rows.
    """
    request = getattr(_thread_locals, "request", None)
    drop_ambient_request()
    try:
        return b"".join(response.streaming_content).decode("utf-8-sig")
    finally:
        if request is not None:
            _thread_locals.request = request


@pytest.fixture
def mock_site_context(site: Site) -> Iterator[Site]:
    """Make `site` the ambient site for SiteAwareModel, templates and the role registry."""
    with site_context(site):
        yield site


@pytest.fixture
def site_aware_request(mock_site_context: Site) -> RequestFactory:
    return RequestFactory()
