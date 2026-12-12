# UX patterns for deadline reminders (spec deadlines-5-reminders)

Scope: in-app bell notifications only. Other products' terms are attributed to them. Where the
web gave no evidence this says so, and the recommendation is judgement, not a finding.

## 0. What FLS does today (read in the repo)

- Registry: `freedom_ls/base/notification_categories.py`, a `NotificationCategory(key, label, icon,
  message, url_builder, colour, rollup)`. Existing keys: `course.registered`, `course.restarted`,
  `course.paused`, `course.resumed`, `deadline.extended`, `mark.moderated`, `bulk_action.finished`.
- Wording conventions seen:
  - Written for someone who was not there, with the course title in the sentence: "You've been
    registered for %(course_title)s", "Your course %(course_title)s has been restarted. You start
    again from the beginning."
  - Plain statement, then what it means for the learner: "Your educator paused X. It resumes on
    3 Nov 2026. Your progress is saved." Full stops, sentence case, "Your educator ..." names the actor.
  - Date inside the text is built with `formats.date_format(d, DATE_DISPLAY_FORMAT)` (so `3 Nov 2026`,
    no time). No relative phrasing ("in 3 days") exists anywhere yet. `deadline.extended` says
    "extended the deadline for %(item)s in %(course)s to %(date)s."
  - Several categories pass one pre-built `%(summary)s` string, so the registry message is only a
    placeholder and the sentence lives in the action code.
  - Labels are short noun phrases ("Course paused", "Deadline extended", "Quiz result changed").
  - Colour: INFO for pause/extension, SUCCESS for resumed; none set for plain ones. WARNING and ERROR
    exist in `NotificationColour` and no category uses them yet.
  - `deadline.extended` is `rollup=False`; icon `deadline` already exists.
- Click target: `course_home_url` (registered, restarted) or `course_detail_url` (paused, resumed,
  extended). Spec 5 settles on `course_home_url`.
- Rollup machinery (`comms/notify.py`): a `rollup=True` category keeps one unread row per
  (user, site, target) where the key is `"<content type pk>:<target pk>"`, enforced by a partial
  unique constraint. A second event while the row is unread overwrites `data`, sets `created_at` to
  now ("last changed"), clears `seen_at` so the badge lights again, and enqueues no delivery. After
  the row is read the next event creates a fresh row. So yes: a rollup row updates its content
  (including a count, if the sentence is built from it) in place. Only `mark.moderated` uses it
  today (target = the quiz attempt). Consequences for this spec:
  - Rollup is keyed by target only. Per-cohort or per-cohort-and-course educator grouping works only
    by choosing the target model instance (cohort, or a cohort-course registration), and a rollup
    key cannot be per day.
  - Because `data` is overwritten, the educator sentence must be recomputed from the whole set at
    each update (a total), not incremented. An "N learners" count that is added to would double count
    on a re-run.
  - Rollup is "while unread", not "per day". Per-day grouping would need a different mechanism.
- Skill `fls-dev:notifications` already says: a deadline approaching on an incomplete course is a
  yes; one event is one notification; a burst about one thing is one rollup notification; write
  for someone who wasn't there; do not repeat an unread signal that already exists.
- Voice (`voice.md`): plain outcomes for adults, name bad news with the word a person would say
  ("Declined", "Failed", "Closed"), not a softened one that could mean "not yet"; "due" is the
  FLS word; dates `3 Nov 2026`, date-times `3 Nov 2026, 07:37`, 24-hour, viewer's zone, no ordinal,
  no "a.m."; never a locale default; learner-facing times use `{% local_time %}`.

## 1. Cadence defaults and offset configuration

**Pattern to adopt: one policy-level rule holding an ordered set of offsets, with a small default
set (7, 3 and 1 days before) plus "due" and "overdue" as fixed events, and a hard cap on the
number of offsets.** Not one rule per offset.

Evidence:
- Warwick's Moodle reminders guide: by default reminders go 7, 3 and 1 day before the due date and
  time, each can be deselected, overdue reminders are on by default, and completed activities get
  none. Configured per course under "Reminders". It is a local Moodle setup, not core Moodle.
  https://warwick.ac.uk/services/digitallearning/support/guides/moodle-guides/reminders/
