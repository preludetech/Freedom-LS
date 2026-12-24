"""The registry of audit actions: the codes an `AuditLogEntry` may carry and
how each one reads."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from functools import cache
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from django.conf import settings

from freedom_ls.audit_log.config import config
from freedom_ls.base.date_display import days_text, display_date
from freedom_ls.site_aware_models.time_zones import site_time_zone

if TYPE_CHECKING:
    from freedom_ls.audit_log.models import AuditLogEntry


#: The headings the audit log's "What" filter groups actions under, in order.
AUDIT_ACTION_GROUPS: tuple[str, ...] = (
    "Learners",
    "Cohort membership",
    "Course registrations",
    "Course progress",
    "Cohorts",
    "Staff and roles",
    "Applications",
    "Organisation settings",
    "Messaging settings",
    "Content comments",
    "Other",
)


def _describe_content_comment(entry: AuditLogEntry) -> str:
    """The title of what the comment is about."""
    anchor = entry.details.get("anchor")
    if isinstance(anchor, dict) and anchor.get("title"):
        return f"On {anchor['title']}"
    return ""


def _describe_comment_export(entry: AuditLogEntry) -> str:
    """The comment count and the filters that narrowed it."""
    count = int(entry.details.get("count", 0))
    parts = [f"{count} {'comment' if count == 1 else 'comments'}"]
    if filters := entry.details.get("filters"):
        parts.append(f"filtered by {filters}")
    return ", ".join(parts)


@dataclass(frozen=True)
class AuditAction:
    """One kind of audited change.

    `code` is a `noun.verb` string. `describe`, when set, renders the entry's
    details line from the entry itself. `group` is the heading the "What"
    filter lists the action under, one of `AUDIT_ACTION_GROUPS`.
    """

    code: str
    label: str
    describe: Callable[[AuditLogEntry], str] | None = None
    group: str = "Other"


_QUESTION_VIEW_SURFACES = {
    "preview": "Course preview",
    "cohort_report": "Cohort report",
    "attempt_review": "Attempt review",
    "form_answers": "Form answers",
}


def _describe_question_view(entry: AuditLogEntry) -> str:
    """Where the question detail was shown and which quizzes it belonged to.

    A download of an uploaded answer file ends with the file name.
    """
    surface = _QUESTION_VIEW_SURFACES.get(str(entry.details.get("surface", "")), "")
    forms = entry.details.get("forms")
    titles = (
        ", ".join(
            str(form["title"])
            for form in forms
            if isinstance(form, dict) and "title" in form
        )
        if isinstance(forms, list)
        else ""
    )
    description = ": ".join(part for part in (surface, titles) if part)
    file_detail = entry.details.get("file")
    if isinstance(file_detail, dict) and file_detail.get("name"):
        download = f"downloaded {file_detail['name']}"
        return f"{description}, {download}" if description else download
    return description


def _describe_content_repo_save(entry: AuditLogEntry) -> str:
    """The branch and commit saved, and the counts of a save that succeeded."""
    details = entry.details
    branch = details.get("branch", "")
    commit = str(details.get("commit", ""))[:7]
    where = f"{branch} at {commit}" if commit else f"{branch}"
    if details.get("outcome") != "succeeded":
        return f"Failed: {where}."
    return (
        f"Succeeded: {where}. {details.get('created_count')} created, "
        f"{details.get('updated_count')} updated, "
        f"{details.get('retired_count')} retired, "
        f"{details.get('unretired_count')} un-retired."
    )


def _mark_word(value: object) -> str:
    return "correct" if value else "incorrect"


def _describe_mark_moderation(entry: AuditLogEntry) -> str:
    """The question, its new mark and the system mark it departs from."""
    details = entry.details
    return (
        f"Question {details.get('question_number')} of {details.get('form_title')}, "
        f"attempt {details.get('attempt_number')}: "
        f"marked {_mark_word(details.get('new_mark'))} "
        f"(system: {_mark_word(details.get('system_mark'))})"
    )


_ADDED_OUTCOMES = {
    "created": "Account created and setup email sent",
    "joined": "Joined the organisation",
}


def _value_text(value: object) -> object:
    """A stored value as it reads in a description: only None and "" are
    "(empty)", so False and 0 keep their own text."""
    return "(empty)" if value is None or value == "" else value


def _field_clauses(details: Mapping[str, object]) -> list[str]:
    """One clause per item of `details["fields"]`: "<label> changed from <old>
    to <new>" when both values were stored, "<label> set to <value>" when only
    a new one, or a `value` (stored on create), was, the label and its `change` when that was stored, the label
    alone otherwise. Each item carries its own label, so this module needs
    nothing from the app that wrote it."""
    fields = details.get("fields")
    if not isinstance(fields, list):
        return []
    clauses: list[str] = []
    for item in fields:
        if not isinstance(item, dict):
            continue
        label = item.get("label", "")
        if "change" in item:
            clauses.append(f"{label} {item['change']}")
        elif "old" in item and "new" in item:
            clauses.append(
                f"{label} changed from {_value_text(item['old'])}"
                f" to {_value_text(item['new'])}"
            )
        elif "new" in item or "value" in item:
            value = item["new"] if "new" in item else item["value"]
            clauses.append(f"{label} set to {_value_text(value)}")
        else:
            clauses.append(str(label))
    return clauses


def _describe_organisation_change(entry: AuditLogEntry) -> str:
    return "; ".join(_field_clauses(entry.details))


def _via_suffix(entry: AuditLogEntry) -> str:
    return " in the Django admin" if entry.details.get("via") == "django_admin" else ""


def _inline_clauses(details: Mapping[str, object]) -> list[str]:
    """One clause per inline row an admin save added, changed or deleted."""
    inlines = details.get("inlines")
    if not isinstance(inlines, list):
        return []
    return [
        f"{item.get('model', '')} {item.get('change', '')}: {item.get('label', '')}"
        for item in inlines
        if isinstance(item, dict)
    ]


def _describe_record_fields(entry: AuditLogEntry) -> str:
    """The fields and inline rows an admin save set or changed, and where it
    was made."""
    clauses = [*_field_clauses(entry.details), *_inline_clauses(entry.details)]
    return "; ".join(clauses) + _via_suffix(entry)


def _describe_record_deleted(entry: AuditLogEntry) -> str:
    return f"{entry.details.get('model', 'Record')} deleted{_via_suffix(entry)}"


_FLAG_CHOICE_LABELS = {"inherit": "Inherit", "open": "Open", "closed": "Closed"}


def _describe_messaging_change(entry: AuditLogEntry) -> str:
    """One clause per changed flag. The entry carries each flag's label so
    this module needs nothing from the app that wrote it."""
    flags = entry.details.get("flags")
    if not isinstance(flags, list):
        return ""
    parts: list[str] = []
    for item in flags:
        if not isinstance(item, dict):
            continue
        old = _FLAG_CHOICE_LABELS.get(str(item.get("old")), str(item.get("old")))
        new = _FLAG_CHOICE_LABELS.get(str(item.get("new")), str(item.get("new")))
        parts.append(f"{item.get('label', '')}: from {old} to {new}")
    return "; ".join(parts)


def _describe_cohort(entry: AuditLogEntry) -> str:
    return str(entry.details.get("cohort", ""))


def _describe_joined_cohort(entry: AuditLogEntry) -> str:
    """The cohort a learner joined in the same change, when there was one,
    or the course a learner's own registration reactivated them for."""
    course = entry.details.get("course")
    if course:
        return f"Self-registered for {course}"
    cohort = entry.details.get("cohort")
    return f"Added to {cohort}" if cohort else ""


