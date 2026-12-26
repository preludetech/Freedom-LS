"""Who may use the public profile section of the account area."""

from django.contrib.sites.models import Site
from django.http import HttpRequest

from freedom_ls.learner_management.models import Learner
from freedom_ls.public_profiles import site_config
from freedom_ls.public_profiles.models import PublicProfileConsent
from freedom_ls.site_aware_models.models import get_cached_site


def may_use_section(request: HttpRequest) -> bool:
    """On a site with the feature enabled: a learner, deactivated ones
    included, or a former learner who has switched a page on before."""
    # The account sidebar asks on every page it draws, some built with no user.
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return False
    site = get_cached_site(request)
    if not isinstance(site, Site) or not site_config.is_enabled(site):
        return False
    return (
        Learner.objects.filter(user=user).exists()
        or PublicProfileConsent.objects.filter(profile__user=user).exists()
    )
