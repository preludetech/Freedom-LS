"""Who holds triage on the site of the organisation in view."""

from __future__ import annotations

import pytest

from django.test import RequestFactory

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_comments.factories import ContentCommentFactory
from freedom_ls.content_engine.factories import TopicFactory
from freedom_ls.educator_interface.panels.common.content_comment_access import (
    is_withheld,
    may_triage_content_comments,
    may_view_quiz_comments,
)
from freedom_ls.form_engine.enums import FormStrategy
from freedom_ls.form_engine.factories import FormFactory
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


def _request(user, organisation):
    request = RequestFactory().get("/")
    request.user = user
    request.organisation = organisation
    return request


@pytest.mark.django_db
def test_a_content_maintainer_passes_both_helpers(mock_site_context):
    user = UserFactory(staff=True)
    assign_site_role(user, "content_maintainer")
    request = _request(user, OrganisationFactory())

    assert (
        may_triage_content_comments(request),
        may_view_quiz_comments(request),
    ) == (True, True)


@pytest.mark.django_db
def test_a_site_admin_may_triage_but_not_view_quiz_comments(mock_site_context):
    user = UserFactory(staff=True)
    assign_site_role(user, "site_admin")
    request = _request(user, OrganisationFactory())

    assert (
        may_triage_content_comments(request),
        may_view_quiz_comments(request),
    ) == (True, False)


@pytest.mark.django_db
def test_an_organisation_question_bank_viewer_who_is_a_site_admin_may_not_view_quiz_comments(
    mock_site_context,
):
    organisation = OrganisationFactory()
    user = UserFactory(staff=True)
    assign_site_role(user, "site_admin")
    assign_role(UserFactory(superuser=True), user, "question_bank_viewer", organisation)

    assert may_view_quiz_comments(_request(user, organisation)) is False


@pytest.mark.django_db
def test_a_quiz_comment_is_withheld_from_a_viewer_without_the_quiz_permission(
    mock_site_context,
):
    user = UserFactory(staff=True)
    assign_site_role(user, "site_admin")
    request = _request(user, OrganisationFactory())
    comment = ContentCommentFactory(anchor=FormFactory(strategy=FormStrategy.QUIZ))
    comment.is_quiz_comment = True

    assert is_withheld(request, comment) is True


@pytest.mark.django_db
def test_a_comment_that_is_not_about_a_quiz_is_never_withheld(mock_site_context):
    user = UserFactory(staff=True)
    assign_site_role(user, "site_admin")
    request = _request(user, OrganisationFactory())
    comment = ContentCommentFactory(anchor=TopicFactory())

    assert is_withheld(request, comment) is False
