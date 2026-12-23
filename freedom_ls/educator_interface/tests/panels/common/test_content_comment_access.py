"""Who holds triage on the site of the organisation in view."""

from __future__ import annotations

import pytest

from django.test import RequestFactory

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.educator_interface.panels.common.content_comment_access import (
    may_triage_content_comments,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_site_role


@pytest.mark.django_db
def test_a_content_maintainer_may_triage_content_comments(mock_site_context):
    organisation = OrganisationFactory()
    user = UserFactory(staff=True)
    assign_site_role(user, "content_maintainer")
    request = RequestFactory().get("/")
    request.user = user
    request.organisation = organisation

    assert may_triage_content_comments(request) is True


@pytest.mark.django_db
def test_an_educator_with_an_organisation_role_may_not_triage_content_comments(
    mock_site_context,
):
    organisation = OrganisationFactory()
    user = UserFactory(staff=True)
    assign_role(UserFactory(superuser=True), user, "organisation_admin", organisation)
    request = RequestFactory().get("/")
    request.user = user
    request.organisation = organisation

    assert may_triage_content_comments(request) is False
