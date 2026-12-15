# Reference implementations: deadline reminders, overdue notices, "missed" events

Spec: deadlines-5-reminders. Extends section (e) of `spec_dd/1. next/deadlines/research_lms_deadlines_landscape.md`
(SuccessFactors "Learning Expiration" + "Reminder Period", Docebo one-notification-per-reminder, Moodle
Enrolment Timer, TalentLMS "Expired" label). That is not repeated here.

Evidence note: several source repositories (Moodle, edx-platform GitHub pages) could not be fetched in this
run, so data-model claims are marked **documented**, **inferred** or **not found**. Each system's own terms
are kept and attributed.

## 1. Moodle core (`mod_assign`)

- **What it does (documented).** Three student notifications plus a teacher notice: "Assignments due in 7 days"
  (7 days before, added in 4.5), "Assignment due soon" (48 hours before; if the assignment is created with
  under 48 hours left it is sent as soon as possible, tracker MDL-79716), "Assignment overdue" (student has not
  submitted at the due date), and for teachers an "Assignment notifications (submission overdue)" that is
  configured in the assignment settings. Source: https://docs.moodle.org/503/en/Notifications
- **Job design (documented via tracker search).** A scheduled task "Notify user of an approaching assignment due
  date" runs every two hours on a random minute. It is a two-stage pattern: a queueing scheduled task
  (`\mod_assign\task\queue_all_assignment_due_soon_notification_tasks`) finds assignments whose due date falls
  in the window and queues one adhoc task per assignment, which then notifies each user. Offsets are fixed in
  code (48h, 7 days), not configurable per site; users only toggle channels per notification type in their
  preferences. Sources: https://tracker-old.moodle.org/browse/MDL-79716 , https://tracker-old.moodle.org/browse/MDL-79733
- **Duplicates.** Not documented in what was reachable. The window-based design (only select assignments whose
  due date is inside the next N hours, run every 2h) relies on the window being narrower than the run period
  overlap plus per-assignment adhoc tasks; the exact "already sent" check was **not found**.
- **Moved date / extensions (documented bug).** MDL-85113: due soon and overdue notifications ignored extensions
  granted to students, so they kept reminding on the base date. MDL-79734/MDL-79733 testers found the task does pick up
  group and user overrides. Sources: https://tracker-old.moodle.org/browse/MDL-85113 , https://tracker-old.moodle.org/browse/MDL-79734
- **Suspended users.** MDL-84691: the queue failed for inactive (suspended) users; the fix skips them before
  queuing. Direct analogue of "skip a paused registration". Source: https://tracker-old.moodle.org/browse/MDL-84691
- **Copy / avoid.** Copy: the two-stage queue-then-notify split (maps to FLS's small tasks under
  `WORKER_MAX_TASK_SECONDS`), skipping inactive recipients before queuing, and the "created inside the window,
  send now" edge case (FLS needs a rule for a deadline set less than the first offset away). Avoid: reminders
  computed from the base date rather than the effective date (MDL-85113), and fixed offsets with no setting.

## 2. Moodle `local_reminders` (third-party, calendar events)

- **What it does (documented).** Emails reminders for calendar events (course, user, group, site, activity
  open/close). Default schedule 1, 3 and 7 days in advance, customisable; reminder interval can be set per
  activity instance (v2.1); open and close reminders can be sent for both, only opening, or only closing
  (decoupled in v2.6). It runs from a cron task (default 15 minutes; `$plugin->cron` in `version.php`).
  Sources: https://docs.moodle.org/503/en/admin/setting/local_reminders , https://docs.moodle.org/en/Event_reminders ,
  https://github.com/isuru89/moodle-local_reminders
- **Offsets.** One setting holds the whole list of offsets (one rule, several offsets), not one rule per offset.
- **Sent record.** **Not found.** The changelog mentions an "additional cron task to clean old reminder data"
  (v2.0), which implies it stores reminder data and purges it; the schema is in `db/install.xml`, unread.
