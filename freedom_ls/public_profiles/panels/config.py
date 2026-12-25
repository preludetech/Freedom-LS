"""The public profile section of the account area."""

from typing import cast

from panel_framework.views import ObjectViewConfig

from django.contrib.sites.models import Site
from django.db.models import Model
from django.http import Http404, HttpRequest

from freedom_ls.accounts.utils import get_own_user
from freedom_ls.public_profiles import site_config
from freedom_ls.public_profiles.access import may_use_section
from freedom_ls.public_profiles.models import PublicProfile
from freedom_ls.site_aware_models.models import get_cached_site

from .actions import CHANGE_OWN_PUBLIC_PROFILE
from .instance_view import PublicProfileInstanceView

# What a learner may do with their own profile. The work experience and other
# links lists ask for their model's own permission names, about the profile their
# rows belong to.
_OWN_PROFILE_CAPABILITIES = frozenset(
    {
        CHANGE_OWN_PUBLIC_PROFILE,
        "freedom_ls_public_profiles.add_workexperience",
        "freedom_ls_public_profiles.change_workexperience",
        "freedom_ls_public_profiles.delete_workexperience",
        "freedom_ls_public_profiles.add_profilelink",
        "freedom_ls_public_profiles.change_profilelink",
        "freedom_ls_public_profiles.delete_profilelink",
    }
)


def menu_label(request: HttpRequest) -> str:
    """The site's name for the feature. Asked only where the section is
    available, which is never without a real site."""
    return site_config.display_name(cast(Site, get_cached_site(request)))


def _is_own(request: HttpRequest, instance: Model) -> bool:
    return isinstance(instance, PublicProfile) and instance.user_id == request.user.pk


class PublicProfileConfig(ObjectViewConfig):
    url_name = "public-profile"
    # The framework reads this as a fixed string. The sidebar, heading and title
    # use the site's own name instead.
    menu_label = "Public profile"
    instance_view = PublicProfileInstanceView

    @classmethod
    def is_available(cls, request: HttpRequest) -> bool:
        return may_use_section(request)

    @classmethod
    def get_object(cls, request: HttpRequest) -> Model:
        return PublicProfile.objects.for_user(get_own_user(request))

    @classmethod
    def authorise_instance(cls, request: HttpRequest, instance: Model) -> None:
        if not _is_own(request, instance):
            raise Http404

    @classmethod
    def has_capability(
        cls, request: HttpRequest, capability: str, scope: Model
    ) -> bool:
        return capability in _OWN_PROFILE_CAPABILITIES and _is_own(request, scope)

    @classmethod
    def get_instance_label(cls, instance: Model) -> str:
        return site_config.display_name(cast(PublicProfile, instance).site)
