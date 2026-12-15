# Research: known complaints about deadline reminders, overdue notices and deadline webhooks

Unit `known_complaints` for the spec `deadlines-5-reminders`. Extends section (e) and implications 9 to 11 of
`spec_dd/1. next/deadlines/research_deadlines_user_sentiment.md`. It does not repeat them: Docebo's
one-notification-per-schedule limit, Canvas's missing reminder, Edinburgh and Sussex notification fatigue, and
MSU's timing judgment call are settled there. Other products' terms stay attributed to their product.

Who: L = learner, A = educator/admin/manager, I = integrator.

## Evidence limits

- Most evidence is vendor community threads and knowledge-base articles. Each is a single report, not a measured rate.
  Search snippets and a Docebo thread were read; the Oracle thread timed out on fetch, so those items rest on
  search-result summaries.
- Nothing was found on punitive overdue wording, on the muting of an LMS bell by educators, or on LMS-specific
  `deadline.missed`-style webhooks. Those rows are marked as gaps, not invented. The webhook rows rest on general
  webhook-delivery practice, not LMS complaints.

## Complaint catalogue

### 1. Reminders after the work is complete
- Who: L and A (managers get the overdue notice for a learner who already finished).
- Evidence: SAP SuccessFactors knowledge-base articles on expiry and overdue notices sent for completed training
  (https://userapps.support.sap.com/sap/support/knowledge/en/2615615 ,
  https://userapps.support.sap.com/sap/support/knowledge/en/3624030). An Oracle thread reports past-due alerts built on
  due-date and status filters still reaching learners who completed
  (https://community.oracle.com/customerconnect/discussion/557640/learning-past-due-reminder-sent-after-completion).
  BizLibrary says reminders continue when the completion was not fully registered or the message fired before
  assignment (https://support.bizlibrary.com/hc/en-us/articles/52205753982740-Continuing-Notifications-After-Completing-Training).
  Workleap sends only to users who have not finished (https://help.workleap.com/en/articles/10283355-reminders-for-uncompleted-courses).
- Rule: re-check completion at the moment of raising, not only when the candidate list was built. A sweep split into
  small tasks must test "incomplete" inside the task that raises the notification, so a completion between scan and
  send suppresses it. The same check guards the educator rollup and the webhook. The idea already settles
  "a completed item never reminds"; add the in-task re-check and a test for completion between scan and send.

### 2. Reminder keeps the old date after an extension
- Who: L (told they are overdue when they are not) and A.
- Evidence: Absorb LMS idea: reminder emails do not follow a pushed-out due date, so learners get incorrect overdue
  emails for courses that are not overdue (https://ideas.absorblms.com/ideas/LMS-I-1079). Docebo
  enrolment-anchored mismatch is already in the sentiment file.
- Rule: key the sent record on the effective deadline value, read at send time, never on a stored copy of the original
  date. A moved date is a new key and re-arms the reminders. The overdue text must quote the effective date. Test:
  extend after "approaching" was sent, and extend after "overdue" was sent.

### 3. Reminders during leave or a pause
- Who: L, and the manager who arranged the leave.
- Evidence: Oracle Fusion Learning thread: an employee on long leave kept getting alerts; setting a suspended status did
  not pause the courses or due dates, and no answer was visible in the results
  (https://community.oracle.com/CustomerConnect/discussion/552744/pausing-the-courses-and-changing-the-due-dates-for-the-employee-on-long-leave).
  Workday handles it with per-learner due date resets, not a pause (https://doc.workday.com/admin-guide/en-us/human-capital-management/learning/learning-enrollments/oyv1565907127465.html).
- Rule: the sweep evaluates pause when run (already settled) and skips the learner in the learner scan, the educator
  rollup and the webhook. Add: nothing is caught up on resume. After resume the date shifts, so the new effective
  deadline gets its own approaching reminder. Do not send "you missed" for dates that passed during the pause.

### 4. Duplicate reminders
- Who: L.
- Evidence: Docebo thread where learners get two reminder emails for one course, with a suspected overlap between an
  enrolment-based "not yet completed" notification and another trigger (https://community.docebo.com/product-q-a-7/duplicate-notifications-for-some-courses-12556).
  An SAP note reports that some "duplicates" were emails missed during a job failure and then sent together
  (https://userapps.support.sap.com/sap/support/knowledge/en/2840667 and the search summary of the same set).
  Articulate users report double completion emails (https://community.articulate.com/discussions/articulate-storyline/storyline-sets-completion-twice-in-lms).
- Rule: one sent record per (learner, collection item or course, category, effective deadline), with a database unique
  constraint so a concurrent or repeated sweep cannot double-send. Create the record and raise the notification in one
  transaction. A late or twice-run sweep is then a no-op. Catch-up after downtime: raise at most the most urgent
  category that is still true (a learner who was never told "approaching" and is now overdue gets "overdue", not all three).

### 5. Reminders at odd hours, late, or for the wrong day
- Who: L.
- Evidence: TalentLMS reviewers cite unreliable notifications and about a two hour delay (https://capterra.com/p/132935/TalentLMS/reviews/?page=5).
  SAP: one-day-off date display from different times in LMS and BizX (https://userapps.support.sap.com/sap/support/knowledge/en/2866489 , search summary). Canvas ideas: 24 hours
  is useless to some students (already in sentiment file).
- Rule: in-app notifications have no hour to annoy, but the text must show the date in the learner's own display
  zone and use the same "due today" boundary the date resolver uses. "Due today" is decided with the resolver, not by
  re-deriving a day in the sweep. Because the cadence belongs to the deployment, state in the spec that reminder
  timing is "within one sweep interval", not a promised time.

### 6. Reminders for the wrong enrolment or old run
- Who: L, A.
- Evidence: no direct vendor complaint found. Closest: Totara admins manually catch learners who retook a course
  (https://totara.community/mod/forum/discuss.php?d=26245, in the sentiment file). Treat as a design risk from the idea's
  own earlier-run rule.
- Rule: skip earlier runs (settled), registrations that are ended or unenrolled, and learners whose registration was
  deleted between scan and send. Add the registration-still-active check to the in-task re-check in rule 1.

### 7. Reminders that silently stop, or cannot be configured
- Who: A (cannot configure), L (no reminder at all).
- Evidence: Docebo soft-deadline suppression and Canvas's missing automatic reminder (sentiment file). Docebo has no
  learning-plan-level reminder (https://community.docebo.com/product-q-a-7/learning-plans-past-due-notifications-4656).
  Canvas workaround threads show educators scheduling announcements or using add-on tools (https://community.canvaslms.com/t5/Canvas-Question-Forum/automatic-informing-of-students-about-due-dates/m-p/558216 ,
  https://www.dpo.uab.edu/ctl/learning-technologies/guides/canvas-alerts). Moodle defaults reminders to 7, 3 and 1 days
  with deselection, which shows defaults plus deselect is accepted (https://warwick.ac.uk/services/digitallearning/support/guides/moodle-guides/reminders/).
- Rule: no deadline kind (soft, extended, grace) is a reason to skip. Ship working defaults so the sweep is useful with
  no configuration, and let an organisation change offsets or turn a category off without code. A deadline with no
  reminder must be a visible choice, not a side effect.

### 8. Notification fatigue and muted bell
- Who: L.
- Evidence: Edinburgh and Sussex in the sentiment file. No new evidence found for educators muting.
- Rule: several items falling due the same day are one notification per learner and category (the spec's open question
  leans this way). The notification names the nearest item and the count. Overdue is sent once, not repeated daily;
  repeats are not in scope. Keep learner notices to three categories at most.

### 9. Punitive overdue wording
- Who: L.
- Evidence: gap. Nothing found specific to LMS overdue copy. The sentiment file's dislikes about hard consequences are
  the nearest ground.
- Rule (judgement, not evidence): the overdue text states the fact, the date, and the next action ("Open the course"),
  with no blame word and no mention of consequences the policy has not applied. Where late work is still accepted, say so.

### 10. Educator and manager notice flooding
- Who: A.
- Evidence: Docebo user asks for a per-course digest across all direct reports so a manager does not get one email per
  direct report per course, called excessive; no built-in answer in the thread
  (https://community.docebo.com/docebo-feedback-68/manager-notifications-digest-of-past-due-for-all-direct-reports-14154).
  Skillsoft Percipio offers a daily manager digest of direct reports with overdue assignments, not customisable
  (https://documentation.skillsoft.com/en_US/percipio/Content/A_Administrator/adm-emails-assigndigestmgr.htm).
  Ability LMS sends a weekly compiled Monday report (https://orrs.msu.edu/train/managers/monday-report.html).
  Docebo's closest workaround is one notification per employee listing their courses
  (https://community.docebo.com/product-q-a-7/learner-has-yet-to-complete-a-course-manager-notification-9205).
- Rule: one rolled-up notification per educator, per cohort and course, per sweep window, carrying the count and
  linking to the cohort's Needs attention list. Learners who went overdue since the last rollup are counted once. No
  per-learner educator notification.

### 11. Educator notices with nothing actionable, or for learners they do not manage
- Who: A.
- Evidence: SAP reports on a supervisor receiving an overdue notice for a learner who had completed (rule 1 sources).
  SAP lets admins set how many levels down the reporting chain a manager's overdue list goes, and level 0 shows all
  subordinates (https://userapps.support.sap.com/sap/support/knowledge/en/3532489), so scope errors are a known risk.
- Rule: send the rollup only to educators of the learners' cohort (the existing `educators_of` resolution), site-scoped.
  Do not send when the count of newly overdue learners is zero after the completion, pause and run re-checks. The
  notification links to a list that shows the same people, so the count matches what the educator finds.

### 12. Webhooks: duplicate, wrong-subject and missing identifiers
- Who: I.
- Evidence (general webhook practice, not LMS-specific): providers deliver at least once, so consumers must dedupe on a
  stable event id that is constant across retries (https://www.svix.com/resources/webhook-university/reliability/idempotency-and-deduplication/ ,
  https://developer.nylas.com/docs/cookbook/use-cases/build/handle-duplicate-webhooks/ ,
  https://docs.prolific.com/api-reference/webhooks/idempotency-and-the-x-event-id-header ). Hookdeck notes that different
  event ids can still describe one business fact, so a business key is also useful
  (https://hookdeck.com/webhooks/guides/webhook-delivery-guarantees). Shopify separates a per-delivery id from an event id
  (https://shopify.dev/docs/apps/build/webhooks/ignore-duplicates).
- Rule: `deadline.missed` fires once per (registration or item, effective deadline) through the same sent record as
  the learner reminders, so a sweep rerun does not refire. The payload carries the identifiers in the payload
  convention plus the effective deadline value itself, so a consumer can build a business key and tell a re-armed
  deadline after an extension from a duplicate. Never fire for a completed, unenrolled or paused learner, and never
  for an earlier run. Gap: no LMS-specific complaint about a missing "date passed" event beyond the idea's own
  statement that nothing else fires at that instant.

### 13. Silent failure of the sweep
- Who: A, I.
- Evidence: SAP notes where emails were delayed or batched after a job failure (https://userapps.support.sap.com/sap/support/knowledge/en/2840667, search summary).
- Rule: the sweep reports failure through the existing failure handling beside the other sweeps, a failed task does not
  write a sent record, and the next run picks it up. Write the sent record only after the notification or webhook is
  raised, in the same transaction for the notification.

## Rules in one list for the spec
1. Re-check complete, paused, ended registration and earlier run inside the task that raises.
2. Sent record keyed on effective deadline value, with a unique constraint; an extension re-arms it.
3. No catch-up flood: the most urgent true category only.
4. Several items due together fold into one learner notification per category.
5. Working defaults, configurable offsets, no deadline kind that silently opts out.
6. Neutral overdue wording, with date in the learner's zone from the resolver.
7. Educator rollup to educators of the cohort only, skipped when empty, no per-learner message.
8. Webhook once per missed effective deadline, with stable identifiers and the deadline value, never for the excluded groups.
9. Failed work leaves no sent record.

status: ok · reason: findings written; gaps flagged for punitive wording, educator muting and LMS-specific webhook complaints
