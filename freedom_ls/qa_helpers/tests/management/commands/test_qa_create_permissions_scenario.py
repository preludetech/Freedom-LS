"""Re-running the permissions seed makes its learners active again."""

from __future__ import annotations

from typing import cast

import pytest

from django.conf import settings
from django.contrib.sites.models import Site

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.learner_management.factories import CohortFactory, LearnerFactory
from freedom_ls.learner_management.models import Cohort, Learner
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.qa_helpers.management.commands.qa_create_permissions_scenario import (
    _ensure_membership,
    _ensure_user_registration,
)

pytestmark = pytest.mark.dev_tooling


@pytest.mark.django_db
def test_ensuring_a_registration_reactivates_its_learner(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    learner = cast(Learner, LearnerFactory(organisation=organisation, is_active=False))

    _ensure_user_registration(
        mock_site_context, organisation, learner.user, CourseFactory()
    )

    learner.refresh_from_db()
    assert learner.is_active is True


@pytest.mark.django_db
def test_ensuring_a_membership_reactivates_its_learner(
    mock_site_context: Site,
) -> None:
    cohort = cast(Cohort, CohortFactory())
    user = UserFactory()
    learner = cast(
        Learner,
        LearnerFactory(user=user, organisation=cohort.organisation, is_active=False),
    )

    _ensure_membership(mock_site_context, cohort, user)

    learner.refresh_from_db()
    assert learner.is_active is True
