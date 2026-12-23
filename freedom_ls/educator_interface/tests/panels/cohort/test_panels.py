"""The cohort details, completion, name, staff and status panels."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import cast

import lxml.html
import pytest

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    CourseFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.tests.helpers import (
    _add_member,
    _cohort_admin_on,
    _cohort_page,
    _cohort_url,
    _get_document,
    _interface_url,
    _post,
    _shared_and_own_course_world,
    organisation_admin_viewer,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.utils import ensure_course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.panel_triggers import trigger_url
from freedom_ls.tests.retire import retire


@pytest.mark.django_db
def test_settings_offers_deactivate_on_an_active_cohort(staff_client: Client) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    page_url = _interface_url(organisation.slug, f"cohorts/{cohort.pk}")

    document = _get_document(staff_client, f"{page_url}/__tabs/settings")

    triggers = {
        trigger_url(button)
        for button in document.cssselect("a[aria-haspopup='dialog'][hx-get]")
    }
    assert (
        f"{page_url}/__tabs/settings/__panels/status/__actions/deactivate" in triggers
    )
    assert (
        f"{page_url}/__tabs/settings/__panels/status/__actions/reactivate"
        not in triggers
    )


@pytest.mark.django_db
def test_settings_offers_reactivate_on_an_inactive_cohort(staff_client: Client) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation, is_active=False)
    page_url = _interface_url(organisation.slug, f"cohorts/{cohort.pk}")

    document = _get_document(staff_client, f"{page_url}/__tabs/settings")

    triggers = {
        trigger_url(button)
        for button in document.cssselect("a[aria-haspopup='dialog'][hx-get]")
    }
    assert (
        f"{page_url}/__tabs/settings/__panels/status/__actions/reactivate" in triggers
    )
    assert (
        f"{page_url}/__tabs/settings/__panels/status/__actions/deactivate"
        not in triggers
    )


def _add_cohort_progress(
    registration: CohortCourseRegistration, learner: Learner, completed: bool
) -> None:
    CourseProgressFactory(
        learner=learner,
        course=registration.course,
        learner_registration=None,
        cohort_registration=registration,
        completed_time=timezone.now() if completed else None,
    )


def _completion_card(document: lxml.html.HtmlElement) -> lxml.html.HtmlElement:
    (card,) = document.cssselect("section[data-panel='completion']")
    return card


@pytest.fixture
def completion_scenario() -> tuple[Cohort, CohortCourseRegistration, Learner]:
    """A cohort registered for one course, with two members holding one course
    progress record each; the returned learner's record is the completed one."""
    cohort = cast(Cohort, CohortFactory(organisation=OrganisationFactory()))
    registration = cast(
        CohortCourseRegistration,
        CohortCourseRegistrationFactory(
            cohort=cohort, course=CourseFactory(title="Algebra")
        ),
    )
    done = _add_member(cohort)
    _add_cohort_progress(registration, done, completed=True)
    _add_cohort_progress(registration, _add_member(cohort), completed=False)
    return cohort, registration, done


@pytest.mark.django_db
def test_course_completion_reads_one_of_two_completed(
    staff_client: Client,
    completion_scenario: tuple[Cohort, CohortCourseRegistration, Learner],
) -> None:
    cohort, _, _ = completion_scenario

    card = _completion_card(_cohort_page(staff_client, cohort))

    text = " ".join(card.text_content().split())
    assert "Algebra" in text
    assert "1 of 2 completed" in text


@pytest.mark.django_db
def test_the_course_completion_list_shows_no_list_markers(
    staff_client: Client,
    completion_scenario: tuple[Cohort, CohortCourseRegistration, Learner],
) -> None:
    """The theme bullets and indents bare lists, so the card's rows had both."""
    cohort, _, _ = completion_scenario

    card = _completion_card(_cohort_page(staff_client, cohort))

    (course_list,) = card.cssselect("ul")
    assert "list-none" in course_list.get("class").split()


