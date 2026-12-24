# Audit log

One append-only record of administrative changes: who did what to which object, when, and why.
Every `AuditLogEntry` names an actor (or none, for the system), an audit action, a target, and the
other objects whose history the change belongs in. The educator interface shows entries on a
learner's and a cohort's History tab and in an organisation's Audit log; the Django admin shows
them read-only.

## Writing an entry

```python
from freedom_ls.audit_log.writer import record_entry

record_entry(
    action="cohort.renamed",
    actor=request.user,
    target=cohort,
    target_label=cohort.name,
    organisation=cohort.organisation,
    reason="",
    details={"old": "Year 9", "new": "Year 10"},
)
```

`record_entry` raises `ValueError` for a code no registry knows and for a reason longer than
`REASON_LENGTH` (500 characters), the longest reason it accepts. The dialog form `panel_framework.forms.ReasonForm` has its own `REASON_LENGTH`, and this one must stay at least as long. It takes the site from the `site`
argument or from the target, never from the request, so it works in a management command or a
background task. It opens no transaction: call it inside the `transaction.atomic()` that makes the
change, and a rolled-back change leaves no entry. Write only when state changed; a no-op writes
nothing.

`subjects` lists the other objects the entry belongs to. A move between cohorts names the learner
as target and both cohorts as subjects, so it shows on all three pages. The labels (`target_label`,
and anything in `details`) are stored at write time and keep reading after the objects are gone or
renamed.

`details` holds ids, labels and counts. Never put tokens, links or email addresses in it beyond the
labels themselves. `learner.email_changed` is the one exception: the change is the address, so its
entry keeps both the old and the new one.

### Bulk runs

A bulk action or an import commit writes one normal entry per changed object and one summary entry,
all sharing a `run_id`:

```python
from uuid import uuid4

from freedom_ls.audit_log.writer import record_entry, record_run_summary

run_id = uuid4()
for learner in changed:
    record_entry(action="learner.deactivated", ..., run_id=run_id)
record_run_summary(
    action="bulk_action.completed",
    run_id=run_id,
    organisation=organisation,
    actor=request.user,
    counts={"changed": 40, "skipped": 2, "failed": 0},
    rows=[("a@example.com", "skipped"), ("b@example.com", "skipped")],
    bulk_action="learner.deactivated",
)
```

`record_run_summary` keeps at most 50 rows and marks `truncated` when it cut some. The organisation
log shows the summary row with a disclosure of its per-object entries; the per-object entries show
on the learner and cohort pages.

## Audit actions

An audit action is a `noun.verb` code with a label, a group and an optional `describe` renderer
that turns an entry's `details` into one line. The noun is what the entry is about, the verb what
happened to it. The group is the heading the audit log's "What" filter lists the action under; an
action a project adds through `AUDIT_LOG_EXTRA_ACTIONS` lands under "Other".