def _describe_course(entry: AuditLogEntry) -> str:
    course = str(entry.details.get("course", ""))
    if entry.details.get("self_service"):
        return f"{course} (self-registered)"
    rule = entry.details.get("rule")
    return f"{course} by rule {rule}" if rule else course


def _describe_restart(entry: AuditLogEntry) -> str:
    course = str(entry.details.get("course_title", ""))
    cohort = entry.details.get("cohort_name")
    return f"{course} (earlier run through {cohort})" if cohort else course


def _describe_paused(entry: AuditLogEntry) -> str:
    planned = entry.details.get("planned_resume_on")
    if not planned:
        return "No planned resume"
    return f"Until {display_date(date.fromisoformat(str(planned)))}"


def _describe_resumed(entry: AuditLogEntry) -> str:
    days = int(str(entry.details.get("shift_days", 0)))
    return f"Deadlines moved by {days_text(days)}"


def _extension_target_text(entry: AuditLogEntry) -> str:
    target = entry.details.get("collection_item")
    if not target:
        kind = entry.details.get("target_kind")
        target = "Course time limit" if kind == "time_limit" else "Whole course"
    return str(target)


def _describe_extended(entry: AuditLogEntry) -> str:
    days = int(str(entry.details.get("days", 0)))
    return f"{_extension_target_text(entry)} +{days_text(days)}"