@pytest.mark.django_db
def test_course_completion_progress_bar_is_at_fifty(
    staff_client: Client,
    completion_scenario: tuple[Cohort, CohortCourseRegistration, Learner],
) -> None:
    cohort, _, _ = completion_scenario

    card = _completion_card(_cohort_page(staff_client, cohort))

    (bar,) = card.cssselect("progress")
    assert bar.get("value") == "50"


@pytest.mark.django_db
def test_course_completion_falls_when_the_completed_member_leaves(
    staff_client: Client,
    completion_scenario: tuple[Cohort, CohortCourseRegistration, Learner],
) -> None:
    cohort, _, done = completion_scenario
    CohortMembership.objects.get(cohort=cohort, learner=done).delete()

    card = _completion_card(_cohort_page(staff_client, cohort))

    assert "0 of 1 completed" in " ".join(card.text_content().split())


def _restart_in_place(
    registration: CohortCourseRegistration, learner: Learner
) -> CourseProgress:
    """Restart `learner` off the cohort registration and return the new run's record."""
    restart = restart_course(
        learner, registration.course, actor=UserFactory(), reason="Fresh start"
    )
    return ensure_course_progress_record(learner, registration.course, restart)


@pytest.mark.django_db
def test_a_member_restarted_from_a_completed_run_counts_at_the_new_run(
    mock_site_context: Site,
    staff_client: Client,
    completion_scenario: tuple[Cohort, CohortCourseRegistration, Learner],
) -> None:
    cohort, registration, done = completion_scenario
    _add_cohort_progress(registration, _add_member(cohort), completed=True)
    _restart_in_place(registration, done)

    card = _completion_card(_cohort_page(staff_client, cohort))

    assert "1 of 3 completed" in " ".join(card.text_content().split())


@pytest.mark.django_db
def test_a_member_restarted_twice_counts_once_at_the_latest_run(
    mock_site_context: Site,
    staff_client: Client,
    completion_scenario: tuple[Cohort, CohortCourseRegistration, Learner],
) -> None:
    cohort, registration, done = completion_scenario
    _restart_in_place(registration, done)
    second = _restart_in_place(registration, done)
    CourseProgress.objects.filter(pk=second.pk).update(completed_time=timezone.now())

    card = _completion_card(_cohort_page(staff_client, cohort))

    assert "1 of 2 completed" in " ".join(card.text_content().split())


@pytest.mark.django_db
def test_the_completion_panel_query_count_is_fixed_whatever_the_restarts(
    mock_site_context: Site,
    staff_client: Client,
    completion_scenario: tuple[Cohort, CohortCourseRegistration, Learner],
    django_assert_max_num_queries: Callable[..., object],
) -> None:
    cohort, registration, done = completion_scenario
    _cohort_page(staff_client, cohort)
    with CaptureQueriesContext(connection) as before:
        _cohort_page(staff_client, cohort)
    _restart_in_place(registration, done)
    other = _add_member(cohort)
    _add_cohort_progress(registration, other, completed=False)
    _restart_in_place(registration, other)

    with django_assert_max_num_queries(len(before.captured_queries) + 3):
        _cohort_page(staff_client, cohort)


@pytest.mark.django_db
def test_an_inactive_cohort_still_shows_completion_for_active_registrations(
    staff_client: Client,
    completion_scenario: tuple[Cohort, CohortCourseRegistration, Learner],
) -> None:
    cohort, _, _ = completion_scenario
    cohort.is_active = False
    cohort.save()

    card = _completion_card(_cohort_page(staff_client, cohort))

    assert "1 of 2 completed" in " ".join(card.text_content().split())


@pytest.mark.django_db
def test_course_completion_leaves_out_an_inactive_registration(
    staff_client: Client,
) -> None:
    cohort = CohortFactory(organisation=OrganisationFactory())
    CohortCourseRegistrationFactory(
        cohort=cohort, course=CourseFactory(title="Retired"), is_active=False
    )

    card = _completion_card(_cohort_page(staff_client, cohort))

    assert "Retired" not in card.text_content()
    assert "No courses registered." in card.text_content()


