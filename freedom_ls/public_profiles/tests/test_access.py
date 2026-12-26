"""Who may use the public profile section."""

import pytest

from django.contrib.auth.models import AnonymousUser
from django.http import HttpRequest
from django.test import RequestFactory

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.public_profiles.access import may_use_section
from freedom_ls.public_profiles.factories import (
    PublicProfileConsentFactory,
    PublicProfileFactory,
    SitePublicProfileConfigFactory,
)


def _request_for(rf: RequestFactory, user: User | AnonymousUser) -> HttpRequest:
    request = rf.get("/")
    request.user = user
    return request


@pytest.mark.django_db
@pytest.mark.parametrize("is_active", [True, False], ids=["active", "deactivated"])
def test_a_learner_may_use_the_section(mock_site_context, rf, is_active: bool):
    SitePublicProfileConfigFactory(enabled=True)
    learner = LearnerFactory(is_active=is_active)

    assert may_use_section(_request_for(rf, learner.user))


@pytest.mark.django_db
def test_a_user_who_is_no_learner_may_not(mock_site_context, rf):
    SitePublicProfileConfigFactory(enabled=True)

    assert not may_use_section(_request_for(rf, UserFactory()))


@pytest.mark.django_db
def test_nobody_may_where_the_feature_is_disabled(mock_site_context, rf):
    SitePublicProfileConfigFactory(enabled=False)
    learner = LearnerFactory()

    assert not may_use_section(_request_for(rf, learner.user))


@pytest.mark.parametrize("user", [None, AnonymousUser()], ids=["no-user", "anonymous"])
def test_a_request_with_nobody_signed_in_is_refused_without_a_query(
    rf, user: AnonymousUser | None
):
    # No database mark, so any query fails the test.
    request = rf.get("/")
    if user is not None:
        request.user = user

    assert not may_use_section(request)


@pytest.mark.django_db
def test_a_former_learner_who_once_switched_on_may_use_the_section(
    mock_site_context, rf
):
    SitePublicProfileConfigFactory(enabled=True)
    consent = PublicProfileConsentFactory()

    assert may_use_section(_request_for(rf, consent.profile.user))


@pytest.mark.django_db
def test_a_former_learner_who_never_switched_on_may_not(mock_site_context, rf):
    SitePublicProfileConfigFactory(enabled=True)
    profile = PublicProfileFactory()

    assert not may_use_section(_request_for(rf, profile.user))