def _describe_revoked(entry: AuditLogEntry) -> str:
    return f"{_extension_target_text(entry)} -{days_text(int(str(entry.details.get('days', 0))))}"


def _site_zone(entry: AuditLogEntry) -> ZoneInfo:
    """The entry's site zone, from `with_site_zone` when the query carried it."""
    if not hasattr(entry, "site_zone_name"):
        return site_time_zone(entry.site)
    return ZoneInfo(entry.site_zone_name or settings.TIME_ZONE)


def _override_value_text(canonical: object, entry: AuditLogEntry) -> str:
    """A stored override value as a person reads it: a date, "N days after registration"
    or "No deadline". `canonical` is `DeadlineValue.canonical()`; None is no override,
    which reads "Inherit", the choice that leaves no override. A set time is a time of day
    in the site's zone, so it names that zone."""
    if not canonical:
        return _FLAG_CHOICE_LABELS["inherit"]
    kind, _, rest = str(canonical).partition(":")
    if kind == "none":
        return "No deadline"
    detail, _, time_text = rest.partition("T")
    if kind == "fixed":
        text = display_date(date.fromisoformat(detail))
        if not time_text:
            return text
        due_at = datetime.fromisoformat(rest).replace(tzinfo=_site_zone(entry))
        return f"{text}, {time_text} {due_at.tzname()}"
    text = f"{days_text(int(detail))} after registration"
    return f"{text}, {time_text} {_site_zone(entry).key}" if time_text else text


def _describe_override(entry: AuditLogEntry) -> str:
    """The item (or the time limit) and its value before and after."""
    details = entry.details
    target = details.get("collection_item") or "Time limit"
    before = _override_value_text(details.get("value_before"), entry)
    after = _override_value_text(details.get("value_after"), entry)
    return f"{target}: {before} \u2192 {after}"


def _describe_extra_attempts(entry: AuditLogEntry) -> str:
    """How many extra attempts were given or revoked, at which quiz."""
    details = entry.details
    count = int(str(details.get("count", 0)))
    noun = "extra attempt" if count == 1 else "extra attempts"
    text = f"{count} {noun} at {details.get('quiz_title', '')}"
    if details.get("start_now"):
        text += ", ending the wait before the next attempt"
    return text


def _describe_move(entry: AuditLogEntry) -> str:
    return f"From {entry.details.get('source', '')} to {entry.details.get('destination', '')}"


def _describe_rename(entry: AuditLogEntry) -> str:
    return f"From {entry.details.get('old', '')} to {entry.details.get('new', '')}"


def _describe_state_change(entry: AuditLogEntry) -> str:
    # The codes stand in for entries written before the labels were stored.
    source = entry.details.get("from_label") or entry.details.get("from", "")
    target = entry.details.get("to_label") or entry.details.get("to", "")
    return f"From {source} to {target}"