def _overview_register_url(organisation: Organisation, cohort: Cohort) -> str:
    return _cohort_url(
        organisation,
        cohort,
        "/__tabs/overview/__panels/completion/__actions/register",
    )


def _cohort_viewer_on(cohort: Cohort) -> User:
    viewer = cast(User, UserFactory(staff=True))
    assign_object_role(viewer, cohort, "cohort_viewer")
    return viewer


def _organisation_admin_on(cohort: Cohort) -> User:
    return organisation_admin_viewer(cohort.organisation)


def _cohort_admin_of(cohort: Cohort) -> User:
    return _cohort_admin_on(cohort.organisation, cohort)


@pytest.mark.django_db
@pytest.mark.parametrize("viewer_of", [_organisation_admin_on, _cohort_admin_of])
def test_an_empty_course_completion_card_offers_register_for_a_course(
    mock_site_context: Site,
    logged_in_client: Callable[[User], Client],
    viewer_of: Callable[[Cohort], User],
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    CohortCourseRegistrationFactory(cohort=cohort, is_active=False)

    card = _completion_card(_cohort_page(logged_in_client(viewer_of(cohort)), cohort))

    (trigger,) = card.cssselect("a[aria-haspopup='dialog'][hx-get]")
    assert trigger.text_content().strip() == "Register for a course"
    assert trigger_url(trigger) == _overview_register_url(organisation, cohort)
    assert "No courses registered." in trigger.getparent().text_content()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("viewer_of", "is_active"),
    [
        (_cohort_viewer_on, True),
        (_organisation_admin_on, False),
        (_cohort_admin_of, False),
    ],
)
def test_an_empty_course_completion_card_is_the_message_alone_when_registering_is_refused(
    mock_site_context: Site,
    logged_in_client: Callable[[User], Client],
    viewer_of: Callable[[Cohort], User],
    is_active: bool,
) -> None:
    cohort = cast(
        Cohort,
        CohortFactory(organisation=OrganisationFactory(), is_active=is_active),
    )

    card = _completion_card(_cohort_page(logged_in_client(viewer_of(cohort)), cohort))

    assert "No courses registered." in card.text_content()
    assert card.cssselect("a, button") == []


@pytest.mark.django_db
def test_a_course_completion_card_with_a_course_offers_no_register_button(
    staff_client: Client,
    completion_scenario: tuple[Cohort, CohortCourseRegistration, Learner],
) -> None:
    cohort, _, _ = completion_scenario

    card = _completion_card(_cohort_page(staff_client, cohort))

    assert card.cssselect("a, button") == []


@pytest.mark.django_db
def test_registering_from_the_overview_navigates_to_the_overview(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    course = CourseFactory()
    client = logged_in_client(organisation_admin_viewer(organisation))

    response = _post(
        client,
        _overview_register_url(organisation, cohort),
        {"course": str(course.pk)},
    )

    assert response.status_code == 204
    assert json.loads(response["HX-Location"])["path"] == _cohort_url(
        organisation, cohort, "/__tabs/overview"
    )
    assert cohort.course_registrations.filter(course=course, is_active=True).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("viewer_of", "is_active", "status"),
    [(_cohort_viewer_on, True, 403), (_organisation_admin_on, False, 422)],
)
def test_a_direct_register_post_from_the_overview_is_refused(
    mock_site_context: Site,
    logged_in_client: Callable[[User], Client],
    viewer_of: Callable[[Cohort], User],
    is_active: bool,
    status: int,
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation, is_active=is_active))
    course = CourseFactory()

    response = _post(
        logged_in_client(viewer_of(cohort)),
        _overview_register_url(organisation, cohort),
        {"course": str(course.pk)},
    )

    assert response.status_code == status
    assert not cohort.course_registrations.exists()


