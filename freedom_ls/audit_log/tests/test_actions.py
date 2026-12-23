import re

import pytest

from django.test import override_settings
from django.utils import translation

from freedom_ls.audit_log.actions import (
    FLS_AUDIT_ACTIONS,
    SUMMARY_ACTIONS,
    audit_actions,
    get_audit_action,
    validate_action,
)
from freedom_ls.audit_log.factories import AuditLogEntryFactory
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.organisations.factories import OrganisationFactory


def test_get_audit_action_returns_the_registered_action():
    action = get_audit_action("learner.deactivated")

    assert (action.code, action.label) == ("learner.deactivated", "Learner deactivated")


def test_staff_member_added_is_registered_under_staff_and_roles():
    action = get_audit_action("staff_member.added")

    assert (action.label, action.group) == ("Staff member added", "Staff and roles")


@pytest.mark.parametrize(
    ("code", "label"),
    [
        ("application.approved", "Application approved"),
        ("application.rejected", "Application rejected"),
    ],
)
def test_application_decisions_are_registered_under_applications(
    code: str, label: str
) -> None:
    action = get_audit_action(code)

    assert (action.label, action.group) == (label, "Applications")


def test_get_audit_action_falls_back_to_a_label_of_the_code():
    action = get_audit_action("widget.exploded")

    assert (action.code, action.label, action.describe) == (
        "widget.exploded",
        "widget.exploded",
        None,
    )


def test_every_fls_code_is_noun_dot_verb():
    for action in FLS_AUDIT_ACTIONS:
        assert re.fullmatch(r"[a-z_]+\.[a-z_]+", action.code), action.code


def test_fls_codes_are_unique():
    codes = [action.code for action in FLS_AUDIT_ACTIONS]

    assert len(codes) == len(set(codes))


def test_summary_actions_are_registered():
    assert {a.code for a in FLS_AUDIT_ACTIONS} >= SUMMARY_ACTIONS


def test_validate_action_names_the_valid_codes_for_an_unknown_one():
    with pytest.raises(ValueError, match="learner\\.added"):
        validate_action("widget.exploded")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("action", "details", "expected"),
    [
        ("cohort_membership.added", {"cohort": "Year 10"}, "Year 10"),
        ("cohort_membership.removed", {"cohort": "Year 10"}, "Year 10"),
        (
            "cohort_membership.moved",
            {"source": "A", "destination": "B"},
            "From A to B",
        ),
        (
            "learner.added",
            {"outcome": "created"},
            "Account created and setup email sent",
        ),
        ("learner.added", {"outcome": "joined"}, "Joined the organisation"),
        (
            "learner.added",
            {"outcome": "joined", "cohort": "Year 10"},
            "Joined the organisation, added to Year 10",
        ),
        ("learner.reactivated", {}, ""),
        ("learner.reactivated", {"cohort": "Year 10"}, "Added to Year 10"),
        (
            "learner.reactivated",
            {"course": "Algebra", "self_service": True},
            "Self-registered for Algebra",
        ),
        ("audit_log.exported", {"count": 12}, "12 entries"),
        ("audit_log.exported", {"count": 1}, "1 entry"),
        (
            "audit_log.exported",
            {"count": 12, "scope_label": "Cohort A"},
            "Cohort A: 12 entries",
        ),
        (
            "audit_log.exported",
            {"count": 12, "filters": "Who: Orla Admin"},
            "12 entries, filtered by Who: Orla Admin",
        ),
        ("registration.reactivated", {"course": "Algebra"}, "Algebra"),
        (
            "registration.reactivated",
            {"course": "Algebra", "self_service": True},
            "Algebra (self-registered)",
        ),
        (
            "registration.added",
            {"course": "Algebra", "rule": "Grade 10s"},
            "Algebra by rule Grade 10s",
        ),
        (
            "registration.deactivated",
            {"course": "Algebra", "rule": "Grade 10s", "self_service": True},
            "Algebra (self-registered)",
        ),
        (
            "application.approved",
            {"from": "submitted", "to": "approved"},
            "From submitted to approved",
        ),
        (
            "application.rejected",
            {"from": "submitted", "to": "rejected"},
            "From submitted to rejected",
        ),
        (
            "application.rejected",
            {
                "from": "submitted",
                "to": "rejected",
                "from_label": "Waiting for review",
                "to_label": "Declined",
            },
            "From Waiting for review to Declined",
        ),
        (
            "role.assigned",
            {"role": "cohort_admin", "role_label": "Cohort admin", "scope": "Cohort A"},
            "Cohort admin on Cohort A",
        ),
        (
            "role.deactivated",
            {"role": "retired_role", "scope": "Cohort A"},
            "retired_role on Cohort A",
        ),
        (
            "role.removed",
            {"role": "cohort_admin", "role_label": "Cohort admin", "scope": "Cohort A"},
            "Cohort admin on Cohort A",
        ),
    ],
)
def test_membership_actions_describe_themselves_from_their_details(
    mock_site_context, action, details, expected
):
    entry = AuditLogEntryFactory(action=action, details=details)

    assert entry.description == expected