| Code | Label | Group | Target | Other subjects | `details` |
| --- | --- | --- | --- | --- | --- |
| `learner.added` | Learner added | Learners | learner | cohort, if one was given | `outcome` (`created`, `joined`), `cohort` |
| `learner.renamed` | Learner renamed | Learners | learner | | `old`, `new` |
| `learner.email_changed` | Learner email changed | Learners | learner | | `old`, `new`: the address before and after |
| `learner.deactivated` | Learner deactivated | Learners | learner | | |
| `learner.removed` | Learner force deleted | Learners | learner | | `counts` |
| `learner.reactivated` | Learner reactivated | Learners | learner | cohort, if one was given | `cohort`, when adding by email reactivated them into one |
| `learner.setup_email_resent` | Setup email resent | Learners | learner | | |
| `cohort_membership.added` | Learner added to cohort | Cohort membership | learner | cohort | `cohort` |
| `cohort_membership.removed` | Learner removed from cohort | Cohort membership | learner | cohort | `cohort` |
| `cohort_membership.moved` | Learner moved between cohorts | Cohort membership | learner | both cohorts | `source`, `destination`, `move_id` |
| `registration.added` | Learner registered for course | Course registrations | learner | | `course`; `rule`, `rule_id`, when a registration rule did it |
| `registration.reactivated` | Learner course registration reactivated | Course registrations | learner | | `course`; `self_service`, when a self-registration did it; `rule`, `rule_id`, when a registration rule did it |
| `registration.deactivated` | Learner course registration deactivated | Course registrations | learner | | `course`; `rule`, `rule_id`, when a registration rule did it |
| `registration.restarted` | Learner course registration restarted | Course registrations | learner | | `course_id`, `course_title`, `previous_registration_id`, `previous_registration_kind`, `previous_course_progress_id`, `registration_id`; `cohort_id`, `cohort_name`, when the earlier run was a cohort registration |
| `course.paused` | Course paused | Course progress | learner | the course | `planned_resume_on`, when a planned resume was set |
| `course.resumed` | Course resumed | Course progress | learner | the course | `shift_days` |
| `deadline.extended` | Deadline extended | Course progress | learner | the course | `target_kind`, `collection_item`, `days` |
| `deadline.revoked` | Deadline extension revoked | Course progress | learner | the course | `target_kind`, `collection_item`, `days` |
| `deadline_override.created` | Deadline override created | Course progress | learner | the course | `course`, `collection_item` (null for the time limit), `value_before` (null), `value_after` |
| `deadline_override.changed` | Deadline override changed | Course progress | learner | the course | `course`, `collection_item`, `value_before`, `value_after` |
| `deadline_override.deleted` | Deadline override deleted | Course progress | learner | the course | `course`, `collection_item`, `value_before`, `value_after` (null) |
| `extra_attempts.given` | Extra quiz attempts given | Course progress | learner's course run | the learner | `quiz_title`, `collection_item_id`, `count`, `quiz_max_attempts`, `allowance_before`, `allowance_after`, `attempts_used`, `start_now`, `replaced_wait_ends`, `wait_already_ended`; the entry's reason is the giver's reason |
| `extra_attempts.revoked` | Extra quiz attempts revoked | Course progress | learner's course run | the learner | `quiz_title`, `collection_item_id`, `count`, `quiz_max_attempts`, `allowance_before`, `allowance_after`, `attempts_used`, `start_now`, `replaced_wait_ends`, `wait_already_ended`; the entry's reason is the revoker's reason |
| `cohort.created` | Cohort created | Cohorts | cohort | | |
| `cohort.renamed` | Cohort renamed | Cohorts | cohort | | `old`, `new` |
| `cohort.deactivated` | Cohort deactivated | Cohorts | cohort | | |
| `cohort.reactivated` | Cohort reactivated | Cohorts | cohort | | |
| `cohort.deleted` | Cohort deleted | Cohorts | cohort | | |
| `cohort_registration.added` | Cohort registered for course | Cohorts | cohort | | `course` |
| `cohort_registration.reactivated` | Cohort course registration reactivated | Cohorts | cohort | | `course` |
| `cohort_registration.deactivated` | Cohort course registration deactivated | Cohorts | cohort | | `course` |
| `role.assigned` | Role assigned | Staff and roles | user | the object the role is on | `role`, `role_label`, `scope` |
| `role.deactivated` | Role deactivated | Staff and roles | user | the object the role is on | `role`, `role_label`, `scope` |
| `role.removed` | Role removed | Staff and roles | user | the cohort being deleted | `role`, `role_label`, `scope` |
| `staff_member.added` | Staff member added | Staff and roles | staff member | its user | |
| `staff_member.deactivated` | Staff member deactivated | Staff and roles | staff member | its user | |
| `staff_member.reactivated` | Staff member reactivated | Staff and roles | staff member | its user | |
| `application.approved` | Application approved | Applications | application | the course, the applicant `User` | `from`, `to` |
| `application.rejected` | Application rejected | Applications | application | the course, the applicant `User` | `from`, `to` |
| `organisation.changed` | Organisation settings changed | Organisation settings | organisation | | `fields`: one item per changed field with `field`, `label` and either `old` and `new` or `change` (`set` or `cleared`) |
| `organisation.renamed` | Organisation renamed | Organisation settings | organisation | | `old`, `new`: the name before and after |
| `messaging_config.changed` | Messaging settings changed | Messaging settings | messaging_config | | `owner` (`organisation`, `site`), `flags`: one item per changed flag with `flag`, `label`, `old` and `new` (`inherit`, `open` or `closed`) |
| `content_comment.created` | Content comment created | Content comments | the course | | `comment` (pk), `anchor` (`type`, `id`, `title`), `tags`; the comment's text is not copied |
| `content_comment.replied` | Content comment replied to | Content comments | the course | | as `content_comment.created`, with `reply` (pk); the reply's text is not copied |
| `content_comment.resolved` | Content comment resolved | Content comments | the course | | as `content_comment.created`, with `status_change` (pk); the reason is the note, empty on a quiz comment |
| `content_comment.reopened` | Content comment reopened | Content comments | the course | | as `content_comment.resolved`; the reason is the optional note |
| `content_comment.exported` | Content comments exported | Content comments | the site | | `count`, `filters`; the organisation is empty because the list spans organisations |
| `bulk_action.completed` | Bulk action completed | Other | organisation | | `counts`, `rows`, `truncated`, `bulk_action` |
| `import.committed` | Import committed | Other | organisation | | `counts`, `rows`, `truncated` |
| `conversation.viewed` | Conversation viewed | Other | the conversation | the learner | |
| `question.viewed` | Question detail viewed | Other | per surface: the course (`preview`), the cohort (`cohort_report`), the quiz attempt (`attempt_review`), the form sitting (`form_answers`) | the learner (`attempt_review` and `form_answers` only) | `surface` (`preview`, `cohort_report`, `attempt_review`, `form_answers`), `forms` (`id` and `title` of each quiz or form; one for `preview`, `attempt_review` and `form_answers`, every quiz with a question shown for `cohort_report`), `page` (`id`, `number`; `preview` only), `file` (`id`, `name`; a download of an uploaded answer file on `form_answers` only; the description then ends ", downloaded <file name>") |
| `mark.moderated` | Quiz mark moderated | Other | the quiz sitting | the learner | `question_id`, `question_number`, `question_label`, `form_title`, `attempt_number`, `system_mark`, `old_mark`, `new_mark`, `old_score`, `new_score`, `max_score`; the entry's reason is the moderator's reason |
| `audit_log.exported` | Audit log exported | Other | organisation | | `scope` (`organisation`, `learner`, `cohort`), `scope_label`, `count`, `filters` |
| `record.created` | Record created | Other | the added object | from the admin's `audit_subjects` | `via` (`django_admin`), `model`, `fields`: one item per field set, with `field`, `label` and `value` for an allowlisted field |
| `record.changed` | Record changed | Other | the changed object | from the admin's `audit_subjects` | `via`, `model`, `fields`: as for `record.created` with `old` and `new` in place of `value`, `inlines`: one item per inline row, with `model`, `change` (`added`, `changed`, `deleted`) and `label` |
| `record.deleted` | Record deleted | Other | the deleted object | from the admin's `audit_subjects` | `via`, `model` |
| `record.exported` | Records exported | Other | the `Site` | | `via`, `model`, `count`, `filters`, `filter_labels`, `search` |
| `report.created` | Cohort report created | Other | the cohort | | `report_id` |
| `report.exported` | Cohort report exported | Other | the cohort | | `report_id`, `surface` (`educator_interface`, `django_admin`) |
| `user.deleted` | User force deleted | Other | user | the user's learners | `counts`, `unlinked`, `organisations`; the entry has no organisation |

