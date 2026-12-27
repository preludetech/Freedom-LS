from __future__ import annotations

import uuid
from collections.abc import Callable, Iterator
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
from freedom_ls.content_engine.course_list_counts import (
    CourseListCount,
    course_list_counts,
    use_course_list_counts,
)
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CourseReferencePartFactory,
)
from freedom_ls.content_engine.models import Course, CourseAudience, CourseVisibility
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
from freedom_ls.tests.retire import retire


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
    def test_a_retired_course_is_hidden_by_default_and_the_chip_cannot_be_removed(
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
        document = lxml.html.fromstring(content)
        assert document.xpath("//*[@id='courses-table']//summary") != []
        assert document.xpath("//a[@aria-label='Remove Status filter']") == []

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

    def test_both_statuses_list_every_course_and_label_only_the_retired_card(
        self,
        mock_site_context: Site,
        logged_in_client: Callable[[User], Client],
        retired_course_organisation: Organisation,
    ) -> None:
        """A live course's card showed a bare "Status" label with no value
        beside it."""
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
        status_header = _status_column().header
        status_labels_by_card = {
            "Gone Safety" in card.text_content(): [
                dt.text_content().strip()
                for dt in card.cssselect("dt")
                if dt.text_content().strip() == status_header
            ]
            for card in lxml.html.fromstring(content).cssselect(
                "li.panel-data-table-card"
            )
        }
        assert status_labels_by_card == {True: [status_header], False: []}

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

    hidden_headers = CourseDataTable.COHORT_COLUMN_HEADERS | {
        count.header for count in course_list_counts()
    }
    assert headers == {
        column.header
        for column in CourseDataTable.get_columns()
        if column.header not in hidden_headers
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


# -- Counts other apps register, stood in for by one over reference_parts ----

_STAND_IN_COUNT = CourseListCount(
    "Reference parts", "reference_parts", "freedom_ls.content_engine"
)


@pytest.fixture
def stand_in_count() -> Iterator[CourseListCount]:
    with use_course_list_counts((_STAND_IN_COUNT,)):
        yield _STAND_IN_COUNT


@pytest.mark.django_db
class TestRegisteredCourseListCounts:
    def test_a_registered_count_is_shown_in_the_column_after_visibility(
        self,
        mock_site_context: Site,
        logged_in_client: Callable[[User], Client],
        stand_in_count: CourseListCount,
    ) -> None:
        organisation = OrganisationFactory()
        course = CourseFactory()
        course.organisations.add(organisation)
        CourseReferencePartFactory(course=course, order=0)
        CourseReferencePartFactory(course=course, order=1)
        client = logged_in_client(organisation_admin_viewer(organisation))

        document = _get_document(client, _interface_url(organisation.slug, "courses"))

        headers = [th.text_content().strip() for th in document.cssselect("thead th")]
        (row,) = document.cssselect("#courses-table tbody tr")
        cells = [cell.text_content().strip() for cell in row.cssselect("td")]
        position = headers.index("Visibility") + 1
        assert (headers[position], cells[position]) == (stand_in_count.header, "2")

    def test_a_registered_count_is_hidden_from_a_viewer_who_cannot_see_cohorts(
        self, content_maintainer: Client, stand_in_count: CourseListCount
    ) -> None:
        organisation = OrganisationFactory()
        CourseFactory(audience=CourseAudience.PUBLIC).organisations.add(organisation)

        headers = _course_list_headers(content_maintainer, organisation)

        assert "Visibility" in headers
        assert stand_in_count.header not in headers

    def test_with_no_registered_count_there_is_no_extra_column(self) -> None:
        with use_course_list_counts(()):
            headers = [column.header for column in CourseDataTable.get_columns()]

        assert headers == [
            "Title",
            "Status",
            "Visibility",
            "Active Learners",
            "Active Cohorts",
            "Cohorts",
        ]

    def test_a_registered_count_adds_no_query_per_course(
        self,
        mock_site_context: Site,
        site_aware_request: RequestFactory,
        django_assert_max_num_queries: pytest_django.fixtures.DjangoAssertNumQueries,
        stand_in_count: CourseListCount,
    ) -> None:
        organisation = OrganisationFactory()
        for _ in range(3):
            course = CourseFactory()
            _add_registrations(course, organisation, 1)
            CourseReferencePartFactory(course=course, order=0)
        request = _organisation_request(site_aware_request, organisation)
        query = CourseDataTable.parse_query(request, "courses")

        with django_assert_max_num_queries(8):
            CourseDataTable.get_rows(
                request, CourseDataTable.get_queryset(request), query
            )
