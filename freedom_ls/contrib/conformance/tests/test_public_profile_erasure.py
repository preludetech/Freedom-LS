"""Erasing a user removes everything their public profile held."""

import pytest

from django.contrib import admin

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.learner_progress.force_delete import force_delete_users
from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.public_profiles"):
    pytest.skip(
        "freedom_ls.public_profiles is not installed",
        allow_module_level=True,
    )

from freedom_ls.public_profiles.factories import (
    ProfileHandleFactory,
    ProfileLinkFactory,
    PublicProfileConsentFactory,
    PublicProfileFactory,
    WorkExperienceFactory,
)
from freedom_ls.public_profiles.handles import is_available
from freedom_ls.public_profiles.models import (
    ProfileHandle,
    ProfileLink,
    PublicProfile,
    PublicProfileConsent,
    WorkExperience,
)

pytestmark = [pytest.mark.django_db, pytest.mark.fls_internal]


def test_force_delete_removes_the_profile_and_frees_the_handle(mock_site_context, rf):
    actor: User = UserFactory(superuser=True)
    request = rf.post("/")
    request.user = actor
    held = ProfileHandleFactory(handle="old-name", is_current=False)
    profile = held.profile
    ProfileHandleFactory(profile=profile, handle="new-name")
    PublicProfileConsentFactory(profile=profile)
    WorkExperienceFactory(profile=profile)
    ProfileLinkFactory(profile=profile)

    force_delete_users(
        [profile.user],
        actor=actor,
        reason="Erasure requested",
        request=request,
        admin_site=admin.site,
    )

    assert not PublicProfile._base_manager.filter(pk=profile.pk).exists()
    assert not ProfileHandle._base_manager.filter(profile_id=profile.pk).exists()
    assert not PublicProfileConsent._base_manager.filter(profile_id=profile.pk).exists()
    assert not WorkExperience._base_manager.filter(profile_id=profile.pk).exists()
    assert not ProfileLink._base_manager.filter(profile_id=profile.pk).exists()
    assert is_available(PublicProfileFactory(), "old-name")
