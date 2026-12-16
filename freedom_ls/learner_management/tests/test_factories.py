"""LearnerFactory sets is_active to the requested value and returns the existing row."""

import pytest

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.models import Learner
from freedom_ls.organisations.factories import OrganisationFactory


@pytest.mark.django_db
class TestLearnerFactory:
    def test_default_reactivates_a_deactivated_learner(self, mock_site_context):
        user = UserFactory()
        organisation = OrganisationFactory()
        learner = Learner.objects.create(
            user=user, organisation=organisation, is_active=False
        )

        returned = LearnerFactory(user=user, organisation=organisation)

        learner.refresh_from_db()
        assert returned.pk == learner.pk
        assert learner.is_active is True

    def test_inactive_request_keeps_a_deactivated_learner_deactivated(
        self, mock_site_context
    ):
        user = UserFactory()
        organisation = OrganisationFactory()
        learner = Learner.objects.create(
            user=user, organisation=organisation, is_active=False
        )

        returned = LearnerFactory(user=user, organisation=organisation, is_active=False)

        learner.refresh_from_db()
        assert returned.pk == learner.pk
        assert learner.is_active is False

    def test_inactive_request_deactivates_an_active_learner(self, mock_site_context):
        user = UserFactory()
        organisation = OrganisationFactory()
        learner = Learner.objects.create(
            user=user, organisation=organisation, is_active=True
        )

        returned = LearnerFactory(user=user, organisation=organisation, is_active=False)

        learner.refresh_from_db()
        assert returned.pk == learner.pk
        assert learner.is_active is False
