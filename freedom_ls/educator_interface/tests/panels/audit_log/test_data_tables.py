"""The audit log tables: filter parameters and the page they render."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import uuid4

import lxml.html
import pytest
import time_machine
from pytest_django.fixtures import DjangoAssertNumQueries
from pytest_mock import MockerFixture

from django.contrib import admin
from django.contrib.sites.models import Site
from django.db import connection
from django.http import QueryDict
from django.test import Client, RequestFactory
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.actions import audit_actions, audit_actions_by_group
from freedom_ls.audit_log.factories import AuditLogEntryFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.writer import (
    record_entry,
    record_run_summary,
    subject_key,
)
from freedom_ls.base.viewer_zone import VIEWER_ZONE_COOKIE
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.educator_interface.panels.audit_log.data_tables import (
    AuditLogEntryTable,
)
from freedom_ls.educator_interface.panels.audit_log.targets import (
    DELETED_PERSON_NAMES,
    TARGET_CONNECTOR,
)
from freedom_ls.educator_interface.tests.helpers import (
    QUERY_BUDGET,
    _audit_log_document,
    _audit_log_rows,
    _audit_log_url,
    _export_audit_csv,
    _get_document,
    _history_entry,
    _history_export_url,
    _history_rows,
    _interface_url,
    _learner_page,
    _msg_educator,
    _open_conversation,
    _oversight_scene,
    _record_run,
    _row_details,
    _visible_text,
    audit_viewer_without_learner_reach,
    get_interface_page,
    messages_section,
    organisation_admin_viewer,
    page_after_adding_rows,
    profile_picture_sources,
)
from freedom_ls.learner_management.capabilities import record_question_view
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
    StaffMemberFactory,
)
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_progress.extra_attempts import (
    give_extra_attempts,
    revoke_extra_attempts,
)
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.force_delete import force_delete_users
from freedom_ls.learner_progress.mark_moderation import moderate_mark
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.learner_progress.tests.quiz_fixtures import ScoredQuiz, SitQuiz
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.reports.tests.helpers import form_progress, quiz_form
from freedom_ls.role_based_permissions.utils import (
    assign_object_role,
    delete_role_rows_for,
)
from freedom_ls.site_aware_models.models import SiteTimeZoneConfig

pytestmark = pytest.mark.usefixtures("_site_context")


@pytest.mark.django_db
def test_the_audit_log_filters_on_the_when_parameter(audit_request):
    request, organisation = audit_request
    recent = AuditLogEntryFactory(target=organisation)
    with time_machine.travel(datetime.now(UTC) - timedelta(days=30), tick=False):
        AuditLogEntryFactory(target=organisation)
    request.GET = QueryDict("audit-when=7d")

    query = AuditLogEntryTable.parse_query(request, "audit")
    rows = AuditLogEntryTable.filter_queryset(
        request,
        AuditLogEntry.objects.filter(organisation=organisation),
        query,
    )

    assert list(rows) == [recent]


def _audit_row_cells(
    document: lxml.html.HtmlElement, target_label: str
) -> dict[str, lxml.html.HtmlElement]:
    """The Who and Target cells of the Audit log row whose Target starts with
    `target_label` (a label followed by a person) or ends with it (a person's
    chip, whose initials come first)."""
    for row in document.cssselect("tbody tr:not([data-row-detail])"):
        cells = row.cssselect("td")
        text = _visible_text(cells[4])
        if text.startswith(target_label) or text.endswith(target_label):
            return {"who": cells[2], "target": cells[4]}
    raise AssertionError(f"no Audit log row targets {target_label!r}")


def _avatar_slot(cell: lxml.html.HtmlElement) -> str | None:
    """The `panel-avatar-N` class of the initials circle in `cell`, if it has one."""
    for element in cell.iter():
        for name in (element.get("class") or "").split():
            if name.startswith("panel-avatar-"):
                return name
    return None


def _add_audit_entries_with_pictures(organisation: Organisation, count: int) -> None:
    for _ in range(count):
        actor = cast(User, UserFactory(with_profile_picture=True))
        target = cast(User, UserFactory(with_profile_picture=True))
        AuditLogEntryFactory(
            organisation=organisation,
            actor=actor,
            actor_label=actor.display_name,
            target=target,
            target_label=target.display_name,
        )


@pytest.mark.django_db
def test_the_audit_log_shows_when_as_day_month_year_and_24_hour_time(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(
        target=organisation, created_at=datetime(2026, 11, 3, 7, 37, tzinfo=UTC)
    )

    rows = _audit_log_rows(_get_document(staff_client, _audit_log_url(organisation)))

    assert " ".join(rows[0][0].split()) == "3 Nov 2026, 07:37 UTC"


@pytest.mark.django_db
def test_the_audit_log_lists_only_the_request_organisations_entries(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    other = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, target_label="Ours", actor_label="Ada")
    AuditLogEntryFactory(target=other, target_label="Theirs", actor_label="Bob")

    rows = _audit_log_rows(_get_document(staff_client, _audit_log_url(organisation)))

    assert [row[3] for row in rows] == ["Ours"]


@pytest.mark.django_db
def test_a_site_admin_sees_each_organisations_own_entries(staff_client: Client):
    first = OrganisationFactory()
    second = OrganisationFactory()
    AuditLogEntryFactory(target=first, target_label="First entry")
    AuditLogEntryFactory(target=second, target_label="Second entry")

    first_rows = _audit_log_rows(_get_document(staff_client, _audit_log_url(first)))
    second_rows = _audit_log_rows(_get_document(staff_client, _audit_log_url(second)))

    assert ([r[3] for r in first_rows], [r[3] for r in second_rows]) == (
        ["First entry"],
        ["Second entry"],
    )


@pytest.mark.django_db
def test_the_audit_log_target_column_reads_the_target_label(staff_client: Client):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(
        target=organisation,
        target_label="Spring cohort",
        actor_label="Ada Admin",
        reason="because",
    )

    document = _get_document(staff_client, _audit_log_url(organisation))

    (row,) = _audit_log_rows(document)
    assert row[1:4] == [
        "Ada Admin",
        audit_actions()["cohort.created"].label,
        "Spring cohort",
    ]
    (detail,) = _row_details(document, "body")
    assert detail.endswith("because")


@pytest.mark.django_db
def test_the_audit_row_toggle_is_named_by_the_label_not_the_action_code(
    staff_client: Client,
):
    """The row-detail toggle used to be named after the raw action code."""
    organisation = OrganisationFactory()
    AuditLogEntryFactory(
        target=organisation,
        target_label="Spring cohort",
        reason="because",
    )

    document = _get_document(staff_client, _audit_log_url(organisation))

    (toggle,) = document.cssselect("tbody button[aria-label^='More about']")
    assert toggle.get("aria-label") == "More about Cohort created: Spring cohort"


@pytest.mark.django_db
def test_the_audit_log_renders_its_empty_state(staff_client: Client):
    organisation = OrganisationFactory()

    response = staff_client.get(_audit_log_url(organisation))

    template_names = [t.name for t in response.templates]
    assert "panel_framework/partials/table_empty.html" in template_names


@pytest.mark.django_db
def test_the_audit_log_escapes_a_target_label_in_the_table_and_the_card(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, target_label="<b>bold</b>")

    html = staff_client.get(_audit_log_url(organisation)).content.decode()

    assert "&lt;b&gt;bold&lt;/b&gt;" in html
    assert "<b>bold</b>" not in html
    assert html.count("&lt;b&gt;bold&lt;/b&gt;") >= 2


@pytest.mark.django_db
def test_the_audit_log_filters_narrow_by_who_what_and_when(staff_client: Client):
    organisation = OrganisationFactory()
    ada = UserFactory(first_name="Ada", last_name="Admin")
    AuditLogEntryFactory(
        target=organisation, actor=ada, action="cohort.created", target_label="Match"
    )
    AuditLogEntryFactory(
        target=organisation,
        actor=ada,
        action="role.assigned",
        target_label="Wrong action",
    )
    AuditLogEntryFactory(
        target=organisation,
        actor=None,
        action="cohort.created",
        target_label="Wrong actor",
    )

    document = _get_document(
        staff_client,
        f"{_audit_log_url(organisation)}?audit_log-who={ada.pk}&audit_log-what=cohort.created&audit_log-when=today",
    )

    assert [row[3] for row in _audit_log_rows(document)] == ["Match"]


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 3, 2, 5, 0, tzinfo=UTC), tick=False)
def test_today_runs_from_the_viewers_midnight(staff_client: Client):
    """It is midnight on 2 March in New York, five hours behind UTC."""
    organisation = OrganisationFactory()
    for label, created_at in (
        ("Yesterday", datetime(2026, 3, 2, 4, 59, tzinfo=UTC)),
        ("Today", datetime(2026, 3, 2, 5, 0, tzinfo=UTC)),
    ):
        AuditLogEntryFactory(
            target=organisation, target_label=label, created_at=created_at
        )
    staff_client.cookies[VIEWER_ZONE_COOKIE] = "America/New_York"

    document = _get_document(
        staff_client, f"{_audit_log_url(organisation)}?audit_log-when=today"
    )

    assert [row[3] for row in _audit_log_rows(document)] == ["Today"]


@pytest.mark.django_db
def test_a_tampered_filter_value_renders_the_unfiltered_list(staff_client: Client):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, target_label="One")
    AuditLogEntryFactory(target=organisation, target_label="Two")

    document = _get_document(
        staff_client,
        f"{_audit_log_url(organisation)}?audit_log-who=not-a-user&audit_log-what=bogus.code&audit_log-when=forever",
    )

    assert len(_audit_log_rows(document)) == 2


@pytest.mark.django_db
def test_the_filtered_audit_log_empty_state_offers_a_clear_link(staff_client: Client):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, action="cohort.created")

    response = staff_client.get(
        f"{_audit_log_url(organisation)}?audit_log-what=role.assigned"
    )

    template_names = [t.name for t in response.templates]
    assert "panel_framework/partials/table_empty.html" in template_names
    document = lxml.html.fromstring(response.content)
    clear_links = document.cssselect("[data-clear-filters]")
    assert clear_links
    assert not any("audit_log-what" in link.get("href") for link in clear_links)


@pytest.mark.django_db
def test_a_bulk_run_is_one_audit_log_row_listing_fifty_entries_and_the_rest(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learners = [LearnerFactory(organisation=organisation) for _ in range(60)]
    _record_run(organisation, learners, uuid4(), target_label="<b>bold</b>")

    response = staff_client.get(_audit_log_url(organisation))

    document = lxml.html.fromstring(response.content)
    (row,) = _audit_log_rows(document)
    (detail,) = document.cssselect("tbody tr[data-row-detail]")
    (card_detail,) = document.cssselect("li [data-row-detail]")
    html = response.content.decode()
    summary = AuditLogEntry.unscoped.get(action="bulk_action.completed")
    (more,) = detail.cssselect("[data-testid='audit-run-more']")
    assert (
        row[2].startswith(summary.label),
        summary.description in " ".join(detail.text_content().split()),
        summary.description in " ".join(card_detail.text_content().split()),
        len(detail.cssselect("li")),
        "10" in more.text_content().split(),
        "<b>bold</b>" in html,
        "&lt;b&gt;bold&lt;/b&gt;" in html,
    ) == (True, True, True, 50, True, False, True)


@pytest.mark.django_db
def test_a_run_in_another_organisation_with_the_same_run_id_is_not_listed(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    other = OrganisationFactory()
    run_id = uuid4()
    _record_run(organisation, [LearnerFactory(organisation=organisation)], run_id)
    _record_run(
        other,
        [LearnerFactory(organisation=other), LearnerFactory(organisation=other)],
        run_id,
    )

    document = _get_document(staff_client, _audit_log_url(organisation))

    (detail,) = document.cssselect("tbody tr[data-row-detail]")
    assert len(detail.cssselect("li")) == 1


@pytest.mark.django_db
def test_the_audit_log_renders_three_runs_within_a_query_budget(
    staff_client: Client, django_assert_max_num_queries
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    for _ in range(3):
        _record_run(organisation, [learner] * 5, uuid4())

    with django_assert_max_num_queries(QUERY_BUDGET):
        response = staff_client.get(_audit_log_url(organisation))

    assert len(_audit_log_rows(lxml.html.fromstring(response.content))) == 3


@pytest.mark.django_db
def test_the_system_actor_shows_the_settings_icon_and_no_chip(staff_client: Client):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, target_label="Ours", actor_label="")

    cells = _audit_row_cells(_audit_log_document(staff_client, organisation), "Ours")

    who = cells["who"]
    assert (len(who.cssselect("svg[data-icon='settings']")), _avatar_slot(who)) == (
        1,
        None,
    )


@pytest.mark.django_db
def test_a_deleted_actor_shows_the_user_icon_beside_the_stored_name(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(
        target=organisation, target_label="Ours", actor=None, actor_label="Gone Person"
    )

    cells = _audit_row_cells(_audit_log_document(staff_client, organisation), "Ours")

    who = cells["who"]
    assert (
        len(who.cssselect("svg[data-icon='user']")),
        _visible_text(who),
        _avatar_slot(who),
    ) == (1, "Gone Person", None)


@pytest.mark.django_db
@pytest.mark.parametrize("learner_is_active", [True, False])
def test_a_person_target_has_the_same_avatar_colour_as_that_person_as_actor(
    staff_client: Client, learner_is_active: bool
):
    organisation = OrganisationFactory()
    user = UserFactory(first_name="Pat", last_name="Person")
    learner = LearnerFactory(
        organisation=organisation, user=user, is_active=learner_is_active
    )
    member = StaffMemberFactory(organisation=organisation, user=user)
    AuditLogEntryFactory(
        target=organisation,
        target_label="As actor",
        actor=user,
        actor_label="Pat Person",
    )
    for target, label in (
        (user, "User target"),
        (learner, "Learner target"),
        (member, "Member target"),
    ):
        AuditLogEntryFactory(
            target=target,
            target_label=label,
            organisation=organisation,
            action="learner.deactivated",
        )

    document = _audit_log_document(staff_client, organisation)

    actor_slot = _avatar_slot(_audit_row_cells(document, "As actor")["who"])
    target_cells = [
        _audit_row_cells(document, label)["target"]
        for label in ("User target", "Learner target", "Member target")
    ]
    assert actor_slot is not None
    assert [_avatar_slot(cell) for cell in target_cells] == [actor_slot] * 3
    assert [len(cell.cssselect("[aria-hidden='true']")) for cell in target_cells] == [
        1
    ] * 3


@pytest.mark.django_db
def test_the_learners_list_avatar_colours_match_the_audit_log_for_the_same_people(
    staff_client: Client,
):
    """The learners list keyed the avatar on the learner row's pk, so people
    were different colours there than in the audit log, which keys on the user.
    Many people are checked because any one pair could match by chance."""
    organisation = OrganisationFactory()
    names = [f"Person{letter}" for letter in "ABCDEFGH"]
    for name in names:
        user = UserFactory(first_name=name, last_name="Tester")
        LearnerFactory(organisation=organisation, user=user)
        AuditLogEntryFactory(
            target=organisation, target_label=name, actor=user, actor_label=name
        )

    audit_document = _audit_log_document(staff_client, organisation)
    audit_slots = [
        _avatar_slot(_audit_row_cells(audit_document, name)["who"]) for name in names
    ]
    list_document = _get_document(
        staff_client, _interface_url(organisation.slug, "learners")
    )
    list_slots = []
    for name in names:
        (row,) = [
            row
            for row in list_document.cssselect("tbody tr")
            if name in row.text_content()
        ]
        list_slots.append(_avatar_slot(row))

    assert list_slots == audit_slots


@pytest.mark.django_db
def test_a_learner_target_whose_row_was_deleted_shows_the_user_icon_and_stored_label(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    AuditLogEntryFactory(
        target=learner,
        target_label="Gone Learner",
        organisation=organisation,
        action="learner.deactivated",
    )
    learner.delete()

    cells = _audit_row_cells(
        _audit_log_document(staff_client, organisation), "Gone Learner"
    )

    target = cells["target"]
    assert (len(target.cssselect("svg[data-icon='user']")), _avatar_slot(target)) == (
        1,
        None,
    )


@pytest.mark.django_db
def test_a_cohort_target_renders_plain_text_with_no_circle(staff_client: Client):
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    AuditLogEntryFactory(
        target=cohort, target_label="Spring cohort", organisation=organisation
    )

    cells = _audit_row_cells(
        _audit_log_document(staff_client, organisation), "Spring cohort"
    )

    target = cells["target"]
    assert (len(target.cssselect("[aria-label]")), _avatar_slot(target)) == (0, None)


@pytest.mark.django_db
def test_a_chip_for_a_user_with_no_name_takes_its_initials_from_the_email_label(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    user = UserFactory(first_name="", last_name="", email="zed@example.com")
    AuditLogEntryFactory(
        target=organisation,
        target_label="Ours",
        actor=user,
        actor_label="zed@example.com",
    )

    cells = _audit_row_cells(_audit_log_document(staff_client, organisation), "Ours")

    assert _visible_text(cells["who"]).split()[0] == "Z"


@pytest.mark.django_db
def test_a_person_label_with_markup_renders_escaped(staff_client: Client):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(
        target=organisation,
        target_label="Ours",
        actor=None,
        actor_label="<b>bold</b>",
    )

    response = staff_client.get(_audit_log_url(organisation))

    html = response.content.decode()
    assert ("<b>bold</b>" in html, "&lt;b&gt;bold&lt;/b&gt;" in html) == (False, True)


@pytest.mark.django_db
def test_the_audit_log_renders_three_runs_of_learner_entries_within_a_query_budget(
    staff_client: Client, django_assert_max_num_queries
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    for _ in range(3):
        _record_run(
            organisation, [learner] * 5, uuid4(), target_label=learner.user.email
        )

    with django_assert_max_num_queries(QUERY_BUDGET + 3):
        response = staff_client.get(_audit_log_url(organisation))

    assert len(_audit_log_rows(lxml.html.fromstring(response.content))) == 3


@pytest.mark.django_db
def test_the_audit_log_what_filter_is_a_grouped_checklist_with_one_apply(
    staff_client: Client,
):
    """Many actions as a chip cloud were unreadable; the filter is a checkbox
    per action under its group, applied once, in the toolbar and the sheet."""
    organisation = OrganisationFactory()

    document = _get_document(staff_client, _audit_log_url(organisation))

    # The popover form in the toolbar; the sheet holds its own copy.
    (toolbar_form,) = [
        form
        for form in document.cssselect("details form[hx-get]")
        if form.cssselect("input[type='checkbox'][name='audit_log-what']")
    ]
    legends = [
        legend.text_content().strip() for legend in toolbar_form.cssselect("legend")
    ]
    assert legends == [group for group, _ in audit_actions_by_group()]
    assert len(toolbar_form.cssselect("button[type='submit']")) == 1
    assert {
        box.get("value")
        for box in toolbar_form.cssselect("input[name='audit_log-what']")
    } == set(audit_actions())
    (sheet,) = document.cssselect("dialog#audit_log-sheet")
    summaries = [
        summary.text_content().strip() for summary in sheet.cssselect("details summary")
    ]
    assert summaries == legends


@pytest.mark.django_db
@pytest.mark.usefixtures("mock_site_context")
def test_the_audit_log_shows_the_who_and_target_pictures() -> None:
    organisation = OrganisationFactory()
    actor = cast(User, UserFactory(with_profile_picture=True))
    target = cast(User, UserFactory(with_profile_picture=True))
    AuditLogEntryFactory(
        organisation=organisation,
        actor=actor,
        actor_label=actor.display_name,
        target=target,
        target_label=target.display_name,
    )

    content = get_interface_page(
        organisation, "audit-log", organisation_admin_viewer(organisation)
    )

    sources = profile_picture_sources(content)
    assert actor.profile_picture_url in sources
    assert target.profile_picture_url in sources


@pytest.mark.django_db
@pytest.mark.usefixtures("mock_site_context")
def test_the_audit_log_names_a_person_without_a_picture_by_initials_alone() -> None:
    organisation = OrganisationFactory()
    person = cast(User, UserFactory())
    AuditLogEntryFactory(
        organisation=organisation,
        actor=person,
        actor_label=person.display_name,
        target=person,
        target_label=person.display_name,
    )

    content = get_interface_page(
        organisation, "audit-log", organisation_admin_viewer(organisation)
    )

    assert profile_picture_sources(content) == []
    assert 'src="None"' not in content


@pytest.mark.django_db
@pytest.mark.usefixtures("mock_site_context")
def test_the_audit_log_shows_a_deleted_actor_and_a_system_entry_without_a_picture() -> (
    None
):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(
        organisation=organisation,
        actor=None,
        actor_label="Gone Person",
        target=organisation,
        target_label="Spring cohort",
    )
    AuditLogEntryFactory(
        organisation=organisation,
        actor=None,
        actor_label="",
        target=organisation,
        target_label="Autumn cohort",
    )

    content = get_interface_page(
        organisation, "audit-log", organisation_admin_viewer(organisation)
    )

    assert profile_picture_sources(content) == []
    document = lxml.html.fromstring(content)
    system_who = _audit_row_cells(document, "Autumn cohort")["who"]
    assert "Gone Person" in content
    assert system_who.cssselect("svg[data-icon='settings']")


@pytest.mark.django_db
@pytest.mark.usefixtures("mock_site_context")
def test_the_audit_log_stops_showing_a_picture_once_it_is_removed() -> None:
    organisation = OrganisationFactory()
    actor = cast(User, UserFactory(with_profile_picture=True))
    AuditLogEntryFactory(
        organisation=organisation,
        actor=actor,
        actor_label=actor.display_name,
        target=organisation,
    )
    actor.profile_picture.delete()

    content = get_interface_page(
        organisation, "audit-log", organisation_admin_viewer(organisation)
    )

    assert profile_picture_sources(content) == []


@pytest.mark.django_db
@pytest.mark.usefixtures("mock_site_context")
def test_a_bulk_run_entry_in_the_audit_log_shows_its_actors_picture() -> None:
    organisation = OrganisationFactory()
    actor = cast(User, UserFactory(with_profile_picture=True))
    learner = LearnerFactory(organisation=organisation)
    run_id = uuid4()
    record_entry(
        action="learner.deactivated",
        actor=actor,
        target=learner,
        target_label="Spring cohort",
        organisation=organisation,
        run_id=run_id,
    )
    record_run_summary(
        action="bulk_action.completed",
        run_id=run_id,
        organisation=organisation,
        actor=None,
        counts={"changed": 1, "skipped": 0, "failed": 0},
    )

    content = get_interface_page(
        organisation, "audit-log", organisation_admin_viewer(organisation)
    )

    assert actor.profile_picture_url in profile_picture_sources(content)


@pytest.mark.django_db
@pytest.mark.usefixtures("mock_site_context")
def test_a_bulk_run_entry_by_the_runs_own_actor_names_them_without_a_second_avatar() -> (
    None
):
    organisation = OrganisationFactory()
    actor = cast(User, UserFactory(with_profile_picture=True))
    learner = LearnerFactory(organisation=organisation)
    run_id = uuid4()
    record_entry(
        action="learner.deactivated",
        actor=actor,
        target=learner,
        target_label="Spring cohort",
        organisation=organisation,
        run_id=run_id,
    )
    record_run_summary(
        action="bulk_action.completed",
        run_id=run_id,
        organisation=organisation,
        actor=actor,
        counts={"changed": 1, "skipped": 0, "failed": 0},
    )

    content = get_interface_page(
        organisation, "audit-log", organisation_admin_viewer(organisation)
    )

    entries = lxml.html.fromstring(content).cssselect("dd ul.list-none > li")
    assert entries
    for entry in entries:
        actor_chip = entry.cssselect("li > div")[0]
        assert actor.display_name in actor_chip.text_content()
        assert actor_chip.cssselect("[class*='panel-avatar-']") == []
    assert actor.profile_picture_url in profile_picture_sources(content)


@pytest.mark.django_db
@pytest.mark.usefixtures("mock_site_context")
def test_more_audit_entries_with_pictures_cost_no_more_queries(
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    content = page_after_adding_rows(
        OrganisationFactory(),
        "audit-log",
        _add_audit_entries_with_pictures,
        django_assert_max_num_queries,
    )

    assert len(profile_picture_sources(content)) >= 10


@pytest.mark.django_db
def test_an_export_entry_shows_on_the_audit_log_and_not_on_the_learner_history(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(
        organisation=organisation, user__first_name="Ada", user__last_name="Able"
    )
    _history_entry(learner)
    _export_audit_csv(staff_client, _history_export_url(learner))

    audit_rows = _audit_log_rows(
        _get_document(staff_client, _audit_log_url(organisation))
    )
    history_rows = _history_rows(_learner_page(staff_client, learner, "history"))

    exported = [
        row
        for row in audit_rows
        if audit_actions()["audit_log.exported"].label in row[2]
    ]
    entry = AuditLogEntry.unscoped.get(action="audit_log.exported")
    assert (
        len(exported),
        "Ada Able" in exported[0][2],
        entry.details["count"],
        len(history_rows),
    ) == (1, True, 1, 1)


@pytest.mark.django_db
def test_a_force_deleted_learner_appears_in_their_own_organisations_audit_log(
    staff_client: Client,
) -> None:
    user = cast(User, UserFactory())
    organisation = OrganisationFactory()
    other = OrganisationFactory()
    LearnerFactory(user=user, organisation=organisation)
    LearnerFactory(user=user, organisation=other)
    actor = UserFactory(superuser=True)
    request = RequestFactory().post("/")
    request.user = actor

    force_delete_users(
        [user],
        actor=actor,
        reason="Erasure requested",
        request=request,
        admin_site=admin.site,
    )

    ours = _audit_log_rows(_get_document(staff_client, _audit_log_url(organisation)))
    theirs = _audit_log_rows(_get_document(staff_client, _audit_log_url(other)))
    # Each organisation lists its own learner's deletion; the site-level user
    # deletion shows in both to a site-level admin.
    assert [len(ours), len(theirs)] == [2, 2]
    assert audit_actions()["learner.removed"].label in " ".join(ours[0] + ours[1])


def _give_extra_attempts_to(organisation: Organisation, quiz_title: str) -> Learner:
    """A learner in `organisation` who has used the one attempt of a capped quiz
    and is given an extra one, which writes an `extra_attempts.given` entry."""
    course = CourseFactory()
    quiz = quiz_form(quiz_title, 50)
    quiz.max_attempts = 1
    quiz.save(update_fields=["max_attempts"])
    placement = ContentCollectionItemFactory(
        collection_object=course, child_object=quiz, order=0
    )
    cohort = CohortFactory(organisation=organisation)
    CohortCourseRegistrationFactory(cohort=cohort, course=course)
    membership = CohortMembershipFactory(cohort=cohort)
    record = course_progress_record(course, membership.learner.user)
    form_progress(
        record,
        quiz,
        completed_time=timezone.now(),
        scores={"score": 0, "max_score": 2},
    )
    give_extra_attempts(
        record,
        placement,
        actor=UserFactory(staff=True),
        count=1,
        reason="Technical fault during the sitting",
        start_now=False,
        expected_course_progress_id=record.pk,
    )
    return cast(Learner, membership.learner)


def _course_progress_entry(learner: Learner, **overrides: object) -> AuditLogEntry:
    """An entry in the shape the extra attempts writers produced before they named
    the learner's key second: a course progress target and the learner as subject."""
    progress = CourseProgressFactory(learner=learner)
    return cast(
        AuditLogEntry,
        AuditLogEntryFactory(
            target=progress,
            organisation=learner.organisation,
            action="extra_attempts.given",
            subjects=[subject_key(progress), subject_key(learner)],
            **overrides,
        ),
    )