def _describe_learner_added(entry: AuditLogEntry) -> str:
    text = _ADDED_OUTCOMES.get(str(entry.details.get("outcome", "")), "")
    cohort = entry.details.get("cohort")
    if cohort:
        text = f"{text}, added to {cohort}" if text else f"Added to {cohort}"
    return text


def _describe_role(entry: AuditLogEntry) -> str:
    # The code stands in for entries written before the label was stored.
    role = entry.details.get("role_label") or entry.details.get("role", "")
    return f"{role} on {entry.details.get('scope', '')}"


def _describe_run_summary(entry: AuditLogEntry) -> str:
    counts = entry.details.get("counts")
    if not isinstance(counts, dict):
        return ""
    return (
        f"{counts.get('changed', 0)} changed, {counts.get('skipped', 0)} skipped, "
        f"{counts.get('failed', 0)} failed"
    )


def _counts_text(counts: object) -> str:
    """Record counts as the force delete confirmation page writes them."""
    if not isinstance(counts, dict):
        return ""
    return ", ".join(f"{name} ({count})" for name, count in counts.items())


def _describe_force_delete(entry: AuditLogEntry) -> str:
    """How many of each kind of record went, with the ones matched by email
    address apart, as no foreign key ties them to the person."""
    erased = _counts_text(entry.details.get("counts"))
    unlinked = _counts_text(entry.details.get("unlinked"))
    parts = [
        f"Erased: {erased}" if erased else "",
        f"Found by email address: {unlinked}" if unlinked else "",
    ]
    return ". ".join(part for part in parts if part)


def _describe_export(entry: AuditLogEntry) -> str:
    """The scope label when the export was one learner's or cohort's
    history, the row count, and the filters that narrowed it."""
    count = int(entry.details.get("count", 0))
    parts = [f"{count} {'entry' if count == 1 else 'entries'}"]
    scope_label = entry.details.get("scope_label")
    if scope_label:
        parts[0] = f"{scope_label}: {parts[0]}"
    filters = entry.details.get("filters")
    if filters:
        parts.append(f"filtered by {filters}")
    return ", ".join(parts)


def _describe_record_export(entry: AuditLogEntry) -> str:
    """The row count, the filters and search that narrowed it, and where it
    was made."""
    count = int(entry.details.get("count", 0))
    parts = [f"{count} {'row' if count == 1 else 'rows'}"]
    filters = entry.details.get("filters")
    labels = entry.details.get("filter_labels")
    if isinstance(labels, list) and labels:
        parts.append(
            "filtered by "
            + ", ".join(f"{item['label']}: {item['value']}" for item in labels)
        )
    elif isinstance(filters, dict) and filters:
        parts.append(
            "filtered by "
            + ", ".join(f"{name}={value}" for name, value in filters.items())
        )
    if entry.details.get("search"):
        parts.append("with a search")
    return ", ".join(parts) + _via_suffix(entry)


def _describe_report_export(entry: AuditLogEntry) -> str:
    if entry.details.get("surface") == "django_admin":
        return "From the Django admin"
    return "From the educator interface"


#: Actions that summarise a bulk run rather than change one object.
SUMMARY_ACTIONS = frozenset({"bulk_action.completed", "import.committed"})

