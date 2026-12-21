"""The learner page's data table panels: educator_interface/panels/learner/data_table_panels.py.

The Overview tab's Cohorts and Registrations cards, and the History tab with its
CSV export.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import lxml.html
import pytest

from django.test import Client
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.factories import AuditLogEntryFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.writer import (
    record_entry,
    subject_key,
)
from freedom_ls.content_engine.factories import (
    CourseFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.educator_interface.tests.helpers import (
    QUERY_BUDGET,
    _card_summary,
    _cohort_admin_with_history,
    _export_audit_csv,
    _history_entry,
    _history_export_url,
    _history_rows,
    _interface_url,
    _learner_page,
    _learner_reregister_url,
    _learner_unregister_url,
    _record_run,
    _row_details,
    _who_choice_labels,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import (
    move_between_cohorts,
    register_for_course,
    restart_course,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.panel_triggers import trigger_url
from freedom_ls.tests.retire import retire

if TYPE_CHECKING:
    pass


@pytest.mark.django_db
def test_the_learner_cohorts_card_shows_the_join_date(staff_client: Client):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    membership = CohortMembershipFactory(
        learner=learner, cohort=CohortFactory(organisation=organisation)
    )
    CohortMembership.objects.filter(pk=membership.pk).update(
        created_at=datetime(2024, 3, 5, tzinfo=UTC)
    )

    document = _learner_page(staff_client, learner, "overview")

    (table,) = document.cssselect("#cohorts-table")
    assert "5 Mar 2024, 00:00" in " ".join(table.text_content().split())


@pytest.mark.django_db
def test_the_registrations_card_names_an_individual_registration_individual(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Algebra")
    )

    document = _learner_page(staff_client, learner, "overview")

    (row,) = document.cssselect("[data-testid='registration-row']")
    assert "Individual" in row.text_content()


@pytest.mark.django_db
def test_the_registrations_card_names_the_cohort_of_a_cohort_registration(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    CohortMembershipFactory(learner=learner, cohort=cohort)
    CohortCourseRegistrationFactory(
        cohort=cohort, course=CourseFactory(title="Algebra")
    )

    document = _learner_page(staff_client, learner, "overview")

    (row,) = document.cssselect("[data-testid='registration-row']")
    assert "via Evening group" in row.text_content()


@pytest.mark.django_db
def test_a_registration_rows_button_sits_in_the_rows_item_footer(
    staff_client: Client,
):
    """The Deactivate button sat in the row's trailing slot beside the badge.

    It belongs in the row's item footer under the title, and the badge stays
    in the trailing slot, outside the footer.
    """
    learner = LearnerFactory(organisation=OrganisationFactory())
    LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Geometry")
    )

    document = _learner_page(staff_client, learner, "overview")

    (row,) = document.cssselect("[data-testid='registration-row']")
    (footer,) = row.cssselect("[data-item-footer]")
    assert "Deactivate" in footer.text_content()
    assert "Individual" not in footer.text_content()
    assert not row.cssselect("[data-testid='registration-action-slot']")


@pytest.mark.django_db
def test_a_registration_row_without_an_action_has_no_item_footer(
    staff_client: Client,
):
    """A cohort registration has no button, so its row renders no empty footer."""
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    cohort = CohortFactory(organisation=organisation)
    CohortMembershipFactory(learner=learner, cohort=cohort)
    CohortCourseRegistrationFactory(
        cohort=cohort, course=CourseFactory(title="Algebra")
    )

    document = _learner_page(staff_client, learner, "overview")

    (row,) = document.cssselect("[data-testid='registration-row']")
    assert not row.cssselect("[data-item-footer]")


@pytest.mark.django_db
def test_the_registrations_list_shows_no_list_markers(staff_client: Client):
    """The theme bullets and indents bare lists, so the card's rows sat 24px in."""
    learner = LearnerFactory(organisation=OrganisationFactory())
    LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Algebra")
    )

    document = _learner_page(staff_client, learner, "overview")

    (row,) = document.cssselect("[data-testid='registration-row']")
    assert "list-none" in row.getparent().get("class").split()


@pytest.mark.django_db
def test_the_registrations_card_shows_an_inactive_individual_registration_inactive(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Algebra"), is_active=False
    )

    document = _learner_page(staff_client, learner, "overview")

    (row,) = document.cssselect("[data-testid='registration-row']")
    assert "Inactive" in row.text_content()


