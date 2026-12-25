"""The public profile seed makes each user once, in the state it names."""

from typing import cast

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers") or app_not_installed(
    "freedom_ls.public_profiles"
):
    pytest.skip("qa_helpers or public_profiles not installed", allow_module_level=True)

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.learner_management.models import Learner
from freedom_ls.public_profiles import site_config
from freedom_ls.public_profiles.factories import CityFactory
from freedom_ls.public_profiles.models import (
    City,
    ProfileHandle,
    PublicProfile,
    PublicProfileConsent,
    SitePublicProfileConfig,
    WorkExperience,
)
from freedom_ls.qa_helpers.management.commands.qa_create_public_profile_scenario import (
    CITY_ID,
    DEACTIVATED_EMAIL,
    FORMER_EMAIL,
    LEARNER_EMAIL,
    NONAME_EMAIL,
    OUTSIDER_EMAIL,
    PUBLISHED_EMAIL,
)

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]

EMAILS = (
    LEARNER_EMAIL,
    PUBLISHED_EMAIL,
    NONAME_EMAIL,
    FORMER_EMAIL,
    DEACTIVATED_EMAIL,
    OUTSIDER_EMAIL,
)


@pytest.fixture
def site() -> Site:
    return Site.objects.create(name="DemoDev", domain="demodev.example.com")


def _user(email: str) -> User:
    return cast(User, User._base_manager.get(email=email))


def _row_counts() -> dict[str, int]:
    models = (
        User,
        Learner,
        SitePublicProfileConfig,
        PublicProfile,
        ProfileHandle,
        PublicProfileConsent,
        WorkExperience,
        City,
        AuditLogEntry,
    )
    return {model.__name__: model._base_manager.count() for model in models}


def test_a_second_run_makes_no_second_row(site: Site) -> None:
    call_command("qa_create_public_profile_scenario")
    first = _row_counts()

    call_command("qa_create_public_profile_scenario")

    assert _row_counts() == first


def test_every_user_logs_in_with_their_email(site: Site) -> None:
    call_command("qa_create_public_profile_scenario")

    assert all(_user(email).check_password(email) for email in EMAILS)


def test_the_feature_is_enabled_on_the_site(site: Site) -> None:
    call_command("qa_create_public_profile_scenario")

    assert site_config.is_enabled(site)


def test_each_user_has_the_learner_row_their_state_needs(site: Site) -> None:
    call_command("qa_create_public_profile_scenario")

    rows = {
        email: list(
            Learner._base_manager.filter(user=_user(email)).values_list(
                "is_active", flat=True
            )
        )
        for email in EMAILS
    }
    assert rows == {
        LEARNER_EMAIL: [True],
        PUBLISHED_EMAIL: [True],
        NONAME_EMAIL: [True],
        FORMER_EMAIL: [],
        DEACTIVATED_EMAIL: [False],
        OUTSIDER_EMAIL: [],
    }
    assert _user(NONAME_EMAIL).first_name == _user(NONAME_EMAIL).last_name == ""


def test_the_published_page_is_on_and_holds_its_old_link(site: Site) -> None:
    call_command("qa_create_public_profile_scenario")

    profile = PublicProfile._base_manager.get(user=_user(PUBLISHED_EMAIL))
    handles = dict(
        ProfileHandle._base_manager.filter(profile=profile).values_list(
            "handle", "is_current"
        )
    )
    assert profile.is_on
    assert handles == {"pp-published": True, "pp-old-link": False}


def test_the_former_learner_has_a_page_that_was_on_and_is_off(site: Site) -> None:
    call_command("qa_create_public_profile_scenario")

    profile = PublicProfile._base_manager.get(user=_user(FORMER_EMAIL))
    assert not profile.is_on
    assert PublicProfileConsent._base_manager.filter(profile=profile).count() == 1


def test_only_the_published_and_former_users_have_a_profile(site: Site) -> None:
    call_command("qa_create_public_profile_scenario")

    owners = set(PublicProfile._base_manager.values_list("user__email", flat=True))
    assert owners == {PUBLISHED_EMAIL, FORMER_EMAIL}


def test_a_second_run_restores_a_page_that_was_switched_off_and_moved(
    site: Site,
) -> None:
    call_command("qa_create_public_profile_scenario")
    profile = PublicProfile._base_manager.get(user=_user(PUBLISHED_EMAIL))
    ProfileHandle._base_manager.filter(profile=profile).update(is_current=False)
    PublicProfile._base_manager.filter(pk=profile.pk).update(is_on=False)

    call_command("qa_create_public_profile_scenario")

    profile.refresh_from_db()
    current = ProfileHandle._base_manager.get(profile=profile, is_current=True)
    assert profile.is_on
    assert current.handle == "pp-published"


def test_a_loaded_city_is_left_as_it_is(site: Site) -> None:
    CityFactory(geonames_id=CITY_ID, name="As loaded")

    call_command("qa_create_public_profile_scenario")

    assert City.objects.get(pk=CITY_ID).name == "As loaded"
