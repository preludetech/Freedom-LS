"""Which handles a learner may take, and which one they are offered."""

from typing import cast

import pytest

from django.core.exceptions import ValidationError

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.public_profiles.factories import (
    ProfileHandleFactory,
    PublicProfileFactory,
)
from freedom_ls.public_profiles.handles import (
    is_available,
    suggest_handle,
    validate_handle_format,
)
from freedom_ls.public_profiles.models import PublicProfile


def _profile_of(first_name: str, last_name: str) -> PublicProfile:
    user = UserFactory(first_name=first_name, last_name=last_name)
    return cast(PublicProfile, PublicProfileFactory(user=user))


@pytest.mark.parametrize("handle", ["abc", "a1-b2", "a" * 30])
def test_a_well_formed_handle_passes(handle):
    validate_handle_format(handle)


@pytest.mark.parametrize(
    "handle",
    ["ab", "a" * 31, "-abc", "abc-", "a--bc", "a_bc", "Abc", "abc\n", "a b c"],
)
def test_a_badly_formed_handle_is_refused(handle):
    with pytest.raises(ValidationError) as error:
        validate_handle_format(handle)

    assert error.value.code == "handle_format"


@pytest.mark.django_db
@pytest.mark.parametrize(
    "handle", ["admin", "staff", "security", "acme-academy", "acmeacademy"]
)
def test_a_reserved_name_or_the_sites_own_is_not_available(mock_site_context, handle):
    mock_site_context.name = "Acme Academy"
    mock_site_context.save()

    assert not is_available(PublicProfileFactory(), handle)


@pytest.mark.django_db
@pytest.mark.parametrize("is_current", [True, False])
def test_a_handle_of_another_learner_is_not_available(mock_site_context, is_current):
    other = ProfileHandleFactory(is_current=is_current)

    assert not is_available(PublicProfileFactory(), other.handle)


@pytest.mark.django_db
def test_ones_own_held_handle_is_available(mock_site_context):
    held = ProfileHandleFactory(is_current=False)

    assert is_available(held.profile, held.handle)


@pytest.mark.django_db
def test_the_current_handle_is_the_one_offered(mock_site_context):
    current = ProfileHandleFactory(handle="kept-name")

    assert suggest_handle(current.profile) == "kept-name"


@pytest.mark.django_db
def test_a_name_is_offered_as_a_handle(mock_site_context):
    assert suggest_handle(_profile_of("Zoë", "O'Brien_Smith")) == "zoe-obrien-smith"


@pytest.mark.django_db
def test_a_taken_name_is_numbered(mock_site_context):
    ProfileHandleFactory(handle="jane-smith")
    ProfileHandleFactory(handle="jane-smith-2", is_current=False)

    assert suggest_handle(_profile_of("Jane", "Smith")) == "jane-smith-3"


@pytest.mark.django_db
def test_a_long_taken_name_is_cut_to_fit_its_number(mock_site_context):
    profile = _profile_of("a" * 27, "bcdefgh")
    ProfileHandleFactory(handle="a" * 27 + "-bc")

    suggestion = suggest_handle(profile)

    assert suggestion == "a" * 27 + "-2"
    validate_handle_format(suggestion)


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["山田", "Al", ""])
def test_a_name_with_nothing_usable_offers_no_handle(mock_site_context, name):
    assert suggest_handle(_profile_of(name, "")) == ""
