"""Which profiles are public, and what the database keeps unique."""

from collections.abc import Mapping

import pytest

from django.contrib.sites.models import Site
from django.db import IntegrityError

from freedom_ls.public_profiles.factories import (
    ProfileHandleFactory,
    PublicProfileConsentFactory,
    PublicProfileFactory,
    SitePublicProfileConfigFactory,
)
from freedom_ls.public_profiles.models import PublicProfile, PublicProfileConsent
from freedom_ls.tests.factories import SiteFactory


def _is_public(profile: PublicProfile) -> bool:
    return PublicProfile.objects.public().filter(pk=profile.pk).exists()


@pytest.mark.django_db
def test_an_enabled_named_active_profile_that_is_on_is_public(mock_site_context):
    SitePublicProfileConfigFactory(enabled=True)
    profile = PublicProfileFactory(is_on=True)

    assert _is_public(profile)


@pytest.mark.django_db
def test_a_last_name_alone_is_name_enough(mock_site_context):
    SitePublicProfileConfigFactory(enabled=True)
    profile = PublicProfileFactory(
        is_on=True, user__first_name="", user__last_name="Mokoena"
    )

    assert _is_public(profile)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "overrides",
    [
        {"is_on": False},
        {"user__is_active": False},
        {"user__first_name": "", "user__last_name": ""},
        {"user__first_name": "  ", "user__last_name": "\t"},
    ],
    ids=["switched-off", "inactive-user", "no-name", "whitespace-name"],
)
def test_a_profile_failing_one_condition_is_not_public(
    mock_site_context, overrides: Mapping[str, object]
):
    SitePublicProfileConfigFactory(enabled=True)
    profile = PublicProfileFactory(**{"is_on": True, **overrides})

    assert not _is_public(profile)


@pytest.mark.django_db
@pytest.mark.parametrize("config", [None, False], ids=["no-row", "disabled"])
def test_a_profile_on_a_site_without_the_feature_is_not_public(
    mock_site_context, config: bool | None
):
    if config is not None:
        SitePublicProfileConfigFactory(enabled=config)
    profile = PublicProfileFactory(is_on=True)

    assert not _is_public(profile)


@pytest.mark.django_db
def test_the_feature_enabled_on_another_site_does_not_count(mock_site_context):
    SitePublicProfileConfigFactory(site=SiteFactory(), enabled=True)
    profile = PublicProfileFactory(is_on=True)

    assert not _is_public(profile)


@pytest.mark.django_db
def test_a_handle_has_one_owner_on_a_site(mock_site_context):
    ProfileHandleFactory(handle="jane", is_current=False)

    with pytest.raises(IntegrityError):
        ProfileHandleFactory(handle="jane")


@pytest.mark.django_db
def test_two_sites_may_use_the_same_handle(mock_site_context: Site):
    first = ProfileHandleFactory(handle="jane")

    second = ProfileHandleFactory(handle="jane", site=SiteFactory())

    assert first.site != second.site


@pytest.mark.django_db
def test_a_profile_has_one_current_handle(mock_site_context):
    handle = ProfileHandleFactory()

    with pytest.raises(IntegrityError):
        ProfileHandleFactory(profile=handle.profile)


def _resave(consent: PublicProfileConsent) -> None:
    consent.save()


def _update(consent: PublicProfileConsent) -> None:
    PublicProfileConsent.objects.filter(pk=consent.pk).update(text="rewritten")


def _bulk_update(consent: PublicProfileConsent) -> None:
    PublicProfileConsent.objects.bulk_update([consent], ["text"])


@pytest.mark.django_db
@pytest.mark.parametrize("change", [_resave, _update, _bulk_update])
def test_a_consent_row_cannot_be_changed(mock_site_context, change):
    consent = PublicProfileConsentFactory(text="accepted")
    consent.text = "rewritten"

    with pytest.raises(ValueError, match="append-only"):
        change(consent)

    assert PublicProfileConsent.objects.get(pk=consent.pk).text == "accepted"
