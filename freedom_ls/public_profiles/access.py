"""Who may use the public profile section of the account area."""

from django.contrib.sites.models import Site
from django.http import HttpRequest

from freedom_ls.learner_management.models import Learner
from freedom_ls.public_profiles import site_config
from freedom_ls.site_aware_models.models import get_cached_site


def may_use_section(request: HttpRequest) -> bool:
    """A learner on a site with the feature enabled, deactivated learners
    included."""
    # The account sidebar asks on every page it draws, some built with no user.
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return False
    site = get_cached_site(request)
    if not isinstance(site, Site) or not site_config.is_enabled(site):
        return False
    return Learner.objects.filter(user=user).exists()