The Target of an entry whose target is not a person names the person subjects too: the target's
label, "for", then each person subject (a `Learner` or `User`) under their current name, or "a deleted
learner" / "a deleted person" once they are gone. A person target shows alone. The History tab and
the CSV export read the same text (`educator_interface/panels/audit_log/targets.py`).

`via` is `django_admin` on every entry the Django admin writes; its description ends "in the Django
admin". The admin stores a changed field's old and new values only for the fields on the admin's
`audit_value_fields`, as display text, and the field's name alone for every other, so a field
holding personal data or a secret never reaches the log. `record.changed` for a password change
names the `password` field with no value. An admin that writes its own entry for a change returns
`True` from `audit_skip_generic`, so the change is not logged twice.
An admin names its target through `audit_target_label`, which defaults to the object's text; `UserAdmin`
overrides it so a user is named by display name, as every other user entry names one, not by email.

A rule's registration entries are written as the system (no actor), with the rule's name in `rule`.

An entry with no organisation is a site-level entry: it targets a row that reaches no organisation
(a webhook endpoint, the site's signup policy, a user, the site's messaging settings) or the `Site`
itself. It shows in every organisation's Audit log to site-level admins only, and on no History tab.

`bulk_action.completed` and `import.committed` are the summary actions; `record_run_summary`
accepts nothing else. `role.deactivated`
is the `is_active` flip done from Members; `role.removed` is a role row deleted along with its
cohort.

`application.approved` and `application.rejected` are the reviewer's decisions, written by
`course_applications.transitions` with the reviewer as actor. The applicant's own submit and
withdraw write no entry, because the audit log records staff actions only. Neither action fires a
webhook.

`audit_log.exported` is written on every CSV export of the organisation's Audit log or a learner's
or cohort's History. It always targets the organisation, so it shows on the organisation's Audit
log and on neither History tab. `scope_label` is the learner's or cohort's name, empty for the
organisation's log. `count` is the number of rows when the request was made, so rows written while
the CSV streams do not change it; the export leaves out its own entry. `filters` is the applied
filters' chip text, joined, and empty when none were applied.
A site-level admin's file also holds site-level rows, but organisation admins read the entry, so
`count` leaves those rows out and `filters` leaves out a Who value that matches only them.

