"""The manual's public profile seed clears one learner's profile and no one else's."""

from typing import cast

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers") or app_not_installed(
    "freedom_ls.public_profiles"
):
    pytest.skip("qa_helpers or public_profiles not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.public_profiles import site_config
from freedom_ls.public_profiles.factories import (
    ProfileHandleFactory,
    ProfileLinkFactory,
    PublicProfileConsentFactory,
    PublicProfileFactory,
    SitePublicProfileConfigFactory,
    WorkExperienceFactory,
)
from freedom_ls.public_profiles.models import (
    City,
    ProfileHandle,
    ProfileLink,
    PublicProfile,
    PublicProfileConsent,
    SitePublicProfileConfig,
    WorkExperience,
)

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]

EMAIL = "refilwe.maseko@yourbrand.test"
PROFILE_ROWS = (ProfileHandle, ProfileLink, PublicProfileConsent, WorkExperience)


@pytest.fixture
def site(mock_site_context: Site) -> Site:
    return Site.objects.create(name="DemoDev", domain="demodev.example.com")


def _published_profile(site: Site, email: str, handle: str) -> PublicProfile:
    user = cast(User, UserFactory(site=site, email=email))
    profile = cast(
        PublicProfile, PublicProfileFactory(site=site, user=user, is_on=True)
    )
    ProfileHandleFactory(site=site, profile=profile, handle=handle)
    ProfileLinkFactory(site=site, profile=profile)
    PublicProfileConsentFactory(site=site, profile=profile)
    WorkExperienceFactory(site=site, profile=profile)
    return profile


def _run() -> None:
    call_command("qa_create_manual_public_profile", "DemoDev", "--email", EMAIL)


def test_the_learners_profile_goes_and_another_learners_stays(site: Site) -> None:
    cleared = _published_profile(site, EMAIL, "refilwe-maseko")
    kept = _published_profile(site, "oliver.grant@yourbrand.test", "oliver-grant")

    _run()

    assert site_config.is_enabled(site)
    assert User._base_manager.filter(pk=cleared.user_id).exists()
    assert list(PublicProfile._base_manager.all()) == [kept]
    for model in PROFILE_ROWS:
        assert [row.profile_id for row in model._base_manager.all()] == [kept.pk]


def test_a_renamed_site_that_is_off_goes_back_on_under_the_default_name(
    site: Site,
) -> None:
    UserFactory(site=site, email=EMAIL)
    SitePublicProfileConfigFactory(
        site=site, enabled=False, display_name="Career profile"
    )

    _run()

    assert site_config.is_enabled(site)
    assert site_config.display_name(site) == SitePublicProfileConfig().display_name


def test_a_second_run_adds_no_rows(site: Site) -> None:
    UserFactory(site=site, email=EMAIL)
    models = (User, SitePublicProfileConfig, City, PublicProfile, AuditLogEntry)
    _run()
    first = [model._base_manager.count() for model in models]

    _run()

    assert [model._base_manager.count() for model in models] == first