- Moodle core (docs and tracker) ships a single "assignment due soon" notification at 48 hours
  before, and an overdue notice shortly after the due date. So core Moodle is "one pre-reminder and
  one overdue", fixed.
  https://docs.moodle.org/503/en/Notifications , https://tracker-old.moodle.org/browse/MDL-79716
- Google Classroom reminds about unsubmitted work due within 24 hours and marks it Missing when
  the due time arrives. https://support.google.com/edu/classroom/answer/6141557
- Docebo (community answer, not staff): one notification takes one schedule, so a multi-stage
  ladder (the example was 30/20/7 days) needs several separate notifications.
  https://community.docebo.com/product-q-a-7/notifications-for-courses-coming-due-soon-or-past-due-soft-deadline-on-and-learning-plan-course-validity-periods-14525
- Canvas has no built-in reminder; an idea for one stays open, and institutions use tools that take
  "number of days before the due date" (UAB Canvas Alerts).
  https://www.uab.edu/elearning/images/documents/faculty/canvas-alerts-guide.pdf

Reading for FLS:
- Separate rules per offset (the Docebo pattern) is what the idea's research already flagged as
  producing a notification per offset. One rule with a set of offsets keeps the config in one
  place on the deadline policy.
- A comma-free, add/remove list of "days before" values (chips in many UIs; a repeating number
  field is equivalent) is the usual shape. Validate: whole positive days, no duplicates, sorted
  display, cap (suggest 3 to 4, judgement) so a policy cannot recreate a daily ladder.
- Defaults 7 / 3 / 1 are the only widely-seen default. Whether 7/3/1 is too many for the bell is
  the real tension: the skill says the bell must stay readable, and the idea says learners mute a
  bell that fires too often. A safe default is fewer offsets (for example 7 and 1) with 3 available.
  This is a judgement call, not research evidence.
- "Due today" and "overdue" are events, not offsets. Keep them off the offset list so they are not
  accidentally removed (the idea settles three learner categories: approaching, due today,
  overdue). An organisation that wants no approaching reminders can have an empty offset list.
- Offset granularity is days, not hours. Moodle's 48 h and Google's 24 h are hour-based, but a
  daily sweep with no scheduler of its own (FLS) cannot honour hours, so say "days" in the UI.

## 2. Notification copy

**Pattern to adopt: one sentence, item or course title first, the date in FLS format, a relative
phrase only for "approaching", and the plain word "overdue" for the missed state, with no blame.**

Evidence/observations:
- Moodle's overdue template says "was due on" plus a fixed date, and the due-soon one says "is due
  soon" with the date on a separate line; neither uses a relative phrase. (Moodle tracker
  MDL-79716 and MDL-79733/79734, via search summary.)
- No source found for relative-time wording ("in 3 days") in learning products; this is judgement.

Recommended wording, in FLS voice (full stop, "you/your", the word "due", the plain word
"overdue"). Placeholders are `title` (a course or a collection item with its course), `date`
(`3 Nov 2026`, plus time only when the deadline is not end-of-day), `relative`:

- Approaching: "%(title)s is due on 3 Nov 2026, in 3 days." Short form for the 1-day offset:
  "%(title)s is due tomorrow, 3 Nov 2026."
- Due today: "%(title)s is due today, 3 Nov 2026." Include the time if the deadline carries one:
  "... today at 17:00."
- Overdue: "%(title)s was due on 3 Nov 2026." Add the next step only if the policy permits it, for
  example "You can still finish it." (soft deadline) and say nothing punitive for a hard one. Use
  the word "overdue" in the label and (if wanted) the sentence; do not use "missed" in the
  learner copy, since `deadline.missed` is the webhook name, and voice.md's rule is plain, not
  softened ("Not yet complete" reads as "not yet", which is the failure mode voice.md warns about).
- Labels: "Deadline approaching", "Due today", "Overdue" (noun phrases like existing labels).
  The label already carries the category, so the sentence need not repeat it.
