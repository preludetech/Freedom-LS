from __future__ import annotations

from collections.abc import Callable

from django.contrib.sites import models as sites_models
from django.core.exceptions import DisallowedHost
from django.http import HttpRequest, HttpResponse, StreamingHttpResponse

from freedom_ls.site_aware_models.config import config
from freedom_ls.site_aware_models.models import _thread_locals, get_cached_site


class CurrentSiteMiddleware:
    """Publish the request on a thread local for the duration of the request.

    `SiteAwareManager` and `SiteAwareModelBase.save` read the site from this
    thread local, so whatever it holds decides which rows a query sees. It is
    saved and restored rather than deleted: a re-entrant call must hand the
    outer request back, and a view that raises must not leave its request
    behind for the next request the thread serves.
    """

    def __init__(
        self,
        get_response: Callable[[HttpRequest], HttpResponse | StreamingHttpResponse],
    ) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse | StreamingHttpResponse:
        had_request = hasattr(_thread_locals, "request")
        previous = getattr(_thread_locals, "request", None)
        _thread_locals.request = request
        try:
            return self.get_response(request)
        finally:
            if had_request:
                _thread_locals.request = previous
            else:
                delattr(_thread_locals, "request")


class ForcedSiteHostMiddleware:
    """Make Django's host-based Site lookup return the FORCE_SITE_NAME Site.

    Development only: it pins every host to one Site, so a dev server on any
    port reaches the pinned Site through the admin, allauth and every other
    get_current_site(request) caller. System check
    freedom_ls_site_aware_models.E001 refuses it when DEBUG is False.

    It seeds Django's SITE_CACHE under the request host. The cache is reached
    through the module on every call because Site.objects.clear_cache()
    rebinds it, and the entry is rewritten on every request because Django's
    Site save and delete handlers clear only the pk and stored-domain keys,
    so a renamed Site would otherwise be served stale.
    """

    def __init__(
        self,
        get_response: Callable[[HttpRequest], HttpResponse | StreamingHttpResponse],
    ) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse | StreamingHttpResponse:
        if config.FORCE_SITE_NAME:
            try:
                host = request.get_host()
            except DisallowedHost:
                # Seed nothing: Django's own handling turns this into a 400.
                pass
            else:
                sites_models.SITE_CACHE[host] = get_cached_site(request)
        return self.get_response(request)
