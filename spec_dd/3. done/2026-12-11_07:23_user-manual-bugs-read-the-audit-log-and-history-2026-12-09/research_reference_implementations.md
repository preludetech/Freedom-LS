# Research: reference implementations for showing the affected user next to a non-user target

Question: how do real products show the affected user in an audit log when the target is an object (quiz, attempt, grade, application)?

Method note: written from knowledge of each product's documented schema, not re-verified page by page in this run. URLs are the canonical docs for each claim.

## Summary table

| System | Data model | Table / export | Stored or resolved |
|---|---|---|---|
| Moodle logstore_standard_log | One target (`target`+`objectid`) plus separate `relateduserid` ("affected user") and `userid` (actor) columns | Report columns: Time, User full name, **Affected user**, Event context, Component, Event name, Description, Origin, IP. Same columns in download | Ids stored; names resolved at display time. Description is built from the event class at render time |
| Canvas Grade Change log | Row per grade change with `grader_id`, `student_id`, `assignment_id`, `course_id` | API/UI show Grader, Student, Assignment, grade before and after. Student is a first-class column | Ids stored, joined at read time; the API returns linked `users` and `courses` side objects |
| Open edX | Tracking-log JSON events (`username`, `context`, `event`), plus per-feature history (`StudentModule` history, `CourseEnrollmentAllowed`). The actor and subject often differ in the event payload (for example instructor tasks carry `student`) | No unified table. Instructor-dashboard task history lists Task, Student/Email, Requester, State | Mixed; usernames are stored inside the event JSON |
| GitHub audit log | Flat event with `actor`, `user` (the affected user), `repo`, `org`, `team`, and others. Several targets can be set at once | Search/export show `actor`, `user`, `repo`, `action` as columns or fields. JSON and CSV export | Names stored as strings (with ids such as `actor_id`, `user_id`), so they survive deletion |
| Google Workspace admin audit | Event has actor, plus parameters. The affected user is a named parameter (`USER_EMAIL`) | Admin log events table: Event description (a sentence naming the user), Actor, Date, IP. The description reads like "Quiz mark of X changed" | Stored as parameters; the description is rendered from them |
| Okta System Log | `actor` (one), `target` (an **array** of typed objects: User, AppInstance, Group). Each has id, type, alternateId, displayName | Console shows a sentence from `displayMessage`. API returns the full array. Filter by `target.id` | Id, alternateId and displayName stored in the event, a snapshot at write time |
| django-auditlog | `LogEntry`: `content_type`, `object_pk`, `object_repr` (a string snapshot), `actor`, `changes` JSON, optional `additional_data` | Admin list shows Resource (object_repr), Action, Actor, Timestamp. There is no affected-user concept; custom code puts it in `additional_data` | `object_repr` is stored; actor is an FK |
| django-simple-history | One history table per model, a copy of the row with `history_user`, `history_type`, `history_date`, `history_change_reason` | Shows the row's own fields, so a learner FK on the row appears as a column. The affected user comes free when the model has a user FK | Row values stored; FK resolved live |
| django-reversion | `Version` rows (`content_type`, `object_id`, `object_repr`, serialized data) grouped by a `Revision` (user, comment, date). One revision can hold many objects | Revision list shows comment, user, date and the objects touched | `object_repr` is stored; user is an FK |
| PaperTrail (Rails) | `versions`: `item_type`, `item_id`, `event`, `whodunnit` (string), `object` and `object_changes` | No UI. Teams add `metadata` columns for the affected user, or use `item_type` plus a lookup | `whodunnit` is stored as a string. Anything else is resolved from the item |

## Per-system notes

### Moodle
- `relateduserid` is a dedicated nullable column on `logstore_standard_log`. Event classes fill it when the subject is a person who is not the actor, such as a graded learner or an enrolled user. The object itself (`objectid`, `target`) stays a single thing.
- The log report shows both user columns side by side. The export keeps them.
- This is the closest match to the problem: one object target plus one affected user, as separate columns, with the user resolved at render time.
- https://docs.moodle.org/en/Logs
- https://moodledev.io/docs/apis/subsystems/logging

### Canvas
- Grade change auditing keeps student and grader as first-class fields. Course, assignment and student are three separate references on one row.
- https://canvas.instructure.com/doc/api/grade_change_log.html
- https://community.canvaslms.com/t5/Canvas-Admin-Blog/Grade-Change-Audit-Logs/ba-p/266456

### Open edX
- There is no single audit table. Tracking logs are free-form JSON, and per-feature histories name the student on the row.
- https://docs.openedx.org/en/latest/developers/references/internal_data_formats/tracking_logs/index.html

### GitHub
- Fields are flat and optional. Whichever apply are filled: `actor`, `user`, `repo`, `team`. The UI search uses qualifiers such as `actor:` and `user:`.
- https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-security-settings-for-your-organization/reviewing-the-audit-log-for-your-organization
- https://docs.github.com/en/enterprise-cloud@latest/admin/monitoring-activity-in-your-enterprise/reviewing-audit-logs-for-your-enterprise/audit-log-events-for-your-enterprise

### Google Workspace
- Parameter list per event, with the description rendered as a sentence.
- https://developers.google.com/workspace/admin/reports/v1/reference/activity-ref-appendix-a/admin-event-names

### Okta
- Actor is one object. Target is an array, so one event can name a user and an app together. Each target carries a `displayName` snapshot.
- https://developer.okta.com/docs/reference/api/system-log/

### django-auditlog, simple-history, reversion, PaperTrail
- All four are single-object loggers (one `content_type` plus `object_id`, or one `item_type` plus `item_id`). None has an affected-user field. They fix this by:
  - putting the learner on the row being versioned (simple-history),
  - free-form extra data (auditlog `additional_data`, PaperTrail metadata),
  - grouping several objects under one revision (reversion).
- https://django-auditlog.readthedocs.io/
- https://django-simple-history.readthedocs.io/
- https://django-reversion.readthedocs.io/
- https://github.com/paper-trail-gem/paper_trail

## Patterns across them

1. Products that name the learner do it with a separate field or column, not by editing the target text. Moodle `relateduserid`, Canvas `student_id`, GitHub `user`, Okta target array.
2. The table shows actor and affected user as distinct cells. Export keeps the same columns. Moodle does this.
3. Id-based systems (Moodle, Canvas) resolve names at display time, so a rename shows up. Snapshot systems (Okta, GitHub, auditlog `object_repr`) store the string, which survives deletion but goes stale.
4. The single-object loggers lack the concept, and that is the gap this bug sits in.

## Most applicable here

- The agreed approach (render from the entry's existing `subjects`, not write into `target_label`) matches Moodle: affected user is a separate reference, resolved at display time. That also fixes old entries, as Moodle does for old logs.
- Moodle and Okta show it in the table as a distinct element. Here that means the person chip next to the object label in the Target cell. Moodle uses a separate column. Okta uses a target list. The Target cell holding both stays inside the four-column layout.
- Okta's rule that several targets can be listed fits entries with more than one learner subject: show each chip, or define the rule for the case where there are several.
- Export: Moodle's download repeats the on-screen columns. The CSV Target text should equal the table text, for example "Capped quiz, extra attempts (Learner Name)".
- Resolve-at-display means a deleted or anonymised learner needs a fallback label. GitHub and Okta avoid this by storing a snapshot. Decide the fallback (for example, a stored subject label if one exists, else "Deleted learner").
- Single rule across kinds: show the learner whenever `subjects` holds a learner and the target is not that learner. This is Moodle's `relateduserid` rule.

status: ok
