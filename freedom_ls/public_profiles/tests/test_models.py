"""Which profiles are public, and what the database keeps unique."""

from collections.abc import Mapping
from datetime import UTC, date, datetime

import pytest

from django.contrib.sites.models import Site
from django.db import IntegrityError

from freedom_ls.public_profiles.factories import (
    ProfileHandleFactory,
    PublicProfileConsentFactory,
    PublicProfileFactory,
    SitePublicProfileConfigFactory,
    WorkExperienceFactory,
)
from freedom_ls.public_profiles.models import (
    PublicProfile,
    PublicProfileConsent,
    WorkExperience,
)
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


@pytest.mark.django_db
def test_work_experience_is_current_first_then_by_latest_end_and_start(
    mock_site_context, time_machine
):
    profile = PublicProfileFactory()

    def entry(title: str, started_on: date, ended_on: date | None) -> None:
        WorkExperienceFactory(
            profile=profile,
            job_title=title,
            started_on=started_on,
            ended_on=ended_on,
        )

    entry("ended early", date(2018, 1, 1), date(2019, 6, 1))
    entry("current, started first", date(2020, 1, 1), None)
    entry("ended late, started first", date(2019, 1, 1), date(2024, 3, 1))
    entry("current, started last", date(2023, 5, 1), None)
    entry("ended late, started last", date(2022, 1, 1), date(2024, 3, 1))
    # Two entries with the same dates: the one added last comes first.
    time_machine.move_to(datetime(2026, 6, 1, tzinfo=UTC), tick=False)
    entry("twin, added first", date(2015, 1, 1), date(2016, 1, 1))
    time_machine.move_to(datetime(2026, 6, 2, tzinfo=UTC), tick=False)
    entry("twin, added last", date(2015, 1, 1), date(2016, 1, 1))

    titles = [e.job_title for e in WorkExperience.objects.in_order()]

    assert titles == [
        "current, started last",
        "current, started first",
        "ended late, started last",
        "ended late, started first",
        "ended early",
        "twin, added last",
        "twin, added first",
    ]


@pytest.mark.parametrize(
    ("ended_on", "period"),
    [(None, "Mar 2025 to now"), (date(2026, 2, 1), "Mar 2025 to Feb 2026")],
)
def test_a_period_names_months_and_years(ended_on, period):
    entry = WorkExperience(started_on=date(2025, 3, 1), ended_on=ended_on)

    assert entry.period == period
