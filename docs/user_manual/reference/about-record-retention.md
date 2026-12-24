---
kind: concept
audience:
  - educator
  - admin
source_files:
  - freedom_ls/deployment/housekeeping.py
  - freedom_ls/deployment/management/commands/fls_run_housekeeping.py
  - freedom_ls/mail/config.py
  - freedom_ls/mail/sweeps.py
  - freedom_ls/referral_tracking/config.py
  - freedom_ls/referral_tracking/sweeps.py
  - freedom_ls/learner_management/config.py
  - freedom_ls/learner_management/learner_actions.py
  - freedom_ls/learner_progress/force_delete.py
  - freedom_ls/learner_progress/force_delete_admin.py
  - freedom_ls/learner_progress/admin.py
  - freedom_ls/form_engine/admin.py
  - freedom_ls/form_engine/models.py
  - freedom_ls/audit_log/config.py
  - freedom_ls/audit_log/models.py
  - freedom_ls/audit_log/management/commands/prune_audit_log.py
  - config/settings_prod.py
  - freedom_ls/educator_interface/panels/audit_log/data_tables.py
captured: 66b3c1e3c
---

# About record retention

Understand how long the learning system keeps each kind of record, what removes a record, and
who can.

## Who this is for

- **Educator**: what stays on record when a learner is deactivated or their course is restarted.
- **Administrator**: what is deleted on a schedule, which setting sets each period, and how to
  answer an auditor's question about retention.

## Training records are kept

A learner's training records are kept for as long as the account exists. Nothing deletes them on a
schedule. They include:

- topic and course progress, with the date and time of each step
- every quiz and form attempt, re-sits included, with the paper served, the answers and the score
- course registrations and course runs

In the Admin Panel these records are read only, for every staff member, superusers included.

One thing changes inside an attempt. A form can send a learner down different questions depending
on their answers. When the learner finishes it, the answers to questions off their final path
are removed. The answers on their path are kept.

## What keeps records in place

| Action | What happens to the learner's records |
| --- | --- |
| Deactivating a learner | Everything stays. Only the learner's status changes, and reactivating restores their access. See [How to deactivate a learner](../educator/deactivate-a-learner.md). |
| Restarting a learner's course | The earlier run is kept for the record, readable beside the new one. See [How to read a learner's earlier course run](../educator/read-an-earlier-course-run.md). |
| A deadline ending access | Progress, attempts and the registration are kept. See [How to set a deadline policy](../admin/set-a-deadline-policy.md). |

## Erasing a person

Only a superuser can erase a person's account and the records that hang off it, through force
delete in the Admin Panel. Force delete asks for a reason, and the audit log keeps the reason, who
did it and when. The ordinary delete is turned off for user accounts. See
[How to force delete a user](../admin/force-delete-a-user.md).

## Records deleted on a schedule

Some operational records are deleted on a schedule. The deletion happens each time the server's
housekeeping runs, which the operator schedules at least hourly.

| Record | Kept for | Setting |
| --- | --- | --- |
| A sent email, or one that failed for good, with its delivery history | 30 days after its last delivery attempt | `EMAIL_OUTBOUND_RETENTION_DAYS` |
| The message body of an email that failed for good | 3 days after its last delivery attempt, so an operator can still resend it. The record itself stays for the 30 days above | `EMAIL_FAILED_PAYLOAD_RETENTION_DAYS` |
| A visit through a referral link | 365 days. The link's visit count is a separate number and doesn't go down | `REFERRAL_TRACKING_HIT_RETENTION_DAYS` |
| A marketing touch, recorded for signup attribution | 365 days. A touch that a conversion names is kept | `REFERRAL_TRACKING_TOUCH_RETENTION_DAYS` |
| A finished bulk action or learner import, with its rows | 30 days after it finished | `BULK_RECORD_RETENTION_DAYS` |
| A learner import that was previewed and never confirmed | 24 hours | None: fixed |
| A sign-in session | Until it expires, two weeks after sign-in | `SESSION_COOKIE_AGE` |

Each setting is in days, except the session age. The operator who runs the server sets it, and
it applies to every site on that server. A site can't change it from the Admin Panel.

## Audit log entries

Audit log entries stay until an operator deletes them. Nobody can edit or delete an entry from the
learning system. The operator runs `prune_audit_log` on the server, with `--older-than` and the
age in days, or sets `AUDIT_LOG_RETENTION_DAYS` for it to use. The command deletes only the entries
older than that age. `--dry-run` counts them without deleting. Housekeeping never runs it. After a
prune, the **History starts on** line at the end of the **Audit log** gives the date of the oldest
entry left. See [About audit log entries](about-audit-log-entries.md).

## Related pages

- [How to deactivate a learner](../educator/deactivate-a-learner.md)
- [How to read a learner's earlier course run](../educator/read-an-earlier-course-run.md)
- [How to force delete a user](../admin/force-delete-a-user.md)
- [About audit log entries](about-audit-log-entries.md)
- [About quiz attempt records](about-quiz-attempt-records.md)
