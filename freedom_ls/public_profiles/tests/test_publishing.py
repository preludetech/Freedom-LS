"""Switching a public profile on and off."""

import pytest

from freedom_ls.public_profiles.factories import (
    ProfileHandleFactory,
    PublicProfileFactory,
)
from freedom_ls.public_profiles.models import (
    ProfileHandle,
    PublicProfile,
    PublicProfileConsent,
)
from freedom_ls.public_profiles.publishing import (
    HandleTakenError,
    change_handle,
    consent_text,
    switch_off,
    switch_on,
)

pytestmark = pytest.mark.django_db


def _current_handles(profile: PublicProfile) -> list[str]:
    return list(
        profile.handles.filter(is_current=True).values_list("handle", flat=True)
    )


def test_the_consent_text_names_the_feature():
    assert "your Talent Database page" in consent_text("Talent Database")


def test_switching_on_takes_the_handle_and_records_one_consent(mock_site_context):
    profile = PublicProfileFactory()

    switched = switch_on(profile, "ada", "the accepted text")

    profile.refresh_from_db()
    assert switched
    assert profile.is_on
    assert _current_handles(profile) == ["ada"]
    assert [consent.text for consent in profile.consents.all()] == ["the accepted text"]


def test_a_lost_race_for_the_handle_writes_nothing(mock_site_context):
    taken = ProfileHandleFactory()
    held = ProfileHandleFactory(handle="mine")

    with pytest.raises(HandleTakenError):
        switch_on(held.profile, taken.handle, "text")

    held.profile.refresh_from_db()
    assert not held.profile.is_on
    assert _current_handles(held.profile) == ["mine"]
    assert not PublicProfileConsent.objects.exists()


def test_returning_to_a_held_handle_reuses_its_row(mock_site_context):
    held = ProfileHandleFactory(handle="old", is_current=False)
    ProfileHandleFactory(profile=held.profile, handle="new")

    switch_on(held.profile, "old", "text")

    assert _current_handles(held.profile) == ["old"]
    assert ProfileHandle.objects.get(handle="old").pk == held.pk
    assert ProfileHandle.objects.filter(profile=held.profile).count() == 2


def test_switching_on_again_records_a_second_consent(mock_site_context):
    profile = PublicProfileFactory()
    switch_on(profile, "ada", "first text")

    switch_off(profile)
    profile.refresh_from_db()
    assert not profile.is_on
    switch_on(profile, "ada", "second text")

    assert profile.consents.count() == 2


def test_switching_on_a_page_that_is_on_writes_nothing(mock_site_context):
    profile = PublicProfileFactory()
    switch_on(profile, "ada", "text")

    switched = switch_on(profile, "other", "text")

    assert not switched
    assert _current_handles(profile) == ["ada"]
    assert profile.consents.count() == 1


def test_changing_the_handle_holds_on_to_the_old_one(mock_site_context):
    profile = PublicProfileFactory()
    switch_on(profile, "ada", "text")

    changed = change_handle(profile, "countess")

    assert changed
    assert _current_handles(profile) == ["countess"]
    assert profile.handles.filter(handle="ada", is_current=False).exists()


def test_the_handle_of_a_page_that_is_off_is_not_changed(mock_site_context):
    held = ProfileHandleFactory(handle="ada")

    changed = change_handle(held.profile, "countess")

    assert not changed
    assert _current_handles(held.profile) == ["ada"]
    assert held.profile.handles.count() == 1
