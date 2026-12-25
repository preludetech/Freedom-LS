from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import cast

import lxml.html
import pytest
import pytest_django.fixtures
from panel_framework.tables import BadgeColumn

from django.contrib.auth.models import AbstractBaseUser
from django.contrib.sites.models import Site
from django.core.paginator import Page
from django.test import Client, RequestFactory
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course, CourseAudience, CourseVisibility
from freedom_ls.course_interest.factories import CourseInterestFactory
from freedom_ls.educator_interface.panels.common.badges import (
    active_status_badge,
    retired_badge,
)
from freedom_ls.educator_interface.panels.course.data_tables import (
    CourseDataTable,
    CourseLearnerRegistrationDataTable,
)
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _interface_url,
    organisation_admin_viewer,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.retire import retire

# -- Task 5.1: visibility column + interest count -----------------------


def _organisation_request(
    site_aware_request: RequestFactory,
    organisation: Organisation | None = None,
    params: dict[str, str] | None = None,
):
    """A request resolved onto an organisation, as interface() leaves it: the
    course table reads the organisation to scope its cohort and learner
    counts."""
    request = site_aware_request.get("/", params or {})
    request.user = UserFactory(superuser=True)
    request.organisation = organisation or OrganisationFactory()
    return request


def _find_row(page, course: Course):
    for row in page.object_list:
        if row.pk == course.pk:
            return row
    raise AssertionError("course not found in table rows")


@pytest.mark.django_db
def test_course_table_includes_visibility_label(
    mock_site_context: Site, site_aware_request: RequestFactory
) -> None:
    """Each course row exposes its visibility human label."""
    course = CourseFactory(visibility=CourseVisibility.COMING_SOON)

    request = _organisation_request(site_aware_request)
    query = CourseDataTable.parse_query(request, "courses")
    page = CourseDataTable.get_rows(
        request, CourseDataTable.get_queryset(request), query
    )

    row = _find_row(page, course)
    assert row.get_visibility_display() == "Coming soon"


@pytest.mark.django_db
def test_course_table_interest_count_matches_interest_rows(
    mock_site_context: Site, site_aware_request: RequestFactory
) -> None:
    """The annotated interest count equals the number of CourseInterest rows."""
    course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
    CourseInterestFactory(course=course, user=UserFactory())
    CourseInterestFactory(course=course, user=UserFactory())

    other_course = CourseFactory()
    CourseInterestFactory(course=other_course, user=UserFactory())

    request = _organisation_request(site_aware_request)
    query = CourseDataTable.parse_query(request, "courses")
    page = CourseDataTable.get_rows(
        request, CourseDataTable.get_queryset(request), query
    )

    assert _find_row(page, course).interest_count == 2
    assert _find_row(page, other_course).interest_count == 1


@pytest.mark.django_db
def test_course_table_interest_count_is_site_scoped(
    mock_site_context: Site, site_aware_request: RequestFactory
) -> None:
    """Interest on a course belonging to another site never leaks into the table."""
    course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
    CourseInterestFactory(course=course, user=UserFactory())

    other_site = SiteFactory(name="OtherSite")
    other_course = CourseFactory(site=other_site)
    CourseInterestFactory(
        course=other_course,
        user=UserFactory(site=other_site),
        site=other_site,
    )

    request = _organisation_request(site_aware_request)
    query = CourseDataTable.parse_query(request, "courses")
    page = CourseDataTable.get_rows(
        request, CourseDataTable.get_queryset(request), query
    )

    row_pks = {row.pk for row in page.object_list}
    assert other_course.pk not in row_pks
    assert _find_row(page, course).interest_count == 1