@pytest.mark.django_db
def test_an_extra_attempts_entry_names_its_learner_in_the_table_and_the_card(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    learner = _give_extra_attempts_to(organisation, "Capped quiz")
    name = learner.user.display_name

    document = _get_document(staff_client, _audit_log_url(organisation))

    (card_target,) = [
        term.getnext()
        for term in document.cssselect("dt")
        if term.text_content().strip() == "Target"
    ]
    label = AuditLogEntry.unscoped.get(action="extra_attempts.given").target_label
    cells = _audit_row_cells(document, label)
    for text in (_visible_text(cells["target"]), _visible_text(card_target)):
        collapsed = " ".join(text.split())
        assert collapsed.startswith(f"{label} {TARGET_CONNECTOR} ")
        assert collapsed.endswith(name)


@pytest.mark.django_db
def test_an_entry_with_the_learner_as_its_second_subject_names_the_learner(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    _course_progress_entry(learner, target_label="Older quiz, extra attempts")

    document = _get_document(staff_client, _audit_log_url(organisation))

    cells = _audit_row_cells(document, "Older quiz, extra attempts")
    text = " ".join(_visible_text(cells["target"]).split())
    assert text.startswith(f"Older quiz, extra attempts {TARGET_CONNECTOR} ")
    assert text.endswith(learner.user.display_name)


@pytest.mark.django_db
def test_a_person_target_shows_the_person_once_with_no_connector(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(
        organisation=organisation, user__first_name="Pat", user__last_name="Person"
    )
    AuditLogEntryFactory(
        target=learner,
        target_label="Learner target",
        organisation=organisation,
        subjects=[subject_key(learner), subject_key(learner)],
    )

    document = _get_document(staff_client, _audit_log_url(organisation))

    text = _visible_text(_audit_row_cells(document, "Learner target")["target"])
    assert (text.count("Learner target"), f" {TARGET_CONNECTOR} " in text) == (1, False)


@pytest.mark.django_db
def test_a_target_with_no_person_subject_renders_its_label_alone(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, target_label="Ours")

    document = _get_document(staff_client, _audit_log_url(organisation))

    cells = _audit_row_cells(document, "Ours")
    assert _visible_text(cells["target"]) == "Ours"


@pytest.mark.django_db
def test_the_audit_log_target_sort_orders_by_the_target_label(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    _course_progress_entry(learner, target_label="B quiz, extra attempts")
    AuditLogEntryFactory(target=organisation, target_label="A thing")

    response = staff_client.get(
        _audit_log_url(organisation), {"audit_log-sort": "target_label"}
    )

    rows = _audit_log_rows(lxml.html.fromstring(response.content))
    labels = [" ".join(row[3].split()).split(" for ")[0] for row in rows]
    assert labels == ["A thing", "B quiz, extra attempts"]


@pytest.mark.django_db
def test_the_audit_log_who_sort_orders_by_the_name_the_cell_shows(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    renamed = cast(User, UserFactory(first_name="Zoe", last_name="Adams"))
    AuditLogEntryFactory(target=organisation, actor=renamed, actor_label="Zoe Adams")
    renamed.first_name = "Abby"
    renamed.save()
    AuditLogEntryFactory(
        target=organisation,
        actor=cast(User, UserFactory(first_name="Mia", last_name="Brown")),
        actor_label="Mia Brown",
    )
    AuditLogEntryFactory(target=organisation, actor=None, actor_label="Kim Gone")

    response = staff_client.get(
        _audit_log_url(organisation), {"audit_log-sort": "actor_sort_name"}
    )

    rows = _audit_log_rows(lxml.html.fromstring(response.content))
    names = [" ".join(row[1].split()[-2:]) for row in rows]
    assert names == ["Abby Adams", "Kim Gone", "Mia Brown"]


@pytest.mark.django_db
def test_the_audit_log_names_learners_in_one_query_however_many_entries_there_are(
    staff_client: Client, django_assert_max_num_queries: DjangoAssertNumQueries
) -> None:
    """Naming the people entries are about takes two queries: the `Learner`
    keys lookup (with `select_related("user")`) and the visibility query behind
    the learner links. Entries for several learners share both. A page whose
    entries hold no `User` keys runs no `User` keys query. One request
    before the measured block warms the per-process caches, so the bound counts
    only per-request queries."""
    organisation = OrganisationFactory()
    for index in range(3):
        _give_extra_attempts_to(organisation, f"Quiz {index}")
    staff_client.get(_audit_log_url(organisation))

    with django_assert_max_num_queries(21):
        response = staff_client.get(_audit_log_url(organisation))

    assert len(_audit_log_rows(lxml.html.fromstring(response.content))) == 3


@pytest.mark.django_db
def test_the_learner_history_runs_no_query_for_the_people_entries_name(
    staff_client: Client, django_assert_max_num_queries: DjangoAssertNumQueries
) -> None:
    """The History tab does not resolve person subjects, so an entry that names
    a learner costs the same queries as one that does not."""
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    _course_progress_entry(learner)
    _learner_page(staff_client, learner, "history")

    with django_assert_max_num_queries(27):
        _learner_page(staff_client, learner, "history")


def _application_entry(
    organisation: Organisation, applicant: User, **overrides: object
) -> AuditLogEntry:
    """An entry in the shape an application decision is written in: a non-person
    target, the course key, then the applicant's `User` key."""
    return cast(
        AuditLogEntry,
        AuditLogEntryFactory(
            target=organisation,
            organisation=organisation,
            action="application.approved",
            target_label="Intro course application 7",
            subjects=[
                subject_key(organisation),
                subject_key(CourseFactory()),
                subject_key(applicant),
            ],
            **overrides,
        ),
    )


@pytest.mark.django_db
def test_an_application_entry_names_an_applicant_who_is_a_learner_with_a_link(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    _application_entry(organisation, learner.user)
    viewer = organisation_admin_viewer(organisation)

    document = _get_document(logged_in_client(viewer), _audit_log_url(organisation))

    cell = _audit_row_cells(document, "Intro course application 7")["target"]
    text = " ".join(_visible_text(cell).split())
    link = _person_link(cell)
    assert text.startswith(f"Intro course application 7 {TARGET_CONNECTOR} ")
    assert text.endswith(learner.user.display_name)
    assert link is not None
    assert link.get("href") == _interface_url(
        organisation.slug, f"learners/{learner.pk}"
    )


@pytest.mark.django_db
def test_an_application_entry_names_an_applicant_with_no_learner_row_unlinked(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    applicant = UserFactory(first_name="Una", last_name="Linked")
    _application_entry(organisation, applicant)

    document = _get_document(staff_client, _audit_log_url(organisation))

    cell = _audit_row_cells(document, "Intro course application 7")["target"]
    text = " ".join(_visible_text(cell).split())
    assert (text.endswith("Una Linked"), _person_link(cell)) == (True, None)


@pytest.mark.django_db
def test_an_application_entry_for_a_deleted_applicant_reads_a_deleted_person(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    applicant = UserFactory()
    _application_entry(organisation, applicant)
    applicant.delete()

    document = _get_document(staff_client, _audit_log_url(organisation))

    cell = _audit_row_cells(document, "Intro course application 7")["target"]
    assert (
        " ".join(_visible_text(cell).split()),
        _person_link(cell),
        _avatar_slot(cell),
    ) == (
        f"Intro course application 7 {TARGET_CONNECTOR} {DELETED_PERSON_NAMES[User]}",
        None,
        None,
    )


@pytest.mark.django_db
def test_the_audit_log_names_applicants_in_one_query_however_many_entries_there_are(
    staff_client: Client, django_assert_max_num_queries: DjangoAssertNumQueries
) -> None:
    """Naming applicants takes one `User` keys lookup for the whole page, shared
    by every entry, beside the `Learner` keys lookup and the visibility query
    behind the learner links. One request before the measured block warms the per-process
    caches, so the bound counts only per-request queries."""
    organisation = OrganisationFactory()
    for _ in range(3):
        _application_entry(organisation, UserFactory())
    staff_client.get(_audit_log_url(organisation))

    with django_assert_max_num_queries(21):
        response = staff_client.get(_audit_log_url(organisation))

    assert len(_audit_log_rows(lxml.html.fromstring(response.content))) == 3


def _person_link(cell: lxml.html.HtmlElement) -> lxml.html.HtmlElement | None:
    """The `<a>` around the person chip in a Target cell, or None."""
    links = cell.cssselect("a")
    return links[0] if links else None


@pytest.mark.django_db
def test_an_organisation_admin_gets_the_chip_linked_to_the_learner_page(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = OrganisationFactory()
    learner = _give_extra_attempts_to(organisation, "Capped quiz")
    viewer = organisation_admin_viewer(organisation)

    document = _get_document(logged_in_client(viewer), _audit_log_url(organisation))

    link = _person_link(_audit_row_cells(document, "Capped quiz")["target"])
    assert link is not None
    assert link.get("href") == _interface_url(
        organisation.slug, f"learners/{learner.pk}"
    )
    assert link.text_content().strip().endswith(learner.user.display_name)


@pytest.mark.django_db
def test_a_viewer_who_cannot_see_the_learner_gets_the_name_without_a_link(
    mock_site_context: Site, mocker: MockerFixture
) -> None:
    organisation = OrganisationFactory()
    learner = _give_extra_attempts_to(organisation, "Capped quiz")
    viewer = audit_viewer_without_learner_reach(organisation, mocker)
    client = Client()
    client.force_login(viewer)

    document = _get_document(client, _audit_log_url(organisation))

    cell = _audit_row_cells(document, "Capped quiz")["target"]
    assert (
        _person_link(cell),
        _visible_text(cell).endswith(learner.user.display_name),
    ) == (
        None,
        True,
    )


@pytest.mark.django_db
def test_a_deleted_learner_is_never_linked(staff_client: Client) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    AuditLogEntryFactory(
        target=organisation,
        organisation=organisation,
        target_label="Gone quiz, extra attempts",
        subjects=[subject_key(organisation), subject_key(learner)],
    )
    learner.delete()

    document = _get_document(staff_client, _audit_log_url(organisation))

    cell = _audit_row_cells(document, "Gone quiz, extra attempts")["target"]
    assert (
        _person_link(cell),
        DELETED_PERSON_NAMES[Learner] in _visible_text(cell),
    ) == (
        None,
        True,
    )


def _targets_in_table_and_card(
    document: lxml.html.HtmlElement, target_label: str
) -> list[tuple[str, str]]:
    """The Target text of each row starting `target_label`, paired with the
    text of its card's Target row, whitespace collapsed."""
    cells = [
        _visible_text(row.cssselect("td")[4])
        for row in document.cssselect("tbody tr:not([data-row-detail])")
        if _visible_text(row.cssselect("td")[4]).startswith(target_label)
    ]
    cards = [
        _visible_text(term.getnext())
        for term in document.cssselect("dt")
        if term.text_content().strip() == "Target"
        and _visible_text(term.getnext()).startswith(target_label)
    ]
    return [
        (" ".join(cell.split()), " ".join(card.split()))
        for cell, card in zip(cells, cards, strict=True)
    ]


def _target_in_table_and_card(
    document: lxml.html.HtmlElement, target_label: str
) -> tuple[str, str]:
    (pair,) = _targets_in_table_and_card(document, target_label)
    return pair


def _assert_names_learner(
    document: lxml.html.HtmlElement, label: str, learner: Learner, *, entries: int = 1
) -> None:
    pairs = _targets_in_table_and_card(document, label)
    assert len(pairs) == entries
    for text in (text for pair in pairs for text in pair):
        assert text.startswith(f"{label} {TARGET_CONNECTOR} "), text
        assert text.endswith(learner.user.display_name), text


@pytest.mark.django_db
def test_a_revoke_of_extra_attempts_names_its_learner(staff_client: Client) -> None:
    organisation = OrganisationFactory()
    learner = _give_extra_attempts_to(organisation, "Revoked quiz")
    record = learner.course_progress_records.get()
    item = ContentCollectionItem.objects.get(
        collection_id=record.course_id, child_id__isnull=False
    )
    revoke_extra_attempts(
        record,
        item,
        actor=UserFactory(staff=True),
        count=1,
        reason="Given by mistake",
        expected_course_progress_id=record.pk,
    )

    document = _get_document(staff_client, _audit_log_url(organisation))

    (revoked,) = AuditLogEntry.unscoped.filter(action="extra_attempts.revoked")
    # The give and the revoke share a label, so both rows name the learner.
    _assert_names_learner(document, revoked.target_label, learner, entries=2)


@pytest.mark.django_db
def test_a_mark_moderation_names_its_learner(
    staff_client: Client,
    course_with_scored_quiz: Callable[..., ScoredQuiz],
    sit_quiz: SitQuiz,
) -> None:
    course, form, question, right, _wrong = course_with_scored_quiz(pass_percentage=60)
    record = course_progress_record(course, UserFactory())
    learner = record.learner
    organisation = learner.organisation
    sitting = sit_quiz(record, form, question, right)
    moderate_mark(
        sitting=sitting,
        question=question,
        awarded=False,
        moderator=UserFactory(staff=True),
        reason="Misleading wording",
        expected_current_id=None,
    )

    document = _get_document(staff_client, _audit_log_url(organisation))

    (moderated,) = AuditLogEntry.unscoped.filter(action="mark.moderated")
    _assert_names_learner(document, moderated.target_label, learner)


@pytest.mark.django_db
def test_a_question_view_from_attempt_review_names_its_learner(
    staff_client: Client,
    course_with_scored_quiz: Callable[..., ScoredQuiz],
    sit_quiz: SitQuiz,
) -> None:
    course, form, question, right, _wrong = course_with_scored_quiz()
    record = course_progress_record(course, UserFactory())
    learner = record.learner
    organisation = learner.organisation
    sitting = sit_quiz(record, form, question, right)
    record_question_view(
        actor=UserFactory(staff=True),
        target=sitting,
        target_label="Attempt review paper",
        organisation=organisation,
        subjects=[learner],
        details={
            "surface": "attempt_review",
            "forms": [{"id": str(form.pk), "title": form.title}],
        },
    )

    document = _get_document(staff_client, _audit_log_url(organisation))

    _assert_names_learner(document, "Attempt review paper", learner)


@pytest.mark.django_db
@messages_section
def test_opening_a_conversation_names_its_learner_in_the_audit_log(
    msg_client_for: Callable[[User], Client], staff_client: Client
) -> None:
    organisation, _educator, learner, conversation = _oversight_scene()
    _open_conversation(
        msg_client_for(_msg_educator(organisation)), learner, conversation.pk
    )

    document = _get_document(staff_client, _audit_log_url(organisation))

    (viewed,) = AuditLogEntry.unscoped.filter(action="conversation.viewed")
    _assert_names_learner(document, viewed.target_label, learner)


@pytest.mark.django_db
def test_two_learner_subjects_show_one_chip_and_a_count_of_the_rest(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    first, second = (
        LearnerFactory(
            organisation=organisation, user__first_name=name, user__last_name="Able"
        )
        for name in ("Ada", "Bo")
    )
    AuditLogEntryFactory(
        target=organisation,
        target_label="Shared thing",
        subjects=[subject_key(organisation), subject_key(first), subject_key(second)],
    )

    document = _get_document(staff_client, _audit_log_url(organisation))

    table_text, card_text = _target_in_table_and_card(document, "Shared thing")
    for text in (table_text, card_text):
        assert text.startswith(f"Shared thing {TARGET_CONNECTOR} ")
        assert "Ada Able" in text
        assert "Bo Able" not in text
    more = document.cssselect("[data-testid='audit-target-more']")
    # One in the table cell and one in the card.
    assert ["+1" in element.text_content().split() for element in more] == [True] * 2


@pytest.mark.django_db
def test_a_deleted_learner_subject_reads_as_a_deleted_learner_with_no_link(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    key = subject_key(learner)
    AuditLogEntryFactory(
        target=organisation,
        target_label="Orphaned thing",
        subjects=[subject_key(organisation), key],
    )
    learner.delete()

    response = staff_client.get(_audit_log_url(organisation))
    document = lxml.html.fromstring(response.content)

    cell = _audit_row_cells(document, "Orphaned thing")["target"]
    text, _ = _target_in_table_and_card(document, "Orphaned thing")
    assert text == (
        f"Orphaned thing {TARGET_CONNECTOR} {DELETED_PERSON_NAMES[Learner]}"
    )
    assert cell.cssselect("a") == []
    assert key not in response.content.decode()


@pytest.mark.django_db
def test_a_bulk_runs_row_detail_lists_every_person_subject_of_each_entry(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    first, second = (
        LearnerFactory(
            organisation=organisation, user__first_name=name, user__last_name="Able"
        )
        for name in ("Ada", "Bo")
    )
    run_id = uuid4()
    record_entry(
        action="learner.deactivated",
        actor=None,
        target=organisation,
        target_label="Spring cohort",
        organisation=organisation,
        subjects=[cast(Learner, first), cast(Learner, second)],
        run_id=run_id,
    )
    record_run_summary(
        action="bulk_action.completed",
        run_id=run_id,
        organisation=organisation,
        actor=None,
        counts={"changed": 1, "skipped": 0, "failed": 0},
    )

    document = _get_document(staff_client, _audit_log_url(organisation))

    (detail,) = [
        text for text in _row_details(document, "body") if "Spring cohort" in text
    ]
    assert "Ada Able" in detail
    assert "Bo Able" in detail
    assert not document.cssselect(
        "tbody tr[data-row-detail] [data-testid='audit-target-more']"
    )


def _end_note(document: lxml.html.HtmlElement) -> str | None:
    notes = document.cssselect('[data-testid="table-end-note"]')
    return notes[0].text_content().strip() if notes else None


@pytest.mark.django_db
def test_the_audit_log_ends_with_the_sites_oldest_entry_date_in_the_viewers_time_zone(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    staff_client.cookies[VIEWER_ZONE_COOKIE] = "Africa/Johannesburg"
    AuditLogEntryFactory(
        target=organisation,
        created_at=datetime(2026, 3, 1, 23, 30, tzinfo=UTC),
    )

    document = _get_document(staff_client, _audit_log_url(organisation))

    assert "2 Mar 2026" in str(_end_note(document))


@pytest.mark.django_db
def test_the_audit_log_end_note_shows_on_the_last_page_and_not_an_earlier_one(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    for _ in range(26):
        AuditLogEntryFactory(target=organisation)

    first = _get_document(staff_client, _audit_log_url(organisation))
    last = _get_document(
        staff_client, f"{_audit_log_url(organisation)}?audit_log-page=2"
    )

    assert (_end_note(first), _end_note(last) is not None) == (None, True)


@pytest.mark.django_db
def test_the_audit_log_has_no_end_note_with_no_entries(staff_client: Client):
    organisation = OrganisationFactory()

    document = _get_document(staff_client, _audit_log_url(organisation))

    assert _end_note(document) is None


@pytest.mark.django_db
def test_the_end_note_dates_the_sites_oldest_entry_not_the_organisations(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    other = OrganisationFactory()
    AuditLogEntryFactory(target=other, created_at=datetime(2025, 1, 5, 12, tzinfo=UTC))
    AuditLogEntryFactory(
        target=organisation, created_at=datetime(2026, 2, 10, 12, tzinfo=UTC)
    )

    document = _get_document(staff_client, _audit_log_url(organisation))

    assert "5 Jan 2025" in str(_end_note(document))


@pytest.mark.django_db
def test_the_empty_audit_log_shows_the_end_note_when_the_period_reaches_before_it(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(
        target=organisation,
        action="cohort.created",
        created_at=timezone.now() - timedelta(days=3),
    )
    url = f"{_audit_log_url(organisation)}?audit_log-what=role.assigned&audit_log-when=30d"

    document = _get_document(staff_client, url)

    assert _end_note(document) is not None


@pytest.mark.django_db
def test_the_empty_audit_log_has_no_end_note_when_the_period_starts_after_it(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(
        target=organisation, created_at=timezone.now() - timedelta(days=3)
    )
    url = f"{_audit_log_url(organisation)}?audit_log-when=today"

    document = _get_document(staff_client, url)

    assert _end_note(document) is None


@pytest.mark.django_db
def test_a_history_tab_ends_with_the_sites_oldest_entry_date(staff_client: Client):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    AuditLogEntryFactory(
        target=organisation, created_at=datetime(2025, 1, 5, 12, tzinfo=UTC)
    )
    _history_entry(learner, created_at=datetime(2026, 2, 10, 12, tzinfo=UTC))

    document = _learner_page(staff_client, learner, "history")

    assert "5 Jan 2025" in str(_end_note(document))


def _named_after_entry(actor: User) -> None:
    """Give `actor` a name after an entry stored their blank-name label."""
    actor.first_name = "Grace"
    actor.last_name = "Hopper"
    actor.save()


@pytest.mark.django_db
def test_the_audit_log_cell_names_a_live_actor_by_their_current_name(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    actor = cast(User, UserFactory(first_name="", last_name=""))
    AuditLogEntryFactory(
        target=organisation,
        target_label="Ours",
        actor=actor,
        actor_label=actor.display_name,
    )
    _named_after_entry(actor)

    cells = _audit_row_cells(_audit_log_document(staff_client, organisation), "Ours")

    assert _visible_text(cells["who"]).split() == ["GH", "Grace", "Hopper"]


@pytest.mark.django_db
def test_the_audit_log_run_entries_name_a_live_actor_by_their_current_name(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    actor = cast(User, UserFactory(first_name="", last_name=""))
    run_id = uuid4()
    record_entry(
        action="learner.deactivated",
        actor=actor,
        target=LearnerFactory(organisation=organisation),
        target_label="Spring cohort",
        organisation=organisation,
        run_id=run_id,
    )
    record_run_summary(
        action="bulk_action.completed",
        run_id=run_id,
        organisation=organisation,
        actor=actor,
        counts={"changed": 1, "skipped": 0, "failed": 0},
    )
    _named_after_entry(actor)

    document = _audit_log_document(staff_client, organisation)

    (detail,) = document.cssselect("tbody tr[data-row-detail]")
    text = " ".join(detail.text_content().split())
    assert ("Grace Hopper" in text, actor.email in text) == (True, False)


@pytest.mark.django_db
def test_the_audit_log_shows_the_stored_name_once_the_actor_is_deleted(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    actor = cast(User, UserFactory())
    AuditLogEntryFactory(
        target=organisation,
        target_label="Ours",
        actor=actor,
        actor_label="Gone Person",
    )
    actor.delete()

    cells = _audit_row_cells(_audit_log_document(staff_client, organisation), "Ours")

    assert "Gone Person" in _visible_text(cells["who"])


@pytest.mark.django_db
def test_the_audit_log_names_live_actors_within_a_query_budget(
    staff_client: Client, django_assert_max_num_queries
):
    organisation = OrganisationFactory()
    for _ in range(5):
        actor = cast(User, UserFactory())
        AuditLogEntryFactory(
            target=organisation, actor=actor, actor_label=actor.display_name
        )

    with django_assert_max_num_queries(QUERY_BUDGET):
        response = staff_client.get(_audit_log_url(organisation))

    assert len(_audit_log_rows(lxml.html.fromstring(response.content))) == 5


def _role_removed_target_cell(organisation: Organisation) -> str:
    content = get_interface_page(
        organisation, "audit-log", organisation_admin_viewer(organisation)
    )
    document = lxml.html.fromstring(content)
    (cell,) = [
        row.cssselect("td")[4]
        for row in document.cssselect("tbody tr:not([data-row-detail])")
        if audit_actions()["role.removed"].label in _visible_text(row)
    ]
    return str(lxml.html.tostring(cell, encoding="unicode"))


@pytest.mark.django_db
@pytest.mark.usefixtures("mock_site_context")
def test_a_role_removed_row_shows_the_existing_users_initials() -> None:
    organisation = OrganisationFactory()
    person = cast(User, UserFactory(first_name="Zed", last_name="Quill"))
    assign_object_role(person, organisation, "organisation_admin")
    delete_role_rows_for(organisation)

    cell = _role_removed_target_cell(organisation)

    assert "panel-avatar-" in cell
    assert ">ZQ<" in cell.replace(" ", "").replace("\n", "")


@pytest.mark.django_db
@pytest.mark.usefixtures("mock_site_context")
def test_a_role_removed_row_for_a_deleted_user_shows_the_stored_name_and_neutral_icon() -> (
    None
):
    organisation = OrganisationFactory()
    person = cast(User, UserFactory(first_name="Zed", last_name="Quill"))
    assign_object_role(person, organisation, "organisation_admin")
    delete_role_rows_for(organisation)
    stored_name = person.display_name
    person.delete()

    cell = _role_removed_target_cell(organisation)

    assert stored_name in cell
    assert "panel-avatar-" not in cell


@pytest.mark.django_db
def test_an_export_of_deadline_changes_reads_the_site_zone_once(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    SiteTimeZoneConfig.objects.create(
        site=Site.objects.get_current(), time_zone="Africa/Johannesburg"
    )
    AuditLogEntryFactory.create_batch(
        5,
        target=organisation,
        action="deadline_override.changed",
        details={
            "collection_item": "Week 1",
            "value_before": "relative:14T09:30",
            "value_after": "fixed:2026-03-20T17:00",
        },
    )

    with CaptureQueriesContext(connection) as queries:
        header, rows, _ = _export_audit_csv(
            staff_client, _audit_log_url(organisation), "audit_log"
        )

    description = header.index("Description")
    descriptions = [row[description] for row in rows]
    assert len(descriptions) == 5
    assert all(
        "09:30 Africa/Johannesburg" in text and "20 Mar 2026, 17:00 SAST" in text
        for text in descriptions
    )
    table = SiteTimeZoneConfig._meta.db_table
    alone = [
        q
        for q in queries
        if q["sql"].count(f'FROM "{table}"') and "auditlogentry" not in q["sql"]
    ]
    assert len(alone) <= 1