- Colours: approaching INFO, due today WARNING, overdue WARNING (or ERROR if the product wants
  stronger). The enum has both; no category uses them yet, so this introduces them.
- Relative time. Compute "in N days" and "tomorrow" in the sweep from the recipient's local date
  at the moment the notification is created, and always print the absolute date next to it. The
  notification can sit unread for days, so a bare relative phrase goes stale ("in 3 days" read on
  day 2). That is the main reason to keep the absolute date as the primary fact and treat the
  relative phrase as decoration. (Judgement.)
- Click target: the course (`course_home_url`), which the idea settles. For a collection-item
  deadline the better landing is the course, with the item visible, because the learner's next
  action is to continue the course. A deep link to the item is an optional improvement; the
  idea does not ask for one.
- Mix of persons: existing copy names the actor ("Your educator ..."). A system reminder has no
  actor, so there is no "Your educator" in the sentence. Do not write it as if an educator
  sent it.

## 3. Grouping several deadlines that fall together

**Pattern to adopt: per deadline for a handful, a grouped notification only above a small
threshold, and never a grouping that hides which item is due.** Keep it one notification per
(learner, deadline, category) as the idea settles, and defer grouping unless the bell volume proves
a problem.

Evidence:
- Android's notification docs: grouping fits cases where each child is complete on its own and
  worth surfacing individually; otherwise update an existing notification, and keep the summary's
  ID stable so it is posted once and updated.
  https://developer.android.com/training/notify-user/group
- Material Design (older pattern page): collapse many notifications into a summary that expands
  to show each. https://m1.material.io/patterns/notifications.html
- SuprSend batching guidance: group similar alerts, but let urgent ones bypass batching.
  https://docs.suprsend.com/docs/best-practises-for-batching-digest
- Uxcel activity-feed guidance on aggregating (title only found).

Reading for FLS:
- Each deadline notification is complete on its own and actionable, and a course's items can have
  different dates, so per-deadline fits the Android rule. A learner with six items all due on one
  day would get six rows, which is the "unreadable bell" the skill warns about.
- If grouping is built, the FLS-native way is a `rollup=True` category whose target is the course
  and whose `data` is recomputed from the full set ("3 items in %(course)s are due this week",
  linking to the course). Constraints: the rollup key is per (user, target), so it groups per
  course, not across courses; a "this week" window is the sweep's own logic, since the registry
  has no windows. "All learner reminders across courses in one row" has no FLS target to key on
  without inventing one, and is a larger decision. Note a rollup updated by a later sweep
  re-lights the badge and moves the row to the top, which is right for new information.
- Copy for a grouped row must still name something concrete: the course and the count, and the
  earliest date ("3 items in X are due by 3 Nov 2026."), and link to the course home where the
  items list their own dates.
- This goes with the idea's open question; the lowest-risk answer is one notification per
  deadline now, with the course-level per-day cap as the fallback if testing shows noise.

## 4. Superseding "approaching" when "due today" arrives

**Pattern to adopt: a later stage for the same deadline replaces the earlier unread one in place
(one row per learner and effective deadline), and stacks only once the earlier one has been read.**

Evidence:
- Android says to update an existing notification with new information instead of posting another
  (and keep the ID stable). https://developer.android.com/training/notify-user/group
- FLS `rollup` is the repo's own implementation of this: update `data`, bump `created_at`, clear
  `seen_at`, enqueue nothing, and make a fresh row once the old one is read.
- No learning-product source found on this.

Reading for FLS:
- Three stages of one deadline (approaching, due today, overdue) are one story about one thing. A
  learner who never opened "due in 3 days" should not see three rows by the deadline. The rule is
  already in the skill: a burst of events about one thing is one notification.
- Practical catch: rollup keys on (user, target), not on category, so two categories on the same
  target would each need their own key. If the three categories share the course as target, a
  rollup approach would fold different deadlines on the same course into one row, which is the
  grouped behaviour in section 3 whether wanted or not. If each stage is a separate category with
  the collection item (or course) as target, supersession needs the sweep's own sent record, or a
  rollup per category. Decide this together with section 3, because they are the same mechanism.