FLS_AUDIT_ACTIONS: tuple[AuditAction, ...] = (
    AuditAction(
        "content_repo_save.completed",
        "Content repo save completed",
        _describe_content_repo_save,
    ),
    AuditAction(
        "learner.added", "Learner added", _describe_learner_added, group="Learners"
    ),
    AuditAction(
        "learner.renamed", "Learner renamed", _describe_rename, group="Learners"
    ),
    AuditAction(
        "learner.email_changed",
        "Learner email changed",
        _describe_rename,
        group="Learners",
    ),
    AuditAction("learner.deactivated", "Learner deactivated", group="Learners"),
    AuditAction(
        "learner.removed",
        "Learner force deleted",
        _describe_force_delete,
        group="Learners",
    ),
    AuditAction(
        "learner.reactivated",
        "Learner reactivated",
        _describe_joined_cohort,
        group="Learners",
    ),
    AuditAction("learner.setup_email_resent", "Setup email resent", group="Learners"),
    AuditAction(
        "cohort_membership.added",
        "Learner added to cohort",
        _describe_cohort,
        group="Cohort membership",
    ),
    AuditAction(
        "cohort_membership.removed",
        "Learner removed from cohort",
        _describe_cohort,
        group="Cohort membership",
    ),
    AuditAction(
        "cohort_membership.moved",
        "Learner moved between cohorts",
        _describe_move,
        group="Cohort membership",
    ),
    AuditAction(
        "registration.added",
        "Learner registered for course",
        _describe_course,
        group="Course registrations",
    ),
    AuditAction(
        "registration.reactivated",
        "Learner course registration reactivated",
        _describe_course,
        group="Course registrations",
    ),
    AuditAction(
        "registration.deactivated",
        "Learner course registration deactivated",
        _describe_course,
        group="Course registrations",
    ),
    AuditAction(
        "registration.restarted",
        "Learner course registration restarted",
        _describe_restart,
        group="Course registrations",
    ),
    AuditAction(
        "course.paused",
        "Course paused",
        _describe_paused,
        group="Course progress",
    ),
    AuditAction(
        "course.resumed",
        "Course resumed",
        _describe_resumed,
        group="Course progress",
    ),
    AuditAction(
        "deadline.extended",
        "Deadline extended",
        _describe_extended,
        group="Course progress",
    ),
    AuditAction(
        "deadline.revoked",
        "Deadline extension revoked",
        _describe_revoked,
        group="Course progress",
    ),
    AuditAction(
        "deadline_override.created",
        "Deadline override created",
        _describe_override,
        group="Course progress",
    ),
    AuditAction(
        "deadline_override.changed",
        "Deadline override changed",
        _describe_override,
        group="Course progress",
    ),
    AuditAction(
        "deadline_override.deleted",
        "Deadline override deleted",
        _describe_override,
        group="Course progress",
    ),
    AuditAction(
        "extra_attempts.given",
        "Extra quiz attempts given",
        _describe_extra_attempts,
        group="Course progress",
    ),
    AuditAction(
        "extra_attempts.revoked",
        "Extra quiz attempts revoked",
        _describe_extra_attempts,
        group="Course progress",
    ),
    AuditAction(
        "organisation.changed",
        "Organisation settings changed",
        _describe_organisation_change,
        group="Organisation settings",
    ),
    AuditAction(
        "organisation.renamed",
        "Organisation renamed",
        _describe_rename,
        group="Organisation settings",
    ),
    AuditAction(
        "messaging_config.changed",
        "Messaging settings changed",
        _describe_messaging_change,
        group="Messaging settings",
    ),
    AuditAction("cohort.created", "Cohort created", group="Cohorts"),
    AuditAction("cohort.renamed", "Cohort renamed", _describe_rename, group="Cohorts"),
    AuditAction("cohort.deactivated", "Cohort deactivated", group="Cohorts"),
    AuditAction("cohort.reactivated", "Cohort reactivated", group="Cohorts"),
    AuditAction("cohort.deleted", "Cohort deleted", group="Cohorts"),
    AuditAction(
        "cohort_registration.added",
        "Cohort registered for course",
        _describe_course,
        group="Cohorts",
    ),
    AuditAction(
        "cohort_registration.reactivated",
        "Cohort course registration reactivated",
        _describe_course,
        group="Cohorts",
    ),
    AuditAction(
        "cohort_registration.deactivated",
        "Cohort course registration deactivated",
        _describe_course,
        group="Cohorts",
    ),
    AuditAction(
        "role.assigned", "Role assigned", _describe_role, group="Staff and roles"
    ),
    AuditAction(
        "role.deactivated", "Role deactivated", _describe_role, group="Staff and roles"
    ),
    AuditAction(
        "role.removed", "Role removed", _describe_role, group="Staff and roles"
    ),
    AuditAction("staff_member.added", "Staff member added", group="Staff and roles"),
    AuditAction(
        "staff_member.deactivated", "Staff member deactivated", group="Staff and roles"
    ),
    AuditAction(
        "staff_member.reactivated", "Staff member reactivated", group="Staff and roles"
    ),
    AuditAction(
        "application.approved",
        "Application approved",
        _describe_state_change,
        group="Applications",
    ),
    AuditAction(
        "application.rejected",
        "Application rejected",
        _describe_state_change,
        group="Applications",
    ),
    AuditAction(
        "bulk_action.completed", "Bulk action completed", _describe_run_summary
    ),
    AuditAction("import.committed", "Import committed", _describe_run_summary),
    AuditAction("conversation.viewed", "Conversation viewed"),
    AuditAction("question.viewed", "Question detail viewed", _describe_question_view),
    AuditAction(
        "mark.moderated",
        "Quiz mark moderated",
        _describe_mark_moderation,
        group="Other",
    ),
    AuditAction(
        "content_comment.created",
        "Content comment created",
        _describe_content_comment,
        group="Content comments",
    ),
    AuditAction(
        "content_comment.replied",
        "Content comment replied to",
        _describe_content_comment,
        group="Content comments",
    ),
    AuditAction(
        "content_comment.resolved",
        "Content comment resolved",
        _describe_content_comment,
        group="Content comments",
    ),
    AuditAction(
        "content_comment.reopened",
        "Content comment reopened",
        _describe_content_comment,
        group="Content comments",
    ),
    AuditAction(
        "content_comment.exported",
        "Content comments exported",
        _describe_comment_export,
        group="Content comments",
    ),
    AuditAction("api_key.issued", "API key issued"),
    AuditAction("api_key.revoked", "API key revoked"),
    AuditAction("audit_log.exported", "Audit log exported", _describe_export),
    AuditAction("user.deleted", "User force deleted", _describe_force_delete),
    AuditAction("record.created", "Record created", _describe_record_fields),
    AuditAction("record.changed", "Record changed", _describe_record_fields),
    AuditAction("record.deleted", "Record deleted", _describe_record_deleted),
    AuditAction("record.exported", "Records exported", _describe_record_export),
    AuditAction("report.created", "Cohort report created", group="Other"),
    AuditAction(
        "report.exported",
        "Cohort report exported",
        _describe_report_export,
        group="Other",
    ),
)