- **Duplicates (documented via changelog).** History is a list of dedupe bugs: duplicates for users with two or
  more roles in a course (#149, v2.6), recurring events (v2.7.3), legacy cron duplication (v2.2.2). Lesson:
  duplicates come from the recipient being reachable by several routes, so dedupe on (recipient, event, offset),
  not per route.
- **Copy / avoid.** Copy: one setting with a list of offsets, a purge task for old sent rows. Avoid: relying on
  run cadence alone to avoid duplicates.

## 3. Open edX `schedules` app and `edx-ace`

- **What it does (documented).** Each enrollment has a one-to-one `Schedule` with `start_date`,
  `upgrade_deadline` and `active`; `ScheduleExperience` (`default` = Recurring Nudge and Upgrade Reminder,
  `course_updates` = Course Updates); `ScheduleConfig` is a per-site switch with separate enqueue and deliver
  flags per message type. Resolvers (`RecurringNudgeResolver`, `UpgradeReminderResolver`, `CourseUpdateResolver`,
  `CourseNextSectionUpdate`) select schedules whose date field equals today plus a day offset; the "next
  section" message looks for a due date of yesterday. Source:
  https://docs.openedx.org/projects/edx-platform/en/ulmo/references/docstrings/openedx/openedx.core.djangoapps.schedules.html
- **Job design (documented).** Management commands (`send_recurring_nudge`, `send_upgrade_reminder`,
  `send_course_update`) are run **once a day per Site** from an external cron (Tutor plugin: K8s CronJob, default
  10am); they fan out to **24 bins** (`user_id % 24`), one Celery subtask per bin, and the resolver `send`
  enqueues one task per message. `--date` overrides "today"; `--override-recipient-email` is a testing aid.
  Sources: same page; https://libraries.io/pypi/tutor-contrib-nudge/18.0.0 ; https://discuss.openedx.org/t/how-to-enable-weekly-highlight-emails/1023
- **Duplicates.** There is **no sent log**. Once-only is achieved by exact-day matching: a schedule matches
  only on the single day `date + offset == today`, and the command runs once a day. Missing a day means a
  missed reminder; running twice means a duplicate (inferred).
- **Moved date.** The date is the anchor and schedules are rewritten when it moves
  (`update_schedules_on_course_start_changed` updates `start_date` and `upgrade_deadline`;
  `reset_self_paced_schedule` for self-paced resets), so the reminder follows automatically.
- **Copy / avoid.** Copy: per-site switch, a `--date` override (FLS tests inject `now`), binning to bound task
  size (FLS's equivalent is small tasks per site/course), one message per learner covering several courses.
  Avoid: exact-day matching with no sent record. The idea's "safe to run late, twice or not at all" is the
  opposite property, and needs a sent record.

## 4. Canvas LMS

- **What exists (documented, university KBs).** Account notification preferences with "Due Date" and "Grading
  Policies" categories, defaulting to weekly digest; course-level preferences override account-wide; guides warn
  that switching everything off makes students miss due dates. Canvas sends "Due Date" notices when a due date
  is changed, not a timed "due in N hours" reminder; the "Upcoming Assignments" to-do/calendar is pull, not push.
  Sources: https://www.kb.indiana.edu/d/bfdl , https://support.canvas.fsu.edu/kb/article/923 , https://sjsu.edu/cfeti/teaching-resources/software/canvas/student-resources/canvas-notifications-default-settings.php
- **Job design.** Delayed::Job internals not verified in this run. **Not found.**
- **Copy / avoid.** Copy: per-category user preference with a digest option, and a notice on a date *change*
  (relevant to extensions: the learner is told their new date, which spec 3 owns). Avoid: relying on a weekly
  digest default for time-sensitive items, which is the gap the landscape note already records.

## 5. Docebo

- **Notifications (documented).** A notification that fires for enrolled-not-completed courses, including
  expired or overdue enrolments, with time trigger "Every" (manual). Offsets are one notification per offset
  (existing finding). Source: https://help.docebo.com/hc/en-us/articles/360020124479
- **Webhooks (documented).** Events are `course.enrollment.created`, `.updated`, `.completed`, `.deleted`,
  `.updatedbyadmin`; no overdue or deadline-missed webhook. A completed status fires `.completed` rather than
  `.updated`. Limits of ten enabled webhooks and eight events per webhook. Overdue detection is therefore
  notification-only or API polling (sortable by deadline). Sources: https://developer.docebo.com/docs/webhooks-events ,
  https://docs.stackone.com/connectors/docebo/guides/webhook-setup
- **Copy / avoid.** So the `deadline.missed` webhook is a differentiator, not an industry norm. Avoid
  Docebo's per-offset rules and manual-only trigger.

## 6. SAP SuccessFactors, Cornerstone, TalentLMS, LearnDash/LifterLMS

- **SuccessFactors**: covered in the landscape note (one process with a threshold window and a repeat
  "Reminder Period", manager as per-item checkbox). Not extended.
- **Cornerstone**: no open documentation found.
- **TalentLMS (documented).** Notifications are event-triggered, with reminder options such as "X hours after
  course acquisition", and a **History tab and a Pending tab** that show sent and queued notifications. No
  documented "before due" or "overdue" trigger and no webhook mentioned. Sources:
  https://help.talentlms.com/hc/en-us/articles/9651467365916 , https://help.talentlms.com/hc/en-us/articles/9651467334044
  Worth copying: a visible history of what was sent, which answers the Docebo "failed silently, no log" complaint.
- **LearnDash / LifterLMS**: not researched to a usable level in this run; **not found**.
- **Adobe Learning Manager (adjacent, found in results).** Has multi-level escalation notifications for managers
  and a webhook usage guide. Not read in depth. https://elearning.adobe.com/2018/11/set-multi-level-escalation-notifications-captivate-prime

## 7. "Missed / overdue" webhooks across LMSs

- Docebo: none (above). LearnUpon: v2 webhooks cover user actions (`user_created`, `course_enrollment`,
  `course_completion`), no overdue event found (https://docs.learnupon.com/webhooks/v2/). Thinkific: nothing
  found. Moodle: none core; the event system fires `\mod_assign\event\...` on user actions only, and time
  passing fires nothing. Conclusion (supported by absence): time-passing events are not offered by the LMSs
  checked, so there is no payload convention to copy; FLS's existing payload convention and once-only rule
  are its own design. Task tools (Asana, ClickUp "due date" automations) were not researched.
- Once-only semantics therefore must come from FLS's own sent record, keyed on the effective deadline.

## 8. Generic Django / reminder patterns

- `django-reminders` (Eldarion) is a "guide users through activities" app; no dedupe model was found in the
  results. https://django-reminders.readthedocs.io/ . `django-notifications-hq` stores notifications, not
  sent logs; nothing found on a `last_reminded` field. Twilio's Django tutorial does no dedupe.
- Pattern from a Ruby gem (mumuki-domain `WithReminders`): `last_reminded_date` updated on send, with a lock
  variant for multi-server safety. Source: https://www.rubydoc.info/gems/mumuki-domain/9.6.0/WithReminders
  A single "last sent" column cannot represent several offsets or a moved date.
- Airtable community advice: keep two markers (claimed, then sent) because one value cannot tell whether the run
  finished; marking before sending trades duplicates for misses. https://community.airtable.com/other-questions-13/how-can-i-prevent-duplicate-reminders-in-a-monthly-airtable-automation-49010

## What this means for the open questions in the idea

1. **Offsets.** Moodle core hard-codes (48h, 7 days), `local_reminders` and SuccessFactors use one setting with a
   list of offsets, Docebo one rule per offset. Evidence supports **one policy field holding a list of offsets**
   (plus fixed due-today and overdue), with fixed defaults.
2. **Sent record.** No surveyed system found keeps a clean (recipient, item, offset, anchor date) log, and
   the ones without it (Open edX exact-day matching, Moodle window matching) are fragile when a run is late or doubled, and
   MDL-85113 shows the bug when the anchor is not the effective date. A unique row per
   (learner/registration, target, category, offset, effective deadline instant) gives once-only by
   construction, makes "safe to run late or twice" true, and **re-arms automatically when an extension changes the
   effective deadline** because the key changes. Add a purge of old rows (`local_reminders` v2.0) and a visible
   history for support (TalentLMS History tab). Claim the row (unique insert) before raising, in the same
   transaction as `raise_notification`, so a crash cannot duplicate (Airtable lesson).
3. **Educator rollup.** Moodle's teacher notice and Adobe's escalation are per-assignment or per-level, SuccessFactors
   per-item checkbox; none rolls up per cohort. Rollup is FLS's own design; there is no precedent to copy.
4. **Several deadlines together.** Open edX's one message listing all of a user's schedules supports one
   notification per learner per sweep per category.
5. **Cheap sweep.** Open edX bins by `user_id % 24`; Moodle queues a task per assignment. Both split work to
   bounded tasks. Skip inactive recipients before queuing (MDL-84691).
6. **Late-created deadline.** Moodle sends "as soon as possible" when created inside the first window; decide the
   same for FLS (send the nearest missed offset once, not all of them).

## Gaps

Moodle `queue_all_...` source and `local_reminders` `install.xml` unread; edx-platform source and README
unreadable (404); Canvas Delayed::Job not verified; Cornerstone, LearnDash/LifterLMS, Thinkific, Asana/ClickUp
not found; the `django-notifications` sent-log question has no source.

status: ok · reason: partial web evidence; gaps listed (source files unreachable, several systems not found)