The codes follow the vocabulary in the domain glossary (`claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`,
"Changes"): a glossary noun, then one of its verbs. `tests/invariants/test_vocabulary.py` fails a code that
uses any other word.

### Audit actions and webhook event types

A change has one name. Where a change also fires a webhook, the event type is the same string as
the audit action, with the same label (`freedom_ls/base/webhook_event_types.py`): `learner.added`,
`learner.deactivated`, `learner.reactivated`, `cohort_membership.added`,
`cohort_membership.removed`, `registration.added`, `registration.reactivated`,
`registration.deactivated`, `cohort_registration.added`, `cohort_registration.reactivated` and
`cohort_registration.deactivated`. The learner and membership pairs fire and write in the same
service functions; the learner registration webhooks fire from `LearnerCourseRegistration`'s
`post_save` receiver in `learner_progress`, while the entries are written by the service functions
that save the row.

Two differences remain. `cohort_membership.moved` is one entry but two webhook events,
`cohort_membership.removed` then `cohort_membership.added`, sharing a `move_id`. And a self-
registration fires `registration.added` with no entry, because the audit log records staff
actions only; where it reactivates an inactive registration it undoes
one, so `self_register` writes `registration.reactivated` as the system, with `self_service` in the details. It raises `LearnerDeactivatedError` and writes nothing when staff deactivated the learner.
Renames, a changed learner email, cohort lifecycle, roles, member deactivation and the summary actions fire
no webhook; `user.signed_up` and `course.completed` are webhook-only.

### Adding your own

Register extra codes in settings; the label is what the UI shows:

```python
AUDIT_LOG_EXTRA_ACTIONS = {
    "invoice.sent": "Invoice sent",
    "invoice.voided": "Invoice voided",
}
```

A system check (`freedom_ls_audit_log.E001`) fails when a code collides with an FLS code or is not
lower-case `noun.verb`. An entry written under a code later removed from the setting still renders,
labelled by its code. Extra actions have no `describe` renderer; put what the row should say in
`details` and read it from `entry.details` in your own template.

## Append-only

Three layers refuse changes to existing rows, all raising `AppendOnlyError`:

- `AuditLogEntryQuerySet.update()`, `delete()` and `bulk_update()`, with no exception. Deleting a
  user nulls `actor` through `set_null_by_instance`, which hands the deletion collector the
  entries as instances so it updates them through `sql.UpdateQuery` rather than this queryset; the
  `actor_label` column keeps the entry readable afterwards.
- `AuditLogEntry.save()` on an existing row, and `AuditLogEntry.delete()`.
- The admin, which shows every field read-only and allows no add, change or delete.

This holds against application code only. Nothing stops direct database access, and deleting a user
leaves their name (or email address, where they had no name) in the entries they appear in. The
"Audit log" heading of `docs/product/security-and-data-handling.md` says so.

`AuditLogEntry.objects` is the site-aware manager; `AuditLogEntry.unscoped` reads and writes outside
a request and is the model's `base_manager`, so Django's own internals carry the same guards.

## Retention

Entries are kept until an operator deletes them:

```
uv run manage.py prune_audit_log --older-than 730
uv run manage.py prune_audit_log --dry-run
```

`--older-than` defaults to the `AUDIT_LOG_RETENTION_DAYS` setting. With neither, the command refuses
to run. It deletes through `prune_before(cutoff)`, the queryset's one delete path, in batches of
1,000. Nothing schedules it; `fls_run_housekeeping` does not call it.

## Settings

| Setting | Default | Meaning |
| --- | --- | --- |
| `AUDIT_LOG_EXTRA_ACTIONS` | `{}` | `{code: label}` of a project's own audit actions |
| `AUDIT_LOG_RETENTION_DAYS` | `None` | Default age for `prune_audit_log`; `None` keeps forever |

## Dependencies

`audit_log` imports `accounts`, `base`, `organisations` and `site_aware_models` only. Nothing
below it imports it for the admin. `site_aware_models.audited_admin` holds `AuditedAdminMixin` and
`audited_bulk_change`, and hands every admin change, bulk run and export to the registered
`AdminRecorder`. `AuditLogAppConfig.ready()` registers `AuditAdminRecorder` from `admin_hooks.py`
with `register_admin_recorder`. With no recorder an admin change raises `ImproperlyConfigured`, and
the system check `freedom_ls_site_aware_models.E002` reports it at start-up. The organisation an
entry belongs to comes from `organisations.utils.organisation_of`.
