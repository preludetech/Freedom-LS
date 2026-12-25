from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe
from django.views.defaults import page_not_found

from freedom_ls.public_profiles import site_config
from freedom_ls.public_profiles.models import PublicProfile


@never_cache
@require_safe
def public_profile(request: HttpRequest, handle: str) -> HttpResponse:
    profile = (
        PublicProfile.objects.public()
        .filter(handles__handle=handle.lower(), handles__is_current=True)
        .select_related("user", "site")
        .first()
    )
    if profile is None:
        # Returned, not raised: never_cache adds its headers to a response,
        # and a raised Http404 leaves the view without one.
        return page_not_found(request, Http404())
    return render(
        request,
        "public_profiles/public_profile.html",
        {
            "profile": profile,
            "display_name": site_config.display_name(profile.site),
        },
    )
