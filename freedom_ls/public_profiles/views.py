from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe
from django.views.defaults import page_not_found

from freedom_ls.accounts.utils import get_own_user
from freedom_ls.public_profiles import site_config
from freedom_ls.public_profiles.access import may_use_section
from freedom_ls.public_profiles.countries import country_name
from freedom_ls.public_profiles.models import PublicProfile
from freedom_ls.public_profiles.panels.config import PublicProfileConfig
from freedom_ls.public_profiles.social_links import filled_links


def _place_line(profile: PublicProfile) -> str:
    """City, province and country, leaving out what is not there."""
    city = profile.city.name if profile.city else ""
    parts = (city, profile.region, country_name(profile.country))
    return ", ".join(part for part in parts if part)


def _render_profile(
    request: HttpRequest, profile: PublicProfile, **preview_context: str
) -> HttpResponse:
    return render(
        request,
        "public_profiles/public_profile.html",
        {
            "profile": profile,
            "display_name": site_config.display_name(profile.site),
            "place": _place_line(profile),
            "work_experience": profile.work_experience.in_order(),
            "links": [
                *filled_links(profile),
                *((link.label, link.url) for link in profile.other_links.in_order()),
            ],
            **preview_context,
        },
    )


@never_cache
@require_safe
def public_profile(request: HttpRequest, handle: str) -> HttpResponse:
    profile = (
        PublicProfile.objects.public()
        .filter(handles__handle=handle.lower(), handles__is_current=True)
        .select_related("user", "site", "city")
        .first()
    )
    if profile is None:
        # Returned, not raised: never_cache adds its headers to a response,
        # and a raised Http404 leaves the view without one.
        return page_not_found(request, Http404())
    return _render_profile(request, profile)


@never_cache
@login_required
@require_safe
def preview(request: HttpRequest) -> HttpResponse:
    """The signed-in user's own page as a visitor would see it, on or off."""
    if not may_use_section(request):
        raise Http404
    profile = PublicProfile.objects.for_user(get_own_user(request))
    # A visitor's page always has a name. A preview may have neither a name nor
    # a picture, and the avatar would then be an empty circle.
    has_picture_or_name = profile.public_name or profile.user.profile_picture
    return _render_profile(
        request,
        profile,
        back_url=reverse(
            "accounts:account_profile",
            kwargs={"path_string": PublicProfileConfig.url_name},
        ),
        avatar_fallback_icon="" if has_picture_or_name else "user",
    )