- Update the copy as the row changes: overwrite the text to the latest stage (the unread
  "approaching" row becomes "due today", and later "overdue"), do not append.
- If the row has been read, the new stage is a fresh row. That is the existing rollup behaviour
  and matches the "you read it, now this is new" case.
- Optionally mark the earlier notification read when the learner completes the item or course
  (`mark_notifications_read` exists for this), so a stale "due tomorrow" does not sit on the bell
  after completion.

## 5. Educator rollup ("5 learners are overdue in Cohort X")

**Pattern to adopt: one row per educator and cohort (or per cohort and course), while unread,
whose count is recomputed from the current state and whose link opens the Needs attention list
(spec 7).** Per-day rows only if the bell volume proves a problem.

Evidence:
- Nothing found in learning products for educator overdue rollups; this is drawn from the
  Android/Material summary pattern (section 3) and the FLS rollup mechanism.

Reading for FLS:
- Target choice sets the grouping. Rollup key is (user, target). Choose the target as the
  cohort (rows per educator and cohort, whatever the course) or the cohort-course registration
  (one row per cohort and course). Per-cohort is the smaller number of rows; per cohort-course
  is more actionable if cohorts share many courses. Cohort is the natural reading of "5
  learners are overdue in Cohort X" and what the idea's checklist item 3 says the link opens.
- Copy: "5 learners in %(cohort)s are overdue in %(course)s." For a per-cohort row with several
  courses: "5 learners in %(cohort)s are overdue." A count of 1 should say "1 learner is
  overdue in ..." (pluralise with `ngettext`, because the existing copy builds sentences by
  hand with `%` and the plural form must be correct). Use "learners", not "students" (voice.md).
- Count updating while unread: supported by the existing rollup, and the in-place update re-lights
  the badge. The count must be recomputed from the set of currently overdue learners, not
  incremented, because the sweep is idempotent and may run twice. Then the same learner is never
  counted twice, and a learner who completes between runs drops from the count at the next run.
- Count falling to zero: the notification cannot be deleted by the existing machinery. Either
  leave the row as the historical statement and let it be read, or accept "0" never being written
  by only raising when the count is above zero. The simpler rule: only write or update when the
  recomputed count is above zero, and word the row as of when it was raised.
- Link: the cohort's Needs attention list (spec 7). Until spec 7 lands the link needs a fallback
  (the cohort page). Clicking marks it read, and the next overdue learner after that makes a fresh
  row, so an educator who has just looked is not nagged by a re-lit old row.
- Recipients: the idea leaves open whether `educators_of` or narrower. Narrower (the educators
  assigned to that cohort) matches the rollup's per-cohort grouping and avoids sending cohort X's
  overdue learners to every educator on the site. This follows the skill's "needs the user or
  matters to them".
- Default is off (the idea settles: default policy is mark overdue only), so a deployment that
  does not opt in sees nothing.

## 6. Stopping rules

**Pattern to adopt: evaluate the stop conditions at send time, not when the reminder was scheduled,
and tell the learner the new date when an extension moves it (already the job of
`deadline.extended`).**

Evidence:
- Warwick Moodle: students get no reminders for activities they have completed.
  https://warwick.ac.uk/services/digitallearning/support/guides/moodle-guides/reminders/
- Google Classroom reminds only about unsubmitted work.
  https://support.google.com/edu/classroom/answer/6141557
- Docebo's soft-deadline reminders silently stop (the idea cites this as a failure). Source
  is the idea's own research, not re-verified here.

Reading for FLS (all consistent with the idea):
- Complete: skip when the collection item is complete or the course progress record is complete. If
  an unread reminder exists when the learner completes it, mark that notification read, so it does
  not remain on the bell.