@cache
def _registry(extra: tuple[tuple[str, str], ...]) -> dict[str, AuditAction]:
    actions = {action.code: action for action in FLS_AUDIT_ACTIONS}
    # Downstream-defined actions follow FLS's own, so FLS codes keep their order and win any collision.
    for code, label in extra:
        actions.setdefault(code, AuditAction(code, label))
    return actions


def audit_actions() -> dict[str, AuditAction]:
    """Every registered audit action, FLS's own first. Built once per value
    of the extra-actions setting and shared, so callers must not change it."""
    return _registry(tuple(config.AUDIT_LOG_EXTRA_ACTIONS.items()))


def audit_actions_by_group() -> list[tuple[str, list[AuditAction]]]:
    """Every registered action under its group heading, in
    `AUDIT_ACTION_GROUPS` order; a group with no action is left out."""
    actions = list(audit_actions().values())
    return [
        (group, members)
        for group in AUDIT_ACTION_GROUPS
        if (members := [action for action in actions if action.group == group])
    ]


def validate_action(code: str) -> None:
    """Raise ValueError for a code no registry knows, naming the valid codes."""
    registered = audit_actions()
    if code not in registered:
        valid = ", ".join(sorted(registered))
        raise ValueError(f"Unknown audit action {code!r}. Valid codes: {valid}")


def get_audit_action(code: str) -> AuditAction:
    """The registered action, or a fallback labelled by its code so an entry
    written under a code since removed from the settings still renders."""
    return audit_actions().get(code) or AuditAction(code, code)