@pytest.mark.django_db
def test_record_entry_accepts_an_extra_action_from_settings(mock_site_context):
    organisation = OrganisationFactory()

    with override_settings(AUDIT_LOG_EXTRA_ACTIONS={"invoice.sent": "Invoice sent"}):
        entry = record_entry(
            action="invoice.sent",
            actor=None,
            target=organisation,
            target_label=organisation.name,
            organisation=organisation,
        )
        label = get_audit_action("invoice.sent").label

    assert (entry.action, label) == ("invoice.sent", "Invoice sent")


def test_an_fls_code_wins_a_collision_with_an_extra_code():
    with override_settings(AUDIT_LOG_EXTRA_ACTIONS={"cohort.created": "Mine"}):
        label = get_audit_action("cohort.created").label

    assert label == "Cohort created"


def test_the_registry_is_built_once_per_value_of_the_setting():
    assert audit_actions() is audit_actions()
    with override_settings(AUDIT_LOG_EXTRA_ACTIONS={"invoice.sent": "Invoice sent"}):
        extended = audit_actions()

    assert extended is not audit_actions()
    assert "invoice.sent" not in audit_actions()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("code", "details", "expected"),
    [
        ("course.paused", {"planned_resume_on": "2026-03-20"}, "Until 20 Mar 2026"),
        ("course.paused", {"planned_resume_on": "2027-03-03"}, "Until 3 Mar 2027"),
        ("course.paused", {"planned_resume_on": None}, "No planned resume"),
        ("course.resumed", {"shift_days": 1}, "Deadlines moved by 1 day"),
        ("course.resumed", {"shift_days": 4}, "Deadlines moved by 4 days"),
        (
            "deadline.extended",
            {"target_kind": "collection_item", "collection_item": "Week 1", "days": 3},
            "Week 1 +3 days",
        ),
        (
            "deadline.extended",
            {"target_kind": "time_limit", "collection_item": None, "days": 1},
            "Course time limit +1 day",
        ),
        (
            "deadline.extended",
            {"target_kind": "course", "collection_item": None, "days": 5},
            "Whole course +5 days",
        ),
        (
            "deadline.revoked",
            {"target_kind": "collection_item", "collection_item": "Week 1", "days": 3},
            "Week 1 -3 days",
        ),
        (
            "deadline.revoked",
            {"target_kind": "time_limit", "collection_item": None, "days": 1},
            "Course time limit -1 day",
        ),
        (
            "deadline_override.created",
            {
                "collection_item": "Week 1",
                "value_before": None,
                "value_after": "fixed:2026-03-20",
            },
            "Week 1: Default \u2192 20 Mar 2026",
        ),
        (
            "deadline_override.changed",
            {
                "collection_item": None,
                "value_before": "relative:14",
                "value_after": "fixed:2026-03-20T09:30",
            },
            "Time limit: 14 days after registration \u2192 20 Mar 2026, 09:30 UTC",
        ),
        (
            "deadline_override.changed",
            {
                "collection_item": "Week 1",
                "value_before": "none",
                "value_after": "relative:14T17:00",
            },
            "Week 1: No deadline \u2192 14 days after registration, 17:00 UTC",
        ),
        (
            "deadline_override.deleted",
            {
                "collection_item": "Week 1",
                "value_before": "none",
                "value_after": None,
            },
            "Week 1: No deadline \u2192 Default",
        ),
    ],
)
# The expected strings are English: the month name and the day plural follow
# the active language.
@translation.override("en")
def test_course_progress_actions_describe_their_details(
    mock_site_context, code, details, expected
):
    entry = AuditLogEntryFactory.build(action=code, details=details)

    assert get_audit_action(code).describe(entry) == expected


@pytest.mark.django_db
@translation.override("en")
def test_deleted_deadline_override_reads_default_not_none(mock_site_context):
    """A removed override reads "Default", the dialog's own word. The History used
    to print the literal "None", which looked like a code value and was easy to
    confuse with "No deadline"."""
    entry = AuditLogEntryFactory.build(
        action="deadline_override.deleted",
        details={
            "collection_item": "Knowledge Check",
            "value_before": "fixed:2027-01-05",
            "value_after": None,
        },
    )

    description = get_audit_action("deadline_override.deleted").describe(entry)

    assert description == "Knowledge Check: 5 Jan 2027 \u2192 Default"