@pytest.mark.django_db
def test_course_table_renders_visibility_and_interest_columns(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    """The rendered table shows the visibility label and interest count."""
    course = CourseFactory(
        title="Demand Course", visibility=CourseVisibility.COMING_SOON
    )
    CourseInterestFactory(course=course, user=UserFactory())
    organisation = OrganisationFactory()
    educator = UserFactory(staff=True)
    assign_object_role(educator, organisation, "organisation_admin")
    CohortCourseRegistrationFactory(
        cohort=CohortFactory(organisation=organisation), course=course
    )

    document = _get_document(
        logged_in_client(educator), _interface_url(organisation.slug, "courses")
    )

    (row,) = document.cssselect("#courses-table tbody tr")
    cells = [cell.text_content().strip() for cell in row.cssselect("td")]
    assert CourseVisibility.COMING_SOON.label in cells
    assert "1" in cells


# -- Query cost: total_learner_count must not grow with N ---------------


def _add_registrations(course: Course, organisation: Organisation, count: int) -> None:
    """Give ``course`` ``count`` cohort registrations and ``count`` direct ones,
    each held by a learner of its own."""
    for _ in range(count):
        cohort = CohortFactory(organisation=organisation, name=f"Cohort {uuid.uuid4()}")
        CohortMembershipFactory(cohort=cohort, learner__organisation=organisation)
        CohortCourseRegistrationFactory(cohort=cohort, course=course)
        LearnerCourseRegistrationFactory(
            learner__organisation=organisation, course=course, is_active=True
        )


@pytest.mark.django_db
class TestCourseTableTotalLearnerCountQueryCost:
    """total_learner_count unions cohort members with direct registrants to
    count unique people. The prefetch in CourseDataTable.get_queryset is what
    keeps that union's cost from growing with how many cohorts or direct
    registrations a course carries."""

    @pytest.mark.parametrize("registration_count", [1, 4])
    def test_query_count_does_not_grow_with_registration_count(
        self,
        mock_site_context: Site,
        site_aware_request: RequestFactory,
        django_assert_max_num_queries: pytest_django.fixtures.DjangoAssertNumQueries,
        registration_count: int,
    ) -> None:
        course = CourseFactory()
        organisation = OrganisationFactory()
        _add_registrations(course, organisation, registration_count)

        request = _organisation_request(site_aware_request, organisation)
        query = CourseDataTable.parse_query(request, "courses")

        with django_assert_max_num_queries(8):
            CourseDataTable.get_rows(
                request, CourseDataTable.get_queryset(request), query
            )


@pytest.mark.django_db
class TestInactiveCohortsDoNotCountAsActive:
    def test_active_cohorts_and_learners_skip_an_inactive_cohort(
        self, mock_site_context: Site, site_aware_request: RequestFactory
    ) -> None:
        organisation = OrganisationFactory()
        course = CourseFactory()
        active = CohortFactory(organisation=organisation)
        inactive = CohortFactory(organisation=organisation, is_active=False)
        CohortMembershipFactory(cohort=active, learner__organisation=organisation)
        CohortMembershipFactory(cohort=inactive, learner__organisation=organisation)
        CohortCourseRegistrationFactory(cohort=active, course=course)
        CohortCourseRegistrationFactory(cohort=inactive, course=course)
        request = _organisation_request(site_aware_request, organisation)
        query = CourseDataTable.parse_query(request, "courses")

        page = CourseDataTable.get_rows(
            request, CourseDataTable.get_queryset(request), query
        )

        row = _find_row(page, course)
        assert row.cohort_count == 1
        assert row.total_learner_count == 1


@pytest.mark.django_db
def test_course_page_cohort_table_shows_cohort_status_and_registration_status(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    educator = UserFactory(staff=True)
    assign_object_role(educator, organisation, "organisation_admin")
    course = CourseFactory()
    cohort = CohortFactory(organisation=organisation, is_active=False)
    CohortCourseRegistrationFactory(cohort=cohort, course=course, is_active=True)

    document = lxml.html.fromstring(
        logged_in_client(educator)
        .get(
            reverse(
                "educator_interface:interface",
                kwargs={
                    "organisation_slug": organisation.slug,
                    "path_string": f"courses/{course.pk}",
                },
            )
        )
        .content.decode()
    )

    (row,) = document.cssselect("section[data-panel='cohorts'] tbody tr")
    cells = [cell.text_content().strip() for cell in row.cssselect("td")]
    assert cells[1:3] == [
        active_status_badge(False).label,
        active_status_badge(True).label,
    ]


@pytest.mark.django_db
def test_the_courses_list_renders_its_empty_state_when_no_course_is_available(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = OrganisationFactory()
    CourseFactory(audience=CourseAudience.PUBLIC).organisations.add(
        OrganisationFactory()
    )
    client = logged_in_client(organisation_admin_viewer(organisation))

    response = client.get(_interface_url(organisation.slug, "courses"))

    assert CourseDataTable.empty_message in response.content.decode()


@pytest.mark.django_db
def test_courses_list_names_the_owner_under_a_shared_course_only(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    """Two courses with one title looked identical in the Title column."""
    organisation = OrganisationFactory(name="Harbour College")
    own = CourseFactory(title="Own Safety", audience=CourseAudience.PUBLIC)
    own.organisations.add(organisation)
    shared = CourseFactory(title="Shared Safety", audience=CourseAudience.PUBLIC)
    shared.organisations.add(OrganisationFactory(name="Northwind Logistics"))
    shared.shared_with.add(organisation)
    client = logged_in_client(organisation_admin_viewer(organisation))

    document = _get_document(client, _interface_url(organisation.slug, "courses"))

    notes = {
        element.text_content().strip()
        for element in document.cssselect("[data-testid='shared-by']")
    }
    (note,) = notes
    assert "Northwind Logistics" in note


def _status_column() -> BadgeColumn:
    (column,) = [
        column
        for column in CourseDataTable.get_columns()
        if isinstance(column, BadgeColumn)
    ]
    return column


def _retired_label() -> str:
    badge = retired_badge(timezone.now())
    assert badge is not None
    return badge.label


def _badge_labels(page: Page, course: Course) -> list[str]:
    column = _status_column()
    badge = column.badge(_find_row(page, course))
    return [badge.label] if badge else []


@pytest.mark.django_db
def test_course_table_lists_a_retired_course_with_a_retired_badge(
    mock_site_context: Site, site_aware_request: RequestFactory
) -> None:
    course = retire(cast(Course, CourseFactory()))

    request = _organisation_request(
        site_aware_request, params={"courses-status": "retired"}
    )
    query = CourseDataTable.parse_query(request, "courses")
    page = CourseDataTable.get_rows(
        request, CourseDataTable.get_queryset(request), query
    )

    assert _badge_labels(page, course) == [_retired_label()]


@pytest.mark.django_db
def test_course_table_shows_no_badge_for_a_live_course(
    mock_site_context: Site, site_aware_request: RequestFactory
) -> None:
    course = CourseFactory()

    request = _organisation_request(site_aware_request)
    query = CourseDataTable.parse_query(request, "courses")
    page = CourseDataTable.get_rows(
        request, CourseDataTable.get_queryset(request), query
    )

    assert _badge_labels(page, course) == []


@pytest.mark.django_db
def test_course_cards_leave_out_the_status_label_for_a_live_course(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    """A live course's card showed a bare "Status" label with no value beside it."""
    organisation = OrganisationFactory()
    live = CourseFactory(title="Live Safety")
    live.organisations.add(organisation)
    gone = retire(cast(Course, CourseFactory(title="Gone Safety")))
    gone.organisations.add(organisation)
    client = logged_in_client(organisation_admin_viewer(organisation))

    document = _get_document(
        client,
        _interface_url(organisation.slug, "courses")
        + "?courses-status=live&courses-status=retired",
    )

    status_header = _status_column().header
    status_labels_by_card = {
        "Gone Safety" in card.text_content(): [
            dt.text_content().strip()
            for dt in card.cssselect("dt")
            if dt.text_content().strip() == status_header
        ]
        for card in document.cssselect("li.panel-data-table-card")
    }
    assert status_labels_by_card == {True: [status_header], False: []}


@pytest.mark.django_db
class TestRestartedLearnersCountOnce:
    def test_the_course_table_counts_a_restarted_learner_once(
        self, mock_site_context: Site, site_aware_request: RequestFactory
    ) -> None:
        organisation = OrganisationFactory()
        earlier = LearnerCourseRegistrationFactory(
            learner__organisation=organisation, is_active=True
        )
        restart_course(
            earlier.learner, earlier.course, actor=UserFactory(), reason="Fresh start"
        )
        request = _organisation_request(site_aware_request, organisation)
        query = CourseDataTable.parse_query(request, "courses")

        page = CourseDataTable.get_rows(
            request, CourseDataTable.get_queryset(request), query
        )

        row = _find_row(page, earlier.course)
        assert (row.direct_learner_count, row.total_learner_count) == (1, 1)

    def test_the_learner_registrations_table_lists_one_row_for_a_restarted_learner(
        self, mock_site_context: Site, site_aware_request: RequestFactory
    ) -> None:
        organisation = OrganisationFactory()
        earlier = LearnerCourseRegistrationFactory(
            learner__organisation=organisation, is_active=True
        )
        restart = restart_course(
            earlier.learner, earlier.course, actor=UserFactory(), reason="Fresh start"
        )
        request = _organisation_request(site_aware_request, organisation)

        rows = list(CourseLearnerRegistrationDataTable.get_queryset(request))

        assert [row.pk for row in rows] == [restart.pk]


@pytest.fixture
def retired_course_organisation(mock_site_context: Site) -> Organisation:
    """An organisation with one live course ("Live Safety") and one retired
    course ("Gone Safety")."""
    organisation = OrganisationFactory()
    CourseFactory(title="Live Safety").organisations.add(organisation)
    retire(cast(Course, CourseFactory(title="Gone Safety"))).organisations.add(
        organisation
    )
    return cast(Organisation, organisation)


def _courses_content(
    client: Client, organisation: Organisation, params: dict[str, str | list[str]]
) -> str:
    return client.get(
        _interface_url(organisation.slug, "courses"), params
    ).content.decode()


@pytest.mark.django_db
class TestCourseStatusFilter:
    def test_a_retired_course_is_hidden_by_default(
        self,
        mock_site_context: Site,
        logged_in_client: Callable[[User], Client],
        retired_course_organisation: Organisation,
    ) -> None:
        client = logged_in_client(
            organisation_admin_viewer(retired_course_organisation)
        )

        content = _courses_content(client, retired_course_organisation, {})

        assert "Live Safety" in content
        assert "Gone Safety" not in content

    def test_the_retired_status_lists_the_retired_course_with_its_badge(
        self,
        mock_site_context: Site,
        logged_in_client: Callable[[User], Client],
        retired_course_organisation: Organisation,
    ) -> None:
        client = logged_in_client(
            organisation_admin_viewer(retired_course_organisation)
        )

        content = _courses_content(
            client, retired_course_organisation, {"courses-status": "retired"}
        )

        assert "Gone Safety" in content
        assert "Live Safety" not in content
        cells = lxml.html.fromstring(content).cssselect("#courses-table tbody td")
        assert _retired_label() in [cell.text_content().strip() for cell in cells]

    def test_both_statuses_list_every_course(
        self,
        mock_site_context: Site,
        logged_in_client: Callable[[User], Client],
        retired_course_organisation: Organisation,
    ) -> None:
        client = logged_in_client(
            organisation_admin_viewer(retired_course_organisation)
        )

        content = _courses_content(
            client,
            retired_course_organisation,
            {"courses-status": ["live", "retired"]},
        )

        assert "Live Safety" in content
        assert "Gone Safety" in content

    def test_an_emptied_status_returns_to_live_courses(
        self,
        mock_site_context: Site,
        logged_in_client: Callable[[User], Client],
        retired_course_organisation: Organisation,
    ) -> None:
        client = logged_in_client(
            organisation_admin_viewer(retired_course_organisation)
        )

        content = _courses_content(
            client, retired_course_organisation, {"courses-status": ""}
        )

        assert "Live Safety" in content
        assert "Gone Safety" not in content

    def test_the_status_chip_has_no_remove_control_at_its_default(
        self,
        mock_site_context: Site,
        logged_in_client: Callable[[User], Client],
        retired_course_organisation: Organisation,
    ) -> None:
        client = logged_in_client(
            organisation_admin_viewer(retired_course_organisation)
        )

        document = lxml.html.fromstring(
            _courses_content(client, retired_course_organisation, {})
        )

        assert document.xpath("//*[@id='courses-table']//summary") != []
        assert document.xpath("//a[@aria-label='Remove Status filter']") == []

    def test_a_table_of_only_retired_courses_offers_to_show_all(
        self, mock_site_context: Site, logged_in_client: Callable[[User], Client]
    ) -> None:
        organisation = OrganisationFactory()
        retire(cast(Course, CourseFactory(title="Gone Safety"))).organisations.add(
            organisation
        )
        client = logged_in_client(organisation_admin_viewer(organisation))

        content = _courses_content(client, organisation, {})

        assert CourseDataTable.empty_no_results in content
        assert CourseDataTable.empty_message not in content
        document = lxml.html.fromstring(content)
        (href,) = {
            link.get("href")
            for link in document.cssselect("#courses-table tbody a[href]")
        }
        assert "Gone Safety" in client.get(href).content.decode()


@pytest.mark.django_db
def test_the_course_search_matches_part_of_a_title(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = OrganisationFactory()
    CourseFactory(title="Forklift Safety").organisations.add(organisation)
    CourseFactory(title="Python Basics").organisations.add(organisation)
    client = logged_in_client(organisation_admin_viewer(organisation))

    content = _courses_content(client, organisation, {"courses-q": "klift"})

    assert "Forklift Safety" in content
    assert "Python Basics" not in content


def _course_list_headers(client: Client, organisation: Organisation) -> set[str]:
    document = _get_document(client, _interface_url(organisation.slug, "courses"))
    return {th.text_content().strip() for th in document.cssselect("thead th")}


@pytest.mark.django_db
def test_a_content_maintainers_course_list_has_no_cohort_or_learner_columns(
    content_maintainer: Client,
) -> None:
    organisation = OrganisationFactory()
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    course.organisations.add(organisation)

    headers = _course_list_headers(content_maintainer, organisation)

    assert headers == {
        column.header
        for column in CourseDataTable.get_columns()
        if column.header not in CourseDataTable.COHORT_COLUMN_HEADERS
    }


@pytest.mark.django_db
def test_an_organisation_admins_course_list_keeps_the_cohort_and_learner_columns(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = OrganisationFactory()
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    course.organisations.add(organisation)
    client = logged_in_client(organisation_admin_viewer(organisation))

    headers = _course_list_headers(client, organisation)

    assert headers >= CourseDataTable.COHORT_COLUMN_HEADERS