- Paused: skip while the registration is paused at sweep time. When the pause ends the
  deadline moves by the pause length (`course.resumed` already says "Your deadlines moved by N
  days"), so the old reminders should not fire for the old date. The new date's offsets are
  new reminders, and the resumed notification already tells the learner the new date. Do not
  send a catch-up reminder for offsets that passed during the pause.
- Extension moved the date: the effective deadline changed, so the sent record keys on
  (learner, effective deadline, stage) re-arms naturally. The learner has already been told the
  new date by `deadline.extended` ("extended the deadline for X in Y to 3 Nov 2026."), so the first
  reminder at the new date should not repeat "extended". An extension that moves the date past an
  unread "overdue" notification should make that row read or superseded (section 4) so the learner
  is not told they are overdue about a date that no longer applies.
- Late runs: a sweep that runs after a reminder's day (the deployment skipped a day) should send
  only the most relevant pending stage, not every missed offset in one go. If the sweep is a day
  late, "due in 3 days" should not arrive after "due in 1 day". (Judgement.)
- Earlier runs of a course are skipped (idea). No notification for a restarted course's old run.

## 7. Accessibility and date wording

**Pattern to adopt: absolute date first, with the same FLS format as every other date, in the
recipient's time zone, with "today" and "tomorrow" worked out from the recipient's date and not
the server's, and no information carried by colour or icon alone.**

Evidence:
- A Google Classroom support thread reports due dates landing on the wrong day in Google Calendar
  when time zones were set wrongly; Google said no default time zone can be set on Classroom.
  https://support.google.com/edu/classroom/thread/75331721/
- Primer's accessible notifications guidance (cited in the repo skill):
  https://primer.style/accessibility/patterns/accessible-notifications-and-messages/
- No source found for WCAG-specific wording of relative dates; the points below are judgement.

Reading for FLS:
- Format: `3 Nov 2026` for a date, `3 Nov 2026, 17:00` where a time matters, 24-hour clock, no
  ordinal, no "a.m." (voice.md). The sentence is stored in `data` at raise time, so the text is
  fixed at the zone known then. A notification row stored as a pre-rendered string cannot follow
  a later zone change. For the date-only case that is mostly fine. For a time-of-day deadline,
  store the instant in `data` (ISO text) and render the sentence at display time with
  `{% local_time %}`, if the notification template allows. The existing categories pre-render
  with `formats.date_format` and carry no times, so this is a point to settle, not a given.
- "Today" ambiguity: a sweep that runs in UTC decides "today" in the learner's zone, not UTC. A
  deadline at 23:00 in Johannesburg is "today" for that learner while it is already tomorrow or
  yesterday elsewhere. Include the date next to "today" ("due today, 3 Nov 2026") so a
  notification read the next morning still reads correctly.
- "Overdue" after an end-of-day deadline: "was due on 3 Nov 2026" is stable. "Due yesterday"
  is not, and should be avoided.
- Screen readers: the bell row's text is the accessible name, so the sentence has to make sense
  alone (title, date, state), which the "write for someone who wasn't there" rule already gives.
  Icon and colour are secondary, as the label text ("Overdue") states the status. Do not rely
  on the amber/red colour to tell approaching from overdue.
- Lead with the state word in the label and the title early in the sentence, since truncated
  rows (small screens) cut from the end.

## 8. Summary of recommendations to carry into the spec

1. One deadline-policy rule with an editable, capped list of "days before" offsets, default 7 / 3 / 1
   or a smaller set; "due today" and "overdue" fixed events, not offsets.
2. Three learner categories, short noun labels, sentences with title and `3 Nov 2026` date;
   relative phrase decorative; "overdue" is the plain word; no blame; link to the course.
3. One notification per (learner, deadline); a later stage supersedes an unread earlier one in
   place; grouping per course only if volume shows it is needed. Decide 3 and 4 together because
   the rollup machinery keys on (user, target) only.
4. Educator row: rollup keyed on cohort (or cohort-course), recomputed total not incremented,
   `ngettext` plural, only when count > 0, links to the Needs attention list (cohort page until
   spec 7), recipients narrower than all staff.
5. Stop at send time on complete, paused; extension re-arms through the new effective deadline;
   never send a backlog of missed offsets after a late run; mark stale unread reminders read on
   completion.
6. Dates absolute and in FLS format, "today" computed in the recipient's zone, status never by
   colour alone.

status: ok · reason: web evidence thin for LMS copy, grouping and educator rollups; flagged as judgement where so