def _settings_url(organisation: Organisation, cohort: Cohort) -> str:
    return _interface_url(organisation.slug, f"cohorts/{cohort.pk}/__tabs/settings")


def _staff_section(document: lxml.html.HtmlElement) -> lxml.html.HtmlElement:
    (section,) = document.cssselect("section[data-panel='staff']")
    return section


@pytest.mark.django_db
def test_the_settings_tab_names_each_staff_member_and_their_role(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    grantor = LearnerFactory(user__superuser=True).user
    educator = LearnerFactory(
        user__first_name="Ada", user__last_name="Lovelace", organisation=organisation
    ).user
    assign_role(grantor, educator, "cohort_admin", cohort)
    admin = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(grantor, admin, "organisation_admin", organisation)

    document = _get_document(
        logged_in_client(admin), _settings_url(organisation, cohort)
    )

    text = " ".join(_staff_section(document).text_content().split())
    assert "Ada Lovelace" in text
    assert "Cohort Admin" in text or "Cohort admin" in text
    assert not document.cssselect("section[data-panel='educators']")


@pytest.mark.django_db
def test_the_settings_tab_staff_names_are_small_semibold_beside_a_small_avatar(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    """A staff member is the small person row. The name used to render at the
    base size and regular weight beside a medium avatar."""
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    grantor = LearnerFactory(user__superuser=True).user
    educator = LearnerFactory(
        user__first_name="Ada", user__last_name="Lovelace", organisation=organisation
    ).user
    assign_role(grantor, educator, "cohort_admin", cohort)
    admin = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(grantor, admin, "organisation_admin", organisation)

    document = _get_document(
        logged_in_client(admin), _settings_url(organisation, cohort)
    )

    (name,) = [
        n
        for n in _staff_section(document).cssselect("span.truncate")
        if n.text_content().strip() == "Ada Lovelace"
    ]
    classes = " ".join(
        " ".join(
            a.get("class", "")
            for a in [name, *name.iterancestors("span", "div")]
            if a.getparent() is not None and a.tag != "li"
        ).split()
    )
    assert "text-sm" in classes
    assert "font-semibold" in classes
    assert _staff_section(document).cssselect("span.size-6")
    assert not _staff_section(document).cssselect("span.size-8")


@pytest.mark.django_db
def test_the_settings_tab_shows_a_nameless_staff_members_email_as_stored(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    grantor = LearnerFactory(user__superuser=True).user
    educator = LearnerFactory(
        user__first_name="",
        user__last_name="",
        user__email="Mixed.Case@Example.com",
        organisation=organisation,
    ).user
    assign_role(grantor, educator, "cohort_admin", cohort)
    admin = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(grantor, admin, "organisation_admin", organisation)

    document = _get_document(
        logged_in_client(admin), _settings_url(organisation, cohort)
    )

    assert "Mixed.Case@Example.com" in _staff_section(document).text_content()


@pytest.mark.django_db
def test_the_settings_tab_lists_a_person_added_from_the_cohort_page(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    admin = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(
        LearnerFactory(user__superuser=True).user,
        admin,
        "organisation_admin",
        organisation,
    )
    ada = UserFactory(first_name="Ada", last_name="Lovelace", email="ada@example.com")
    client = logged_in_client(admin)

    client.post(
        _settings_url(organisation, cohort)
        + "/__panels/staff/__actions/add_staff_member",
        {
            "email": "ada@example.com",
            "cohort": str(cohort.pk),
            f"cohort_role_{cohort.pk}": "cohort_viewer",
            "step": "save",
            f"reviewed_cohort_{cohort.pk}": "cohort_viewer",
        },
        HTTP_HX_REQUEST="true",
    )

    document = _get_document(client, _settings_url(organisation, cohort))
    assert ada.display_name in _staff_section(document).text_content()


@pytest.mark.django_db
def test_the_settings_tab_offers_add_staff_member_beside_its_staff_heading(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    LearnerFactory(organisation=organisation)
    cohort = cast(Cohort, CohortFactory(organisation=organisation))

    document = _get_document(staff_client, _settings_url(organisation, cohort))

    section = _staff_section(document)
    assert "No staff assigned to this cohort." in section.text_content()
    (trigger,) = section.cssselect("a[aria-haspopup='dialog'][hx-get]")
    assert trigger_url(trigger) == (
        _settings_url(organisation, cohort)
        + "/__panels/staff/__actions/add_staff_member"
    )
    assert "btn-sm" in trigger.get("class").split()
    footer_urls = {
        trigger_url(b)
        for b in document.cssselect("section[data-panel] footer button")
        if trigger_url(b)
    }
    assert not any(url.endswith("/__actions/add_staff_member") for url in footer_urls)


def _staff_on(
    organisation: Organisation, cohort: Cohort, role: str = "cohort_admin"
) -> User:
    holder = cast(
        User, LearnerFactory(user__staff=True, organisation=organisation).user
    )
    assign_role(LearnerFactory(user__superuser=True).user, holder, role, cohort)
    return holder


def _staff_triggers(section: lxml.html.HtmlElement) -> list[str]:
    return [
        trigger_url(button)
        for button in section.cssselect("a[aria-haspopup='dialog'][hx-get]")
    ]


@pytest.mark.django_db
def test_a_cohort_admin_sees_the_staff_section_alone_on_the_settings_tab(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    me = _staff_on(organisation, cohort)
    _staff_on(organisation, cohort, "cohort_viewer")

    document = _get_document(logged_in_client(me), _settings_url(organisation, cohort))

    page = _settings_url(organisation, cohort)
    assert f"{page}/__panels/staff/__actions/add_staff_member" in _staff_triggers(
        _staff_section(document)
    )
    assert "Deactivating stops" not in document.text_content()
    assert not document.cssselect("section[data-panel='status']")


@pytest.mark.django_db
def test_each_cohort_role_row_offers_edit_roles_and_remove_from_cohort_the_viewers_own_included(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    me = _staff_on(organisation, cohort)
    colleague = _staff_on(organisation, cohort, "cohort_viewer")

    document = _get_document(logged_in_client(me), _settings_url(organisation, cohort))

    actions = f"{_settings_url(organisation, cohort)}/__panels/staff/__actions"
    assert set(_staff_triggers(_staff_section(document))) == {
        f"{actions}/edit_cohort_roles?user={colleague.pk}",
        f"{actions}/remove_staff_from_cohort?user={colleague.pk}",
        f"{actions}/edit_cohort_roles?user={me.pk}",
        f"{actions}/remove_staff_from_cohort?user={me.pk}",
        f"{actions}/add_staff_member",
    }


@pytest.mark.django_db
def test_a_person_holding_both_cohort_roles_is_listed_once_as_cohort_admin(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    me = _staff_on(organisation, cohort)
    colleague = _staff_on(organisation, cohort, "cohort_viewer")
    assign_role(me, colleague, "cohort_admin", cohort)

    document = _get_document(logged_in_client(me), _settings_url(organisation, cohort))

    rows = [
        row
        for row in _staff_section(document).cssselect("li")
        if colleague.email in row.text_content()
    ]
    assert [
        ("Cohort admin" in row.text_content(), "Cohort viewer" in row.text_content())
        for row in rows
    ] == [(True, False)]


@pytest.mark.django_db
def test_a_person_with_a_cohort_role_and_an_organisation_role_reads_both_and_edits_the_cohort_one(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    """The row used to read only the cohort role and leave the organisation
    role off."""
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    me = _staff_on(organisation, cohort)
    colleague = _staff_on(organisation, cohort)
    assign_role(
        LearnerFactory(user__superuser=True).user,
        colleague,
        "mark_moderator",
        organisation,
    )

    document = _get_document(logged_in_client(me), _settings_url(organisation, cohort))

    (row,) = [
        li
        for li in _staff_section(document).cssselect("li")
        if colleague.email in li.text_content()
    ]
    assert "Cohort admin, Mark moderator" in " ".join(row.text_content().split())
    actions = f"{_settings_url(organisation, cohort)}/__panels/staff/__actions"
    assert set(_staff_triggers(row)) == {
        f"{actions}/edit_cohort_roles?user={colleague.pk}",
        f"{actions}/remove_staff_from_cohort?user={colleague.pk}",
    }


@pytest.mark.django_db
def test_an_organisation_role_row_shows_only_its_role_to_a_viewer_who_can_open_staff(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    admin = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(
        LearnerFactory(user__superuser=True).user,
        admin,
        "organisation_admin",
        organisation,
    )
    other = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(
        LearnerFactory(user__superuser=True).user,
        other,
        "organisation_admin",
        organisation,
    )

    document = _get_document(
        logged_in_client(admin), _settings_url(organisation, cohort)
    )

    section = _staff_section(document)
    (row,) = [
        li for li in section.cssselect("li") if other.display_name in li.text_content()
    ]
    assert "Organisation admin" in row.text_content()
    assert "whole organisation" not in row.text_content().lower()
    assert "Change it in Staff" not in row.text_content()
    assert not row.cssselect("button")
    assert not row.cssselect("a[href$='/staff']")


@pytest.mark.django_db
def test_an_organisation_role_row_shows_only_its_role_to_a_cohort_admin(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    admin = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(
        LearnerFactory(user__superuser=True).user,
        admin,
        "organisation_admin",
        organisation,
    )
    me = _staff_on(organisation, cohort)

    document = _get_document(logged_in_client(me), _settings_url(organisation, cohort))

    section = _staff_section(document)
    assert "Organisation admin" in section.text_content()
    assert "Set for the whole organisation." not in section.text_content()
    assert not section.cssselect("a[href$='/staff']")


@pytest.mark.django_db
def test_the_cohort_settings_panel_refreshes_on_member_changes(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))

    document = _get_document(staff_client, _settings_url(organisation, cohort))

    (card,) = document.cssselect("section[data-panel='staff']")
    assert "staffChanged from:body" in card.get("hx-trigger")


@pytest.mark.django_db
def test_cohort_course_completion_names_the_owner_of_a_shared_course_only(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    """The cohort's course completion rows named a shared course by its bare
    title."""
    organisation, own, shared = _shared_and_own_course_world()
    cohort = CohortFactory(organisation=organisation)
    CohortCourseRegistrationFactory(cohort=cohort, course=shared)
    CohortCourseRegistrationFactory(cohort=cohort, course=own)
    client = logged_in_client(organisation_admin_viewer(organisation))

    document = _get_document(
        client,
        _interface_url(organisation.slug, f"cohorts/{cohort.pk}/__tabs/overview"),
    )

    text = " ".join(document.text_content().split())
    assert text.count("Shared by Northwind Logistics") == 1
    assert "Shared by Northwind Logistics · 0 of 0 completed" in text


@pytest.mark.django_db
def test_cohort_course_completion_marks_a_retired_course(
    staff_client: Client,
) -> None:
    """The cohort overview's course completion listed a retired course with no
    Retired badge."""
    cohort = CohortFactory(organisation=OrganisationFactory())
    CohortCourseRegistrationFactory(
        cohort=cohort, course=retire(cast(Course, CourseFactory(title="Algebra")))
    )
    CohortCourseRegistrationFactory(cohort=cohort, course=CourseFactory(title="Botany"))

    document = _get_document(
        staff_client,
        _interface_url(
            cohort.organisation.slug, f"cohorts/{cohort.pk}/__tabs/overview"
        ),
    )

    badges = _completion_card(document).cssselect("[data-testid='retired-badge']")
    assert [badge.text_content().strip() for badge in badges] == ["Retired"]