def test_question_viewed_is_registered_under_other() -> None:
    action = get_audit_action("question.viewed")

    assert (action.label, action.group) == ("Question detail viewed", "Other")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("details", "expected"),
    [
        (
            {
                "surface": "preview",
                "forms": [{"id": "1", "title": "Safety quiz"}],
            },
            "Course preview: Safety quiz",
        ),
        (
            {
                "surface": "cohort_report",
                "forms": [
                    {"id": "1", "title": "Quiz A"},
                    {"id": "2", "title": "Quiz B"},
                ],
            },
            "Cohort report: Quiz A, Quiz B",
        ),
        ({"surface": "attempt_review", "forms": []}, "Attempt review"),
        (
            {"surface": "form_answers", "forms": [{"id": "1", "title": "Intake"}]},
            "Form answers: Intake",
        ),
        (
            {
                "surface": "form_answers",
                "forms": [{"id": "1", "title": "Intake Survey"}],
                "file": {"id": "9", "name": "certificate.pdf"},
            },
            "Form answers: Intake Survey, downloaded certificate.pdf",
        ),
        (
            {
                "surface": "form_answers",
                "forms": [{"id": "1", "title": "Intake Survey"}],
                "file": "certificate.pdf",
            },
            "Form answers: Intake Survey",
        ),
        (
            {
                "surface": "form_answers",
                "forms": [{"id": "1", "title": "Intake Survey"}],
                "file": {"id": "9"},
            },
            "Form answers: Intake Survey",
        ),
        ({"surface": "unknown", "forms": "not a list"}, ""),
        ({"forms": [{"id": "1"}, "stray"]}, ""),
    ],
)
def test_question_viewed_describes_its_surface_and_form_titles(
    mock_site_context: object, details: dict[str, object], expected: str
) -> None:
    entry = AuditLogEntryFactory.build(action="question.viewed", details=details)

    assert get_audit_action("question.viewed").describe(entry) == expected


@pytest.mark.django_db
@pytest.mark.parametrize("code", ["learner.removed", "user.deleted"])
@pytest.mark.parametrize(
    ("details", "expected"),
    [
        (
            {"counts": {"course progress records": 2, "learners": 1}},
            "Erased: course progress records (2), learners (1)",
        ),
        (
            {"counts": {"users": 1}, "unlinked": {"anonymous applicants": 3}},
            "Erased: users (1). Found by email address: anonymous applicants (3)",
        ),
        ({"counts": {"users": 1}, "unlinked": {}}, "Erased: users (1)"),
        ({}, ""),
    ],
)
def test_force_delete_describes_how_many_of_each_record_it_erased(
    code: str, details: dict[str, object], expected: str
) -> None:
    entry = AuditLogEntryFactory.build(action=code, details=details)

    action = get_audit_action(code)
    assert action.describe is not None
    assert action.describe(entry) == expected


def test_mark_moderated_is_registered_under_other() -> None:
    action = get_audit_action("mark.moderated")

    assert (action.label, action.group) == ("Quiz mark moderated", "Other")


@pytest.mark.django_db
def test_mark_moderated_describes_the_question_and_both_marks() -> None:
    entry = AuditLogEntryFactory.build(
        action="mark.moderated",
        details={
            "question_number": 3,
            "form_title": "Quiz X",
            "attempt_number": 2,
            "new_mark": True,
            "system_mark": False,
        },
    )

    assert get_audit_action("mark.moderated").describe(entry) == (
        "Question 3 of Quiz X, attempt 2: marked correct (system: incorrect)"
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("count", "expected"),
    [(1, "1 extra attempt at Quiz X"), (3, "3 extra attempts at Quiz X")],
)
def test_extra_attempts_given_describes_the_count_and_the_quiz(
    mock_site_context: object, count: int, expected: str
) -> None:
    entry = AuditLogEntryFactory.build(
        action="extra_attempts.given",
        details={"count": count, "quiz_title": "Quiz X"},
    )

    assert get_audit_action("extra_attempts.given").describe(entry) == expected


@pytest.mark.django_db
def test_extra_attempts_given_mentions_an_ended_wait(
    mock_site_context: object,
) -> None:
    entry = AuditLogEntryFactory.build(
        action="extra_attempts.given",
        details={"count": 1, "quiz_title": "Quiz X", "start_now": True},
    )

    assert get_audit_action("extra_attempts.given").describe(entry) == (
        "1 extra attempt at Quiz X, ending the wait before the next attempt"
    )


