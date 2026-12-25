"""Who sees the Content comments section, and what its CSV export holds."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from panel_framework.scoping import ScopeDenied

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.db import connection
from django.test import Client, RequestFactory
from django.test.utils import CaptureQueriesContext

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_comments.factories import (
    ContentCommentFactory,
    ContentCommentStatusChangeFactory,
)
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.educator_interface.panels.content_comments.config import (
    ContentCommentConfig,
)
from freedom_ls.educator_interface.tests.helpers import (
    _export_content_comments,
    _get_document,
    _interface_url,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_site_role
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.site_context import site_context

pytestmark = pytest.mark.django_db


def _nav_links(
    client: Client, organisation: Organisation, path: str
) -> list[str | None]:
    page = _get_document(client, _interface_url(organisation.slug, path))
    (nav,) = page.cssselect("#sidebar-nav")
    return [a.get("href") for a in nav.cssselect("a")]


@pytest.fixture
def content_maintainer(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> Client:
    user = UserFactory(staff=True)
    assign_site_role(user, "content_maintainer")
    return logged_in_client(user)


def test_a_content_maintainer_sees_the_section_in_every_organisation(
    content_maintainer: Client,
):
    organisations = [OrganisationFactory(), OrganisationFactory()]

    seen = [
        (
            content_maintainer.get(
                _interface_url(organisation.slug, "content-comments")
            ).status_code,
            _interface_url(organisation.slug, "content-comments")
            in _nav_links(content_maintainer, organisation, "content-comments"),
        )
        for organisation in organisations
    ]

    assert seen == [(200, True), (200, True)]


@pytest.mark.parametrize(
    "path",
    [
        "dashboard",
        "cohorts",
        "learners",
        "staff",
        "audit-log",
        "organisation-settings",
    ],
)
def test_a_content_maintainer_gets_a_404_from_every_other_section(
    content_maintainer: Client, path: str
):
    organisation = OrganisationFactory()

    response = content_maintainer.get(_interface_url(organisation.slug, path))

    assert response.status_code == 404


@pytest.mark.parametrize("role", ["organisation_admin", "question_bank_viewer"])
def test_a_holder_of_an_organisation_role_gets_a_404(
    mock_site_context, logged_in_client, role: str
):
    organisation = OrganisationFactory()
    user = UserFactory(staff=True)
    assign_role(UserFactory(superuser=True), user, role, organisation)

    response = logged_in_client(user).get(
        _interface_url(organisation.slug, "content-comments")
    )

    assert response.status_code == 404


def test_an_organisation_admin_has_no_content_comments_menu_entry(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    user = UserFactory(staff=True)
    assign_role(UserFactory(superuser=True), user, "organisation_admin", organisation)

    links = _nav_links(logged_in_client(user), organisation, "courses")

    assert _interface_url(organisation.slug, "content-comments") not in links


def test_a_comment_on_another_site_is_not_authorised(mock_site_context):
    organisation = OrganisationFactory()
    other_site = SiteFactory()
    with site_context(other_site):
        foreign = ContentCommentFactory()
    request = RequestFactory().get("/")
    request.organisation = organisation

    with pytest.raises(ScopeDenied):
        ContentCommentConfig.authorise_instance(request, foreign)


def test_a_comment_on_another_organisations_course_is_authorised(mock_site_context):
    organisation = OrganisationFactory()
    course = CourseFactory()
    course.organisations.add(OrganisationFactory())
    comment = ContentCommentFactory(course=course)
    request = RequestFactory().get("/")
    request.organisation = organisation

    ContentCommentConfig.authorise_instance(request, comment)


def test_the_export_follows_the_status_filter(content_maintainer: Client):
    ContentCommentFactory(text="Still open")
    resolved = ContentCommentFactory(text="Settled", status="resolved")
    ContentCommentStatusChangeFactory(comment=resolved)

    _header, rows, _disposition = _export_content_comments(
        content_maintainer, {"content_comments-status": "resolved"}
    )

    assert [row["Text"] for row in rows] == ["Settled"]


def test_the_export_follows_the_tag_filter(content_maintainer: Client):
    ContentCommentFactory(text="Wrong", tags=["error"])
    ContentCommentFactory(text="Fine", tags=["unclear"])

    _header, rows, _disposition = _export_content_comments(
        content_maintainer, {"content_comments-tag": "error"}
    )

    assert [row["Text"] for row in rows] == ["Wrong"]


def test_the_export_is_named_for_the_site(content_maintainer: Client):
    _header, _rows, disposition = _export_content_comments(content_maintainer)

    assert disposition.startswith('attachment; filename="content_comments-')


def test_the_export_holds_this_sites_rows_only(content_maintainer: Client):
    ContentCommentFactory(text="Mine")
    with site_context(SiteFactory()):
        ContentCommentFactory(text="Theirs")

    _header, rows, _disposition = _export_content_comments(content_maintainer)

    assert [row["Text"] for row in rows] == ["Mine"]


def test_an_export_writes_one_entry_with_the_count_and_filters(
    content_maintainer: Client,
):
    ContentCommentFactory(tags=["error"])
    ContentCommentFactory(tags=["error"])
    ContentCommentFactory(tags=["unclear"])

    _export_content_comments(content_maintainer, {"content_comments-tag": "error"})

    entry = AuditLogEntry.objects.get(action="content_comment.exported")
    assert (
        entry.details["count"],
        ContentComment.Tag.ERROR.label in entry.details["filters"],
    ) == (
        2,
        True,
    )


def test_the_export_query_count_does_not_grow_with_the_rows(
    content_maintainer: Client,
):
    ContentCommentFactory.create_batch(2)
    with CaptureQueriesContext(connection) as few:
        _export_content_comments(content_maintainer)

    ContentCommentFactory.create_batch(8)
    with CaptureQueriesContext(connection) as many:
        _export_content_comments(content_maintainer)

    assert len(many) <= len(few) + 1