@pytest.mark.django_db
def test_the_registrations_card_leaves_out_a_course_from_an_inactive_cohort(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    cohort = CohortFactory(organisation=organisation, is_active=False)
    CohortMembershipFactory(learner=learner, cohort=cohort)
    CohortCourseRegistrationFactory(
        cohort=cohort, course=CourseFactory(title="Algebra")
    )

    document = _learner_page(staff_client, learner, "overview")

    assert not document.cssselect("[data-testid='registration-row']")


@pytest.mark.django_db
def test_the_history_tab_renders_its_empty_state(staff_client: Client):
    learner = LearnerFactory(organisation=OrganisationFactory())

    response = staff_client.get(
        _interface_url(
            learner.organisation.slug, f"learners/{learner.pk}/__tabs/history"
        )
    )

    template_names = [t.name for t in response.templates]
    assert "panel_framework/partials/table_empty.html" in template_names


@pytest.mark.django_db
def test_the_history_tab_lists_entries_naming_the_learner_only(staff_client: Client):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    other = LearnerFactory(organisation=organisation)
    _history_entry(learner, actor_label="Ada Admin")
    _history_entry(other, actor_label="Someone Else")

    rows = _history_rows(_learner_page(staff_client, learner, "history"))

    assert [(row[1], row[2]) for row in rows] == [("Ada Admin", "Learner deactivated")]


@pytest.mark.django_db
def test_the_history_tab_lists_the_newest_entry_first(staff_client: Client):
    learner = LearnerFactory(organisation=OrganisationFactory())
    now = timezone.now()
    _history_entry(learner, reason="older", created_at=now - timedelta(hours=1))
    _history_entry(learner, reason="newer", created_at=now)

    document = _learner_page(staff_client, learner, "history")

    assert _row_details(document, "[data-tab-set]") == ["Reason newer", "Reason older"]


@pytest.mark.django_db
def test_the_history_tab_pages_stably_when_entries_share_a_timestamp(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    when = timezone.now()
    for number in range(26):
        _history_entry(learner, reason=f"entry {number}", created_at=when)

    first_document = _learner_page(staff_client, learner, "history")
    second_page = staff_client.get(
        _interface_url(
            learner.organisation.slug, f"learners/{learner.pk}/__tabs/history"
        ),
        {"history-page": 2},
    )
    second_document = lxml.html.fromstring(second_page.content.decode())

    first = _row_details(first_document, "[data-tab-set]")
    second = _row_details(second_document, "[data-tab-set]")
    assert (len(first), len(second), len(set(first + second))) == (25, 1, 26)


@pytest.mark.django_db
def test_the_history_tab_names_the_system_when_there_is_no_actor(staff_client: Client):
    learner = LearnerFactory(organisation=OrganisationFactory())
    _history_entry(learner, actor_label="")

    rows = _history_rows(_learner_page(staff_client, learner, "history"))

    assert rows[0][1] == "System"


@pytest.mark.django_db
def test_the_history_tab_escapes_user_derived_text(staff_client: Client):
    learner = LearnerFactory(organisation=OrganisationFactory())
    _history_entry(learner, actor_label="<b>actor</b>", reason="<b>why</b>")

    response = staff_client.get(
        _interface_url(
            learner.organisation.slug, f"learners/{learner.pk}/__tabs/history"
        )
    )

    content = response.content.decode()
    assert "&lt;b&gt;actor&lt;/b&gt;" in content
    assert "&lt;b&gt;why&lt;/b&gt;" in content
    assert "<b>actor</b>" not in content


@pytest.mark.django_db
def test_a_history_row_has_three_cells_and_a_toggle_with_the_reason_in_its_detail(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    _history_entry(learner, reason="Asked to leave")

    document = _learner_page(staff_client, learner, "history")

    (row,) = document.cssselect("[data-tab-set] tbody tr:not([data-row-detail])")
    (detail,) = document.cssselect("[data-tab-set] tbody tr[data-row-detail]")
    toggle = row.cssselect("td button[aria-expanded]")
    cells = [cell.text_content().strip() for cell in row.cssselect("td")]
    assert (
        len(cells),
        cells[3],
        len(toggle),
        toggle[0].get("aria-controls"),
        detail.get("id"),
        "Asked to leave" in detail.text_content(),
        "Asked to leave" in row.text_content(),
    ) == (
        4,
        "Learner deactivated",
        1,
        detail.get("id"),
        detail.get("id"),
        True,
        False,
    )


@pytest.mark.django_db
def test_an_entry_with_no_description_reason_or_run_entries_has_no_toggle(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    _history_entry(learner, reason="")

    document = _learner_page(staff_client, learner, "history")

    assert (
        document.cssselect("[data-tab-set] tbody button[aria-expanded]"),
        document.cssselect("[data-tab-set] tbody tr[data-row-detail]"),
    ) == ([], [])


@pytest.mark.django_db
def test_the_when_cell_has_an_iso_datetime_and_reads_as_one_run_of_date_then_time(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    _history_entry(learner, created_at=datetime(2026, 3, 4, 10, 14, tzinfo=UTC))

    document = _learner_page(staff_client, learner, "history")

    (time_element,) = document.cssselect("[data-tab-set] tbody time")
    stamp = datetime.fromisoformat(time_element.get("datetime"))
    assert (
        stamp.utcoffset() is not None,
        stamp == datetime(2026, 3, 4, 10, 14, tzinfo=UTC),
        " ".join(time_element.text_content().split()).startswith("4 Mar 2026, "),
        # The date and the time share a colour.
        time_element.cssselect(".text-muted"),
    ) == (True, True, True, [])


@pytest.mark.django_db
def test_the_history_tab_shows_the_code_of_a_deactivated_action(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    AuditLogEntryFactory(
        target=learner, organisation=learner.organisation, action="widget.exploded"
    )

    rows = _history_rows(_learner_page(staff_client, learner, "history"))

    assert rows[0][2] == "widget.exploded"


def _cohort_educator(organisation: Organisation, role: str, cohort: Cohort) -> User:
    """A staff user holding `role` on `cohort` alone."""
    grantor = LearnerFactory(user__superuser=True).user
    educator = cast(
        User, LearnerFactory(user__staff=True, organisation=organisation).user
    )
    assign_role(grantor, educator, role, cohort)
    return educator


def _scoped_entry(learner: Learner, reason: str, *cohorts: Cohort) -> AuditLogEntry:
    """A History entry about `learner` that also names each of `cohorts`."""
    return _history_entry(
        learner,
        reason=reason,
        subjects=[subject_key(learner), *(subject_key(c) for c in cohorts)],
    )


def _history_reasons(client: Client, learner: Learner) -> set[str]:
    _header, rows, _disposition = _export_audit_csv(
        client, _history_export_url(learner)
    )
    return {row[7] for row in rows}


def _history_status(client: Client, learner: Learner) -> int:
    return client.get(_history_export_url(learner)).status_code


def _links_history_tab(client: Client, learner: Learner) -> bool:
    document = _learner_page(client, learner)
    (nav,) = document.cssselect("nav[aria-label='Learner sections']")
    return "history" in [a.get("href").rsplit("/", 1)[-1] for a in nav.cssselect("a")]


@pytest.mark.django_db
def test_a_cohort_admin_of_the_learners_cohort_gets_the_history_tab(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    client = logged_in_client(_cohort_educator(organisation, "cohort_admin", cohort))

    assert (_links_history_tab(client, learner), _history_status(client, learner)) == (
        True,
        200,
    )


@pytest.mark.django_db
def test_a_cohort_admin_sees_an_entry_naming_their_cohort_and_another(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    other = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    _scoped_entry(learner, "move out", cohort, other)
    _scoped_entry(learner, "no cohort")
    client = logged_in_client(_cohort_educator(organisation, "cohort_admin", cohort))

    assert _history_reasons(client, learner) == {"move out"}


@pytest.mark.django_db
def test_a_cohort_admin_sees_a_move_out_of_their_cohort_after_the_learner_left_it(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    still_in = cast(Cohort, CohortFactory(organisation=organisation))
    other = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    CohortMembershipFactory(cohort=still_in, learner=learner)
    move_between_cohorts(learner, cohort, other, reason="moved on")
    admin = _cohort_educator(organisation, "cohort_admin", cohort)
    assign_role(
        LearnerFactory(user__superuser=True).user, admin, "cohort_admin", still_in
    )

    assert "moved on" in _history_reasons(logged_in_client(admin), learner)


@pytest.mark.django_db
def test_a_cohort_admin_does_not_see_a_move_between_cohorts_they_do_not_administer(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    first = cast(Cohort, CohortFactory(organisation=organisation))
    second = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    CohortMembershipFactory(cohort=first, learner=learner)
    move_between_cohorts(learner, first, second, reason="elsewhere")
    _scoped_entry(learner, "mine", cohort)
    client = logged_in_client(_cohort_educator(organisation, "cohort_admin", cohort))

    assert _history_reasons(client, learner) == {"mine"}


@pytest.mark.django_db
def test_a_cohort_admin_gets_a_404_once_the_learner_left_every_cohort_they_administer(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    membership = CohortMembershipFactory(cohort=cohort, learner=learner)
    _scoped_entry(learner, "left", cohort)
    educator = _cohort_educator(organisation, "cohort_admin", cohort)
    membership.delete()

    assert _history_status(logged_in_client(educator), learner) == 404


@pytest.mark.django_db
def test_a_learner_in_two_cohorts_shows_a_cohort_admin_only_their_own_cohorts_entries(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    other = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    CohortMembershipFactory(cohort=other, learner=learner)
    _scoped_entry(learner, "in cohort", cohort)
    _scoped_entry(learner, "in other", other)
    client = logged_in_client(_cohort_educator(organisation, "cohort_admin", cohort))

    assert _history_reasons(client, learner) == {"in cohort"}


@pytest.mark.django_db
def test_a_cohort_admin_does_not_see_an_entry_naming_no_cohort_of_theirs(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    _history_entry(learner, reason="attempts")
    client = logged_in_client(_cohort_educator(organisation, "cohort_admin", cohort))

    assert _history_reasons(client, learner) == set()


@pytest.mark.django_db
def test_a_cohort_admin_reads_only_the_filtered_entries_in_the_history_table(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    _scoped_entry(learner, "kept", cohort)
    _scoped_entry(learner, "dropped")
    client = logged_in_client(_cohort_educator(organisation, "cohort_admin", cohort))

    details = _row_details(_learner_page(client, learner, "history"), "[data-tab-set]")

    assert [("kept" in d, "dropped" in d) for d in details] == [(True, False)]


@pytest.mark.django_db
def test_a_cohort_admins_who_filter_names_only_the_actors_of_entries_they_read(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    other = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    CohortMembershipFactory(cohort=other, learner=learner)
    seen = UserFactory(first_name="Seen", last_name="Actor")
    unseen = UserFactory(first_name="Unseen", last_name="Actor")
    _history_entry(
        learner, actor=seen, subjects=[subject_key(learner), subject_key(cohort)]
    )
    _history_entry(
        learner, actor=unseen, subjects=[subject_key(learner), subject_key(other)]
    )
    client = logged_in_client(_cohort_educator(organisation, "cohort_admin", cohort))

    labels = _who_choice_labels(_learner_page(client, learner, "history"))

    assert ("seen actor" in labels, "unseen actor" in labels) == (True, False)


@pytest.mark.django_db
def test_a_cohort_admin_of_an_unrelated_cohort_gets_no_history_tab_and_a_404(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    unrelated = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    client = logged_in_client(_cohort_educator(organisation, "cohort_admin", unrelated))

    assert _history_status(client, learner) == 404


@pytest.mark.django_db
def test_a_cohort_viewer_of_the_learners_cohort_gets_no_history_tab_and_a_404(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    client = logged_in_client(_cohort_educator(organisation, "cohort_viewer", cohort))

    assert (_links_history_tab(client, learner), _history_status(client, learner)) == (
        False,
        404,
    )


@pytest.mark.django_db
def test_an_organisation_admin_sees_every_entry_about_the_learner(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    _scoped_entry(learner, "in cohort", cohort)
    _scoped_entry(learner, "no cohort")
    admin = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(
        LearnerFactory(user__superuser=True).user,
        admin,
        "organisation_admin",
        organisation,
    )

    assert _history_reasons(logged_in_client(admin), learner) == {
        "in cohort",
        "no cohort",
    }


@pytest.mark.django_db
def test_an_admin_of_another_organisation_gets_a_404_on_the_history_tab(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    other_organisation = OrganisationFactory()
    grantor = LearnerFactory(user__superuser=True).user
    admin = LearnerFactory(user__staff=True, organisation=other_organisation).user
    assign_role(grantor, admin, "organisation_admin", other_organisation)

    response = logged_in_client(admin).get(
        _interface_url(organisation.slug, f"learners/{learner.pk}/__tabs/history")
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_the_history_tab_renders_within_a_query_budget(
    staff_client: Client, django_assert_max_num_queries
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    for number in range(25):
        _history_entry(learner, reason=f"entry {number}")
    url = _interface_url(
        learner.organisation.slug, f"learners/{learner.pk}/__tabs/history"
    )

    with django_assert_max_num_queries(QUERY_BUDGET):
        staff_client.get(url)


@pytest.mark.django_db
def test_the_learner_history_export_holds_every_entry_naming_the_learner(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    other = LearnerFactory(organisation=organisation)
    for number in range(30):
        _history_entry(learner, reason=f"reason {number}")
    _history_entry(other, reason="not ours")

    header, rows, _disposition = _export_audit_csv(
        staff_client, _history_export_url(learner)
    )

    assert header == [
        "When",
        "Who",
        "Actor email",
        "What",
        "Action",
        "Target",
        "Description",
        "Reason",
        "Run ID",
    ]
    assert (len(rows), "not ours" in {row[7] for row in rows}) == (30, False)


@pytest.mark.django_db
def test_the_learner_history_export_is_named_for_the_learner(staff_client: Client):
    learner = LearnerFactory(
        organisation=OrganisationFactory(),
        user__first_name="Ada",
        user__last_name="Able",
    )
    _history_entry(learner)

    _header, _rows, disposition = _export_audit_csv(
        staff_client, _history_export_url(learner)
    )

    assert disposition == (
        f'attachment; filename="history-ada-able-{timezone.localdate():%Y-%m-%d}.csv"'
    )


@pytest.mark.django_db
@pytest.mark.parametrize("role", ["cohort_viewer"])
def test_a_cohort_role_gets_a_404_on_the_learner_history_export(
    mock_site_context, logged_in_client, role: str
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    grantor = LearnerFactory(user__superuser=True).user
    educator = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(grantor, educator, role, cohort)

    response = logged_in_client(educator).get(
        _history_export_url(learner), {"history-export": "csv"}
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_the_learner_history_export_neutralises_a_formula_and_keeps_unicode(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    _history_entry(learner, reason="=1+1", target_label="Zoë Ångström")

    _header, (row,), _disposition = _export_audit_csv(
        staff_client, _history_export_url(learner)
    )

    assert (row[7], row[5]) == ("'=1+1", "Zoë Ångström")


@pytest.mark.django_db
def test_the_learner_history_export_leaves_actor_email_empty_for_a_system_entry(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    _history_entry(learner, actor=None, actor_label="")

    _header, (row,), _disposition = _export_audit_csv(
        staff_client, _history_export_url(learner)
    )

    assert (row[1], row[2]) == ("System", "")


@pytest.mark.django_db
def test_the_learner_history_export_leaves_actor_email_empty_for_a_deleted_actor(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    actor = UserFactory(email="gone@example.com")
    _history_entry(learner, actor=actor, actor_label="Gone Person")
    actor.delete()

    _header, (row,), _disposition = _export_audit_csv(
        staff_client, _history_export_url(learner)
    )

    assert (row[1], row[2]) == ("Gone Person", "")


@pytest.mark.django_db
def test_the_learner_history_toolbar_offers_the_csv_export(staff_client: Client):
    learner = LearnerFactory(organisation=OrganisationFactory())
    _history_entry(learner)

    document = _learner_page(staff_client, learner, "history")

    links = [
        a for a in document.cssselect("a") if a.text_content().strip() == "Export CSV"
    ]
    assert links
    assert all("history-export=csv" in a.get("href") for a in links)


@pytest.mark.django_db
def test_the_learner_history_export_records_one_entry_for_the_organisation(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(
        organisation=organisation, user__first_name="Ada", user__last_name="Able"
    )
    for _ in range(3):
        _history_entry(learner)

    _export_audit_csv(staff_client, _history_export_url(learner))

    entry = AuditLogEntry.objects.get(action="audit_log.exported")
    assert (
        entry.actor_id,
        entry.target_object_id,
        entry.details,
    ) == (
        User.objects.get(is_superuser=True).pk,
        str(organisation.pk),
        {"scope": "learner", "scope_label": "Ada Able", "count": 3, "filters": ""},
    )


@pytest.mark.django_db
def test_the_learner_history_export_omits_its_own_entry_and_a_second_export_adds_another(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    _history_entry(learner)
    url = _history_export_url(learner)

    _header, first_rows, _disposition = _export_audit_csv(staff_client, url)
    _header, second_rows, _disposition = _export_audit_csv(staff_client, url)

    assert (
        len(first_rows),
        len(second_rows),
        AuditLogEntry.objects.filter(action="audit_log.exported").count(),
    ) == (1, 1, 2)


@pytest.mark.django_db
def test_a_cohort_rows_remove_and_move_triggers_name_the_cohort(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    CohortMembershipFactory(learner=learner, cohort=cohort)

    document = _learner_page(staff_client, learner, "overview")

    labels = {
        button.get("aria-label")
        for button in document.cssselect("a[aria-haspopup='dialog'][hx-get]")
        if f"?cohort={cohort.pk}" in trigger_url(button)
    }
    assert labels == {"Remove from Evening group", "Move from Evening group"}


@pytest.mark.django_db
def test_a_move_shows_on_the_learner_history_tab_as_from_a_to_b(staff_client: Client):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    source = CohortFactory(organisation=organisation, name="Alpha")
    destination = CohortFactory(organisation=organisation, name="Beta")
    CohortMembershipFactory(learner=learner, cohort=source)
    move_between_cohorts(learner, source, destination, actor=UserFactory())

    rows = _history_rows(_learner_page(staff_client, learner, "history"))

    assert [row[2] for row in rows] == [
        "Learner moved between cohorts From Alpha to Beta"
    ]


@pytest.mark.django_db
def test_the_learner_history_card_shows_the_label_then_labelled_when_and_who(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    AuditLogEntryFactory(
        target=learner,
        organisation=learner.organisation,
        action="learner.deactivated",
        actor_label="Ada Admin",
        target_label="Lee Learner",
        reason="Asked to leave",
    )

    document = _learner_page(staff_client, learner, "history")

    (card,) = document.cssselect("[data-tab-set] ul > li")
    assert _card_summary(card) == (
        "Learner deactivated",
        ["When", "Who"],
        ["Ada Admin"],
        True,
    )


@pytest.mark.django_db
def test_a_learner_registration_shows_on_the_learner_history_tab(staff_client: Client):
    learner = LearnerFactory(organisation=OrganisationFactory())
    register_for_course(learner, CourseFactory(title="Algebra"))

    rows = _history_rows(_learner_page(staff_client, learner, "history"))

    assert [row[2] for row in rows] == ["Learner registered for course Algebra"]


@pytest.mark.django_db
def test_a_bulk_runs_entry_shows_on_the_learners_history_tab(staff_client: Client):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    _record_run(organisation, [learner], uuid4())

    rows = _history_rows(_learner_page(staff_client, learner, "history"))

    assert [row[2] for row in rows] == ["Learner deactivated"]


@pytest.mark.django_db
def test_the_history_tab_names_a_nameless_actor_by_their_email(staff_client: Client):
    learner = LearnerFactory(organisation=OrganisationFactory())
    actor = UserFactory(first_name="", last_name="", email="nameless@example.com")
    record_entry(
        action="learner.deactivated",
        actor=actor,
        target=learner,
        target_label=learner.user.display_name,
        organisation=learner.organisation,
    )

    document = _learner_page(staff_client, learner, "history")

    # The name beside the avatar; the avatar's initial is aria-hidden.
    names = [
        span.text_content().strip()
        for span in document.cssselect(
            "[data-tab-set] tbody tr:not([data-row-detail]) span.truncate"
        )
    ]
    assert names == ["nameless@example.com"]


@pytest.mark.django_db
@pytest.mark.usefixtures("mock_site_context")
def test_a_learners_history_tab_shows_the_actors_picture(
    staff_client: Client,
) -> None:
    actor = cast(User, UserFactory(with_profile_picture=True))
    learner = LearnerFactory()
    _history_entry(learner, actor=actor, actor_label=actor.display_name)

    document = _learner_page(staff_client, learner, "history")

    sources = [
        image.get("src") for image in document.cssselect("img[data-profile-picture]")
    ]
    assert actor.profile_picture_url in sources


@pytest.mark.django_db
def test_the_registrations_card_marks_a_retired_course_with_a_retired_badge(
    staff_client: Client,
) -> None:
    learner = LearnerFactory(organisation=OrganisationFactory())
    LearnerCourseRegistrationFactory(
        learner=learner, course=retire(cast(Course, CourseFactory(title="Algebra")))
    )

    document = _learner_page(staff_client, learner, "overview")

    (row,) = document.cssselect("[data-testid='registration-row']")
    (badge,) = row.cssselect("[data-testid='retired-badge']")
    assert badge.text_content().strip() == "Retired"


@pytest.mark.django_db
def test_the_registrations_card_marks_a_live_course_with_no_retired_badge(
    staff_client: Client,
) -> None:
    learner = LearnerFactory(organisation=OrganisationFactory())
    LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Algebra")
    )

    document = _learner_page(staff_client, learner, "overview")

    assert document.cssselect("[data-testid='retired-badge']") == []


def _restarted_individual_learner() -> tuple[Learner, LearnerCourseRegistration]:
    """A learner whose individual registration was superseded by a restart."""
    learner = cast(Learner, LearnerFactory(organisation=OrganisationFactory()))
    course = CourseFactory(title="Algebra")
    earlier = cast(
        LearnerCourseRegistration,
        LearnerCourseRegistrationFactory(learner=learner, course=course),
    )
    restart_course(learner, course, actor=UserFactory(), reason="Fresh start")
    return learner, earlier


def _restarted_cohort_learner() -> Learner:
    """A cohort learner whose cohort registration a restart closed."""
    organisation = OrganisationFactory()
    learner = cast(Learner, LearnerFactory(organisation=organisation))
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    CohortMembershipFactory(learner=learner, cohort=cohort)
    course = CourseFactory(title="Algebra")
    CohortCourseRegistrationFactory(cohort=cohort, course=course)
    restart_course(learner, course, actor=UserFactory(), reason="Fresh start")
    return learner


@pytest.mark.django_db
def test_the_registrations_card_marks_a_superseded_individual_row_an_earlier_run_without_actions(
    staff_client: Client,
) -> None:
    learner, earlier = _restarted_individual_learner()

    document = _learner_page(staff_client, learner, "overview")

    rows = document.cssselect("[data-testid='registration-row']")
    marked = [row for row in rows if "Earlier run" in row.text_content()]
    (earlier_row,) = marked
    assert "Active" not in earlier_row.text_content()
    assert not earlier_row.cssselect("[data-item-footer]")
    assert str(earlier.pk) not in lxml.html.tostring(earlier_row, encoding="unicode")


@pytest.mark.django_db
def test_the_registrations_card_marks_a_closed_cohort_row_an_earlier_run_without_actions(
    staff_client: Client,
) -> None:
    learner = _restarted_cohort_learner()

    document = _learner_page(staff_client, learner, "overview")

    rows = document.cssselect("[data-testid='registration-row']")
    (earlier_row,) = [row for row in rows if "via Evening group" in row.text_content()]
    assert "Earlier run" in earlier_row.text_content()
    assert not earlier_row.cssselect("[data-item-footer]")


@pytest.mark.django_db
def test_the_registrations_card_shows_a_restart_registration_as_staff_restart_with_actions(
    staff_client: Client,
) -> None:
    learner, _earlier = _restarted_individual_learner()

    document = _learner_page(staff_client, learner, "overview")

    rows = document.cssselect("[data-testid='registration-row']")
    (current_row,) = [row for row in rows if "Earlier run" not in row.text_content()]
    text = " ".join(current_row.text_content().split())
    assert "Individual" in text
    assert "Started: Staff restart" in text
    assert "Active" in text
    assert "Deactivate" in current_row.cssselect("[data-item-footer]")[0].text_content()


@pytest.mark.django_db
def test_the_registrations_card_shows_an_ordinary_registration_without_a_start_label(
    staff_client: Client,
) -> None:
    learner = LearnerFactory(organisation=OrganisationFactory())
    LearnerCourseRegistrationFactory(learner=learner, course=CourseFactory())

    document = _learner_page(staff_client, learner, "overview")

    (row,) = document.cssselect("[data-testid='registration-row']")
    assert "Started:" not in row.text_content()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "dialog_url", [_learner_unregister_url, _learner_reregister_url]
)
def test_the_registration_dialogs_answer_404_for_a_superseded_row(
    staff_client: Client, dialog_url: Callable[[Organisation, Learner], str]
) -> None:
    learner, earlier = _restarted_individual_learner()

    response = staff_client.get(
        dialog_url(learner.organisation, learner) + f"?registration={earlier.pk}",
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


SCOPE_LINE = "Showing entries about the cohorts you administer."


def _history_tab_html(client: Client, learner: Learner) -> str:
    return client.get(_history_export_url(learner)).content.decode()


@pytest.mark.django_db
def test_a_cohort_admins_history_tab_shows_the_scope_line(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    _scoped_entry(learner, "mine", cohort)
    client = logged_in_client(_cohort_educator(organisation, "cohort_admin", cohort))

    assert SCOPE_LINE in _history_tab_html(client, learner)


@pytest.mark.django_db
def test_an_organisation_admins_history_tab_shows_no_scope_line(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    _history_entry(learner)

    assert SCOPE_LINE not in _history_tab_html(staff_client, learner)


@pytest.mark.django_db
def test_a_cohort_admin_with_no_matching_entries_sees_the_empty_message_and_the_line(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    _scoped_entry(learner, "no cohort")
    client = logged_in_client(_cohort_educator(organisation, "cohort_admin", cohort))

    html = _history_tab_html(client, learner)

    assert (SCOPE_LINE in html, "No history for this learner yet" in html) == (
        True,
        True,
    )


@pytest.mark.django_db
def test_the_history_scope_line_pads_like_the_card_header(
    mock_site_context, logged_in_client
):
    """The scope line sat 8px left of the card heading at desktop width: it
    padded with px-4 alone while the card header widens to sm:px-6."""
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    _scoped_entry(learner, "mine", cohort)
    client = logged_in_client(_cohort_educator(organisation, "cohort_admin", cohort))

    tree = lxml.html.fromstring(_history_tab_html(client, learner))
    (line,) = tree.cssselect('[data-testid="history-scope-line"]')
    header = tree.cssselect("[data-panel] header")[0]

    def padding(element: lxml.html.HtmlElement) -> set[str]:
        return {c for c in element.get("class", "").split() if "px-" in c}

    assert padding(line) == padding(header)


#: Ceiling for a cohort admin's learner Courses tab. A grants load per can()
#: call, in place of one per read request, costs 64. It includes the deadline summary
#: reads and the two reads for the learner's inactive registrations.
COHORT_ADMIN_COURSES_TAB_BUDGET = 49


@pytest.mark.django_db
def test_a_cohort_admins_learner_courses_tab_stays_within_budget(
    mock_site_context, logged_in_client, django_assert_max_num_queries
) -> None:
    client, organisation, _cohort, learner = _cohort_admin_with_history(
        logged_in_client
    )
    url = _interface_url(organisation.slug, f"learners/{learner.pk}/__tabs/courses")
    client.get(url)

    with django_assert_max_num_queries(COHORT_ADMIN_COURSES_TAB_BUDGET):
        response = client.get(url)

    assert response.status_code == 200


def _footer_labels(row: lxml.html.HtmlElement) -> list[str]:
    return [
        " ".join(str(button.text_content()).split())
        for button in row.cssselect("[data-item-footer] a, [data-item-footer] button")
    ]


@pytest.mark.django_db
def test_the_current_run_row_shows_extend_and_pause_then_resume_once_paused(
    staff_client: Client,
) -> None:
    learner = LearnerFactory(organisation=OrganisationFactory())
    record = CourseProgressFactory(learner=learner, course=CourseFactory())

    (row,) = _learner_page(staff_client, learner, "overview").cssselect(
        "[data-testid='registration-row']"
    )
    assert "Extend deadline" in _footer_labels(row)
    assert "Pause course" in _footer_labels(row)
    assert "Resume course" not in _footer_labels(row)

    CoursePauseFactory(course_progress=record)

    (row,) = _learner_page(staff_client, learner, "overview").cssselect(
        "[data-testid='registration-row']"
    )
    assert "Extend deadline" in _footer_labels(row)
    assert "Resume course" in _footer_labels(row)
    assert "Pause course" not in _footer_labels(row)


@pytest.mark.django_db
def test_an_earlier_run_row_shows_no_deadline_actions(staff_client: Client) -> None:
    learner, _earlier = _restarted_individual_learner()
    CourseProgressFactory(
        learner=learner,
        course=LearnerCourseRegistration.objects.get(
            learner=learner, superseded_at__isnull=False
        ).course,
        learner_registration=LearnerCourseRegistration.objects.get(
            learner=learner, superseded_at__isnull=False
        ),
    )

    rows = _learner_page(staff_client, learner, "overview").cssselect(
        "[data-testid='registration-row']"
    )
    (earlier_row,) = [row for row in rows if "Earlier run" in row.text_content()]
    assert not earlier_row.cssselect("[data-item-footer]")


@pytest.mark.django_db
def test_a_row_without_a_record_shows_no_deadline_actions(
    staff_client: Client,
) -> None:
    learner = LearnerFactory(organisation=OrganisationFactory())
    record = CourseProgressFactory(learner=learner, course=CourseFactory())
    CourseProgress.objects.filter(pk=record.pk).delete()

    (row,) = _learner_page(staff_client, learner, "overview").cssselect(
        "[data-testid='registration-row']"
    )
    assert "Extend deadline" not in _footer_labels(row)
    assert "Pause course" not in _footer_labels(row)


@pytest.mark.django_db
def test_a_completed_course_row_shows_no_deadline_actions(
    staff_client: Client,
) -> None:
    learner = LearnerFactory(organisation=OrganisationFactory())
    CourseProgressFactory(
        learner=learner, course=CourseFactory(), completed_time=timezone.now()
    )

    (row,) = _learner_page(staff_client, learner, "overview").cssselect(
        "[data-testid='registration-row']"
    )
    assert "Extend deadline" not in _footer_labels(row)


@pytest.mark.django_db
def test_the_history_tab_and_export_name_a_live_actor_by_their_current_name(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    actor = cast(User, UserFactory(first_name="", last_name=""))
    _history_entry(learner, actor=actor, actor_label=actor.display_name)
    actor.first_name = "Grace"
    actor.last_name = "Hopper"
    actor.save()

    rows = _history_rows(_learner_page(staff_client, learner, "history"))
    _header, (export_row,), _disposition = _export_audit_csv(
        staff_client, _history_export_url(learner)
    )

    assert ("Grace Hopper" in rows[0][1], export_row[1]) == (True, "Grace Hopper")
