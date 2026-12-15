---
requires_migrations: true
requires_template_review: false
changed_template_paths: []
requires_settings_change: true
changed_settings:
  - DEADLINE_POLICY_DEFAULTS  # hard: only if overridden; freedom_ls_deadlines.E001 enforces it at boot
  - NOTIFICATION_CATEGORIES  # optional: only if overridden; opt in to the four deadline categories
  - WEBHOOK_EVENT_TYPES  # optional: only if overridden; opt in to deadline.missed
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: deadlines-5-reminders

## Breaking changes

A project that overrides `DEADLINE_POLICY_DEFAULTS` must add the new `reminder_days_before` key,
a list of at most 4 distinct whole numbers of at least 1 (FLS's default is `[7, 1]`; `[]` sends
no early reminders). The `freedom_ls_deadlines.E001` system check requires the dict to name every
policy field exactly once, so `manage.py check` fails at boot until the key is added.

Nothing else breaks.

## Manual steps

- Run `manage.py migrate`. It applies `freedom_ls_deadlines.0008_deadlinereminder` (the new
  `DeadlineReminder` table), `freedom_ls_deadlines.0009_reminder_days_before` (a nullable
  `reminder_days_before` column on each deadline config layer),
  `freedom_ls_deadlines.0010_notify_educators_help_text` (new help text on `notify_educators`;
  no schema change) and `freedom_ls_deadlines.0011_pendingeducatorrecount` (the new
  `PendingEducatorRecount` table, which keeps one sweep from queuing the same educator recount
  twice).
- If you override `DEADLINE_POLICY_DEFAULTS`, add `reminder_days_before` (see above), then run
  `manage.py check`.
- If you override `NOTIFICATION_CATEGORIES`, the new FLS categories are opt-in: add the ones you
  want from `freedom_ls.base.notification_categories.FLS_NOTIFICATION_CATEGORIES`
  (`deadline.approaching`, `deadline.due_today`, `deadline.missed` and
  `deadline.learners_missed`). A category left out is skipped silently.
- If you override `WEBHOOK_EVENT_TYPES`, add `("deadline.missed", "Deadline missed")` from
  `freedom_ls.base.webhook_event_types.FLS_WEBHOOK_EVENT_TYPES` to offer the new event.
- Reminders come from `fls_run_housekeeping`, which now runs a deadline reminder sweep, and are
  raised by the task worker. Run housekeeping at least daily (hourly delivers "due today"
  reminders on time) and keep the worker running. No other change is needed.