@pytest.mark.django_db
def test_extra_attempts_revoked_describes_the_count_and_the_quiz(
    mock_site_context: object,
) -> None:
    entry = AuditLogEntryFactory.build(
        action="extra_attempts.revoked",
        details={"count": 2, "quiz_title": "Quiz X"},
    )

    assert get_audit_action("extra_attempts.revoked").describe(entry) == (
        "2 extra attempts at Quiz X"
    )


def test_organisation_changed_is_registered_under_organisation_settings() -> None:
    action = get_audit_action("organisation.changed")

    assert (action.label, action.group) == (
        "Organisation settings changed",
        "Organisation settings",
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        (
            [{"field": "bio", "label": "Bio", "old": "Old", "new": "New"}],
            "Bio changed from Old to New",
        ),
        (
            [{"field": "bio", "label": "Bio", "old": "", "new": "New"}],
            "Bio changed from (empty) to New",
        ),
        (
            [{"field": "logo", "label": "Logo for light backgrounds", "change": "set"}],
            "Logo for light backgrounds set",
        ),
        (
            [
                {
                    "field": "logo_on_dark",
                    "label": "Logo for dark backgrounds",
                    "change": "cleared",
                }
            ],
            "Logo for dark backgrounds cleared",
        ),
    ],
)
def test_organisation_changed_describes_each_changed_field(
    mock_site_context: object, fields: list[dict[str, str]], expected: str
) -> None:
    entry = AuditLogEntryFactory.build(
        action="organisation.changed", details={"fields": fields}
    )

    assert get_audit_action("organisation.changed").describe(entry) == expected


def test_messaging_config_changed_is_registered_under_messaging_settings() -> None:
    action = get_audit_action("messaging_config.changed")

    assert (action.label, action.group) == (
        "Messaging settings changed",
        "Messaging settings",
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("flags", "expected"),
    [
        (
            [
                {
                    "flag": "learner_to_educator",
                    "label": "Learners can message their educators",
                    "old": "inherit",
                    "new": "open",
                }
            ],
            "Learners can message their educators: from Use default to Open",
        ),
        (
            [
                {"flag": "a", "label": "First", "old": "open", "new": "closed"},
                {"flag": "b", "label": "Second", "old": "closed", "new": "inherit"},
            ],
            "First: from Open to Closed; Second: from Closed to Use default",
        ),
    ],
)
def test_messaging_config_changed_describes_each_changed_flag(
    mock_site_context: object, flags: list[dict[str, str]], expected: str
) -> None:
    entry = AuditLogEntryFactory.build(
        action="messaging_config.changed",
        details={"owner": "organisation", "flags": flags},
    )

    assert get_audit_action("messaging_config.changed").describe(entry) == expected


def test_record_created_is_registered_under_other() -> None:
    action = get_audit_action("record.created")

    assert (action.label, action.group) == ("Record created", "Other")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("details", "expected"),
    [
        (
            {"fields": [{"field": "name", "label": "Name"}]},
            "Name",
        ),
        (
            {
                "via": "django_admin",
                "fields": [
                    {"field": "name", "label": "Name"},
                    {"field": "colour", "label": "Colour"},
                ],
            },
            "Name; Colour in the Django admin",
        ),
        (
            {"fields": [{"field": "name", "label": "Name", "new": "Sprocket"}]},
            "Name set to Sprocket",
        ),
        (
            {"fields": [{"field": "name", "label": "Name", "old": "A", "new": "B"}]},
            "Name changed from A to B",
        ),
    ],
)
def test_record_created_describes_each_field_and_where_it_was_made(
    mock_site_context: object, details: dict[str, object], expected: str
) -> None:
    entry = AuditLogEntryFactory.build(action="record.created", details=details)

    assert entry.description == expected


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (True, "Is staff set to True"),
        (False, "Is staff set to False"),
        (0, "Is staff set to 0"),
        (None, "Is staff set to (empty)"),
        ("", "Is staff set to (empty)"),
        ("hi", "Is staff set to hi"),
    ],
)
def test_record_created_shows_the_value_stored_for_a_field(
    mock_site_context: object, value: object, expected: str
) -> None:
    """An add entry stores `value`, which used to be dropped, leaving the label alone."""
    entry = AuditLogEntryFactory.build(
        action="record.created",
        details={
            "fields": [{"field": "is_staff", "label": "Is staff", "value": value}]
        },
    )

    assert entry.description == expected


def test_record_changed_and_deleted_are_registered_under_other() -> None:
    labels = {
        code: (get_audit_action(code).label, get_audit_action(code).group)
        for code in ("record.changed", "record.deleted")
    }

    assert labels == {
        "record.changed": ("Record changed", "Other"),
        "record.deleted": ("Record deleted", "Other"),
    }


@pytest.mark.django_db
def test_record_changed_describes_fields_and_inline_changes(
    mock_site_context: object,
) -> None:
    entry = AuditLogEntryFactory.build(
        action="record.changed",
        details={
            "via": "django_admin",
            "fields": [{"field": "name", "label": "Name"}],
            "inlines": [{"model": "widget part", "change": "added", "label": "Cog"}],
        },
    )

    assert entry.description == "Name; widget part added: Cog in the Django admin"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        (False, True, "Is staff changed from False to True in the Django admin"),
        (0, 5, "Is staff changed from 0 to 5 in the Django admin"),
        (None, "x", "Is staff changed from (empty) to x in the Django admin"),
        ("", "x", "Is staff changed from (empty) to x in the Django admin"),
    ],
)
def test_record_changed_shows_false_and_zero_values_not_as_empty(
    mock_site_context: object, old: object, new: object, expected: str
) -> None:
    """A stored False or 0 used to read as "(empty)"; only None and "" do."""
    entry = AuditLogEntryFactory.build(
        action="record.changed",
        details={
            "via": "django_admin",
            "fields": [
                {"field": "is_staff", "label": "Is staff", "old": old, "new": new}
            ],
            "inlines": [],
        },
    )

    assert entry.description == expected


@pytest.mark.django_db
def test_record_deleted_names_the_model_and_where_it_was_made(
    mock_site_context: object,
) -> None:
    entry = AuditLogEntryFactory.build(
        action="record.deleted",
        details={"via": "django_admin", "model": "widget"},
    )

    assert entry.description == "widget deleted in the Django admin"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("details", "expected"),
    [
        ({"count": 1}, "1 row"),
        ({"count": 4, "via": "django_admin"}, "4 rows in the Django admin"),
        (
            {
                "count": 2,
                "filters": {"colour": "red", "size": "s"},
                "search": True,
                "via": "django_admin",
            },
            "2 rows, filtered by colour=red, size=s, with a search in the Django admin",
        ),
        (
            {
                "count": 3,
                "filters": {"is_staff__exact": "1"},
                "filter_labels": [
                    {"label": "Is staff", "value": "Yes"},
                    {"label": "Active", "value": "No"},
                ],
                "via": "django_admin",
            },
            "3 rows, filtered by Is staff: Yes, Active: No in the Django admin",
        ),
    ],
)
def test_record_exported_describes_the_rows_filters_and_search(
    mock_site_context: object, details: dict[str, object], expected: str
) -> None:
    entry = AuditLogEntryFactory.build(action="record.exported", details=details)

    assert entry.description == expected


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("surface", "expected"),
    [
        ("educator_interface", "From the educator interface"),
        ("django_admin", "From the Django admin"),
    ],
)
def test_report_exported_says_which_surface_the_download_came_from(
    mock_site_context: object, surface: str, expected: str
) -> None:
    entry = AuditLogEntryFactory.build(
        action="report.exported", details={"surface": surface}
    )

    assert entry.description == expected


@pytest.mark.django_db
def test_report_actions_carry_their_labels(mock_site_context: object) -> None:
    labels = {code: action.label for code, action in audit_actions().items()}

    assert labels["report.created"] == "Cohort report created"
    assert labels["report.exported"] == "Cohort report exported"


def test_organisation_renamed_is_registered_under_organisation_settings() -> None:
    action = get_audit_action("organisation.renamed")

    assert (action.label, action.group) == (
        "Organisation renamed",
        "Organisation settings",
    )


@pytest.mark.django_db
def test_organisation_renamed_describes_the_old_and_new_name(
    mock_site_context: object,
) -> None:
    entry = AuditLogEntryFactory.build(
        action="organisation.renamed", details={"old": "A", "new": "B"}
    )

    assert get_audit_action("organisation.renamed").describe(entry) == "From A to B"


def test_content_comment_replied_is_registered_under_content_comments() -> None:
    action = get_audit_action("content_comment.replied")

    assert (action.label, action.group) == (
        "Content comment replied to",
        "Content comments",
    )


@pytest.mark.parametrize(
    ("code", "label"),
    [
        ("content_comment.resolved", "Content comment resolved"),
        ("content_comment.reopened", "Content comment reopened"),
    ],
)
def test_content_comment_status_changes_are_registered_under_content_comments(
    code: str, label: str
) -> None:
    action = get_audit_action(code)

    assert (action.label, action.group, action.describe is not None) == (
        label,
        "Content comments",
        True,
    )
