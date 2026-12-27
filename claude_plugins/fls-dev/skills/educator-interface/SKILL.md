---
name: educator-interface
description: "Where things sit in the FreedomLS educator interface: which learner or cohort page holds each action, how its audit log and History tables sort and filter, the course outline and its content previews, and the Content comments section. Use when adding or moving an educator page, panel or action, and when capturing feedback on one."
allowed-tools: Read, Grep, Glob
---

# Educator interface

`freedom_ls/educator_interface` is built from the panel framework. How a table, action, filter,
dialog or quick view looks and behaves is `Skill(panel-framework:panel-framework)`, with FLS's
wrappers, shells and examples in `Skill(fls-dev:panel-framework)`; this skill holds what
is particular to the educator pages built from it.

## Placement

Anything scoped to an organisation, cohort, learner or registration has its screen here and no admin page: `Skill(fls-dev:admin-interface)` holds the rule and its exceptions.

A control sits beside the thing it changes, as the brand's visual system says. On the educator
instance pages that puts each action here:

| Thing shown | Control beside it |
|---|---|
| A learner's or cohort's name, in the page header on every tab | Edit, straight after the name; not on an inactive cohort |
| A learner's Cohorts panel (Overview tab) | Add to cohort (header), Remove, Move |
| A learner's Courses tab | Register for a course (header). A row has no buttons except Reactivate on an inactive individual registration, and Deactivate on an active individual one with no course progress record, which has no page |
| A learner course page's Registration panel | Restart course on the one current run the learner's work on that course is recorded under (not on another cohort's registration for the same course, an earlier run or a retired course); Messaging settings and Deactivate on an active individual registration; Reactivate on an inactive one, here and on its Courses tab row only while the learner's organisation may still use the course. Hidden from a viewer who may take none of them |
| A learner course page's quick view | Every action the page's Registration, Deadlines and Pause and policy panels offer, as one wrapping row of buttons between the figures and the quiz results |
| A learner's Courses tab registrations table | The course name opens the learner course page (quick view; full page) |
| A learner course page's Quiz results table | The attempt number on an attempt row opens the attempt (quick view; full attempt review page) |
| A learner course page's Quiz results table | Give extra attempts, in an Actions column on each quiz row (an attempt row's cell is empty; the card shows it in its footer), on a quiz with a cap in the learner's current run, for a viewer who is not the learner |
| An attempt review's Summary panel | Give extra attempts (same offer rules, for the sitting's own run and quiz) |
| A learner course page's Extra attempts panel | Revoke extra attempts on a quiz row while the learner has unused extra attempts, on the current run only |
| An attempt review's question (per question) | Award mark or Remove mark, in the question's quick view, for a mark moderator reviewing another learner's attempt, on a question the system has marked; the quick view also holds the mark history |
| A learner course page's Pause and policy panel | Pause course or Resume course (header), never both; a retired course offers only Resume course, while paused |
| A learner course page's Deadlines panel | Extend deadline (header, opening on the whole course); Extend deadline and Set deadline on each row; none of them on a retired course |
| A learner course page's Extensions panel | Revoke on each extension not yet revoked, on a retired course too |
| A learner course page's Automatic exits panel | None: a read-only list of the times the presence rule took the learner off a page of this run, newest first |
| A learner course page's Form answers panel | The form's name opens the answers page for that sitting (full page only); one row per non-quiz sitting of this run, newest first |
| A course's Cohort registrations panel (Overview tab) | Register (header), Deactivate (row) |
| A course's Direct registrations panel (Overview tab) | Register (header), Deactivate and Reactivate (row) |
| A cohort's Settings tab | Two panels: Staff (Add staff member in the header; Edit roles and Remove from cohort on each person's row), Status (Deactivate / Reactivate, Delete) |
| A cohort's Learners tab | Add learners and Import learners (header), Remove, Move; the selection bar's bulk actions, the same as on the Learners list |
| A cohort's Courses tab, Deadlines column | Edit deadlines and Extend for cohort, on an active registration |
| The selection bar of the Learners list and of a cohort's Learners tab | Extend deadlines, after the actions that came before it, so under More where the bar is full |
| A learner's Settings tab | One panel, Account (Resend setup email, Change email, Deactivate / Reactivate): the actions with no home of their own |
| A learner's Account card | Change email, only while the account is not set up. The email under the name in the page header has no button |
| The Organisation settings page | Two tabs. Profile: Name (the name field, Save in the card footer), Logos (Change and Remove on each logo, in dialogs) and About (Edit about). Settings: Messaging settings (the three flags as inherited-setting rows, then the "Educators learners can message" roles row; Save messaging settings in the card footer) and Registration rules (a checkbox, Save registration rules in the card footer), the switch for the organisation's registration rules, contributed by `hr_attributes` |
| A cohort's Settings tab and a learner's Settings tab | A Messaging settings panel (the three flags as inherited-setting rows; Save messaging settings in the card footer, left off an inactive cohort or learner), contributed by `messaging_policy` |
| A cohort's Courses panel | Messaging settings on each registration's row: that registration's own override |

Two buttons are exceptions to the rule in `Skill(panel-framework:defining-a-panel)` that a panel's
add button sits in its header. Create cohort on the Dashboard and Register for a course on the cohort
Overview sit in the empty state only. The Dashboard's Create cohort dialog has no "Add and add
another", which would leave the empty state showing behind it.

## Deadline actions

- `view_deadlines` shows deadline state and `change_deadlines` shows the controls. Without
  `view_deadlines` no deadline panel, column, summary or Paused badge renders, and the cohort
  Courses tab has no Deadlines column header either.
- No deadline action shows on an earlier run, a completed course or the viewer's own learner.
- Reasons are optional, and show on the panels only to holders of `change_deadlines`. Copy a
  learner reads never carries one.
- A dialog says who the change reaches: Edit deadlines reaches learners who join the cohort later,
  Extend for cohort does not.
- Set deadline and Edit deadlines show "Inherited from <place>: <value>" and a control whose first
  choice is "Inherit". "Fixed date" shows a date and a time, "Days after registration" a day count
  and a time, "Inherit" and "No deadline" nothing; a time limit never has a time. Each Edit
  deadlines row follows its own choice.
- Extend deadline shows one input, days or a new date, as the educator chooses; the whole course
  takes days only.
- A hidden input is neither validated nor saved, by the server or the browser.
- Extend and Revoke show the deadline now and after the change. Every time names its zone.
- A submit the service refuses keeps the dialog open with what was typed and the message above
  the form. A submit against a state that has since changed replaces it with "The deadlines changed
  since you opened this."

## Settings pages

- A settings page that holds different kinds of thing gives each kind its own tab: what a record
  shows about itself (name, logos, bio) on one tab, how it behaves (messaging and other
  configuration) on another.
- A setting that inherits from a level above is one row: its label, "Inherited from <place>:
  <value>", and "Current setting" with a control whose choices are "Inherit" and the values
  themselves, or "Inherit" and a way to choose them, whose inputs show only while it is chosen. The
  place is a kind ("the site", "the cohort"), never a record's name; only contexts that disagree are
  listed by name, one line each under "Inherited:". The control always shows the stored state. There
  is no Override or Inherit button, and no paragraph explaining the setting.

## Learner Courses tab

The Courses panel is one table with one row per run (Course, Status, Progress, Items, Last
completed) and nothing after it: a course's current run first, then its inactive individual
registration marked "Inactive", then a row per earlier run marked "Earlier run". Quiz results and
completed items are on the learner course page.

- An inactive registration with no course progress record leaves its progress cells empty and its
  course name plain text, for every viewer. With a record, its row, page and quick view show the
  progress of the run it last held, under the Inactive badge.
- The table is for reading. What can be done to a registration is in its quick view and on its
  learner course page. An actions column shows only when a row has the one button Placement leaves
  on it.
- A retired course's row shows the Retired badge.
- The current run is the registration the learner's work on the course is recorded under
  (`learner_for_course`). When two cohorts grant the learner the same course, only that run's page
  and quick view offer Restart course, so the dialog always names the right cohort.
- An earlier run's course name opens the learner course page for that run's own course progress
  record, read-only, under the same rule as a current run.

- For a viewer who holds `view_deadlines`, every course name is a link to the learner course page,
  with a quick view button beside it, so the deadlines of a course nobody has started can be read.
- Under the status badges, the same viewer sees the next deadline and an Overdue badge, or a Paused
  badge with the resume date. Earlier runs show none. The learner quick view shows the same summary.
- A viewer who may act on the registration gets the same link and button.
- For any other viewer a course name is that link once
  the learner has completed an item or sat a quiz on the course. A failed quiz counts, and the course
  reads "In progress" even at 0%: "Not started" means no recorded activity at all, and any
  recorded activity (an opened topic, a quiz sitting, failed ones included) reads "In progress".
  The page is the only place a failed attempt shows. Every registration
  has a course progress record from the moment it is made; with nothing completed and no quiz sat,
  the name is plain text with no button. Recorded learning time alone also links a course: time on
  an unfinished topic, with nothing completed and no quiz sat.
- A Learning time column sits between Items and Last completed, only when at least one of the
  learner's courses sets a minimum and so records time. A course that records none leaves its cell
  empty (no card row on a phone). The cell reads the learner's total, with the quiz minimum
  against it when one applies: "25 minutes of 30 minutes".
- The table shows as cards at 768, on a phone and beside an open quick view.

## Learner course page

The learner course page is the record page for one learner on one course, keyed by the course
progress record at the `learner-courses` URL segment. It is reached from the course name on the
learner's Courses tab and is not in the menu.

- The back link reads "Back to <learner>" and returns to the learner's Courses tab.
- The header holds the course title and the subtitle "<learner> · Individual registration" or
  "<learner> · via <cohort>". It has no badge and no stats.
- Its panels, each doing one job, in this order:
  - **Figures**: the status and at-risk badges the Courses tab row shows, above the course's
    figures as a definition list with inline labels, not stat tiles. A course that records
    learning time adds a Learning time row, with "Quiz minimum <time>" under it when a quiz sets
    one. A paused course adds a Paused badge.
  - **Registration**: how and when the learner was registered and whether the registration is
    active, with its actions in the footer.
  - **Pause and policy**, **Deadlines**, **Extensions**: for a viewer who holds `view_deadlines`.
    Pause state and the policy are one panel, and each table is its own, because the framework
    refreshes only the table of a data table panel. Deadlines has one row per dated item, then the
    time limit, with where the date was set (Course default, Cohort or This learner). A revoked
    extension stays listed with a Revoked badge.
  - **Learning time**: only on a course that records it, between Extensions and Automatic exits. A
    muted line under the heading says it counts active time on topics only, not idle time,
    paused time or quiz time. One row per topic the learner has opened, in course order,
    unfinished topics included, plus a part row for each course part with a minimum, placed
    before that part's topics and marked with a "Part" chip: Item, Learning time and Minimum.
    Minimum reads "None" where the topic sets none; Learning time reads "Not recorded" where
    nothing was recorded. The footer counts items; "No learning time recorded yet." when empty.
  - **Quiz results**: one row per quiz (Quiz, Attempts, Best, Latest, Pass mark, Result), a quiz
    whose latest attempt failed first. A quiz's attempts are child rows, collapsed when the page
    opens. The footer counts quizzes.
    - The Attempts cell is on the quiz row only; an attempt row leaves it empty. A capped quiz
      reads "N of M used" and, while a wait runs, "Next attempt opens <time>", never how many are
      left. A quiz with no cap shows the attempt count alone. When none are left it adds a bare
      "No attempts left" badge. A passed quiz shows the count only.
      `attempt_status_lines` (`panels/common/attempt_status.py`) is the one source of this wording.
  - **Automatic exits**: between Learning time and Quiz results, only once the run has one.
  - **Form answers**: after Quiz results, only once the run has a non-quiz sitting. Each row
    opens the answers page, drawn as "Submitted answers" says. Its answers load only for a viewer
    who holds `view_course_questions`, on the page's own htmx request; each load and each file
    download is recorded as a question view.
  - **Extra attempts**: after Form answers and before Completed items, only when the run has an extra
    attempts entry. One row per quiz (Quiz, Extra attempts, Unused, Actions); child rows, newest
    first, one per entry: Given or Revoked, count, who, when, reason. Revoke extra attempts is in
    the quiz row's Actions cell. An earlier run's panel is read only.
  - **Completed items**: Item and Completed, newest first, with its footer count.
- The quick view shows the same course figures and each quiz's latest result, with a Learning time
  row (same "of" wording as the Courses tab) between Quizzes passed and Last completed, only on a
  course that records time.
- An attempt review page opened from here has a back link that returns here.
- The learner lists show a course's at-risk flags as badges in the Courses cell, one per line under
  the course title, without the reason text.
- The no-attempts-left flag badge reads "No attempts left: <quiz titles>" with no reason after it,
  on every screen that badges flags and in report downloads.

## Dashboard

Anything the dashboard names, the educator can reach in one click, and a named learner or cohort
opens its quick view.

- The Learners and Cohorts tiles link to their lists.
- "Figures as of <time>" is the description line under the title of the Needs attention card and
  of the Cohort progress card. A cohort left out of the figures (over the report's learner limit)
  gets a warning callout at the top of the Cohort progress card's body, its name a link to the
  cohort. Neither sits between the tiles and the cards.
- A cohort name links to the cohort page and has a quick view button beside it, in an attention
  row and in the Cohort progress card. A learner name does the same.
- A course name in an attention row links to the course page when the viewer can see that course,
  and is plain text otherwise.
- The callout naming a cohort left out of the figures links the cohort name.

## Staff roles

- The Staff table shows roles in two columns with no buttons: Organisation roles, one role name
  per line, and Cohort roles, each cohort's name with the role under it. Past three cohorts a
  "Show all <n> cohorts" button opens the rest in place. A card shows the same two groups under
  those headings. In the last column Edit roles comes first, then Deactivate or Reactivate staff
  member, and each names its object.
- The row of someone whose account is turned off shows Edit roles while they hold a role the viewer
  can change, so the role can be taken away. Giving them a role is refused.
- Who added a role, and when, is in the staff member's quick view, not the row.
- A cohort's Staff list shows every role that reaches the cohort, one row per person, and edits
  only cohort roles. The row names the person's cohort role on the cohort first, then each
  organisation role that reaches it, comma-separated ("Cohort admin, Mark moderator"). Edit roles
  and Remove from cohort show only when the person holds a cohort role there, and act on that role
  alone. Organisation roles are read-only here: no buttons for them, no note saying they are set for
  the whole organisation and no link to Staff.
- In Edit roles, a cohort role is taken away with "No role", the last option of its select. Cohort
  roles the viewer may see but not change follow under "Cohort roles you can't change", as
  "Cohort A, Cohort viewer" lines, with a sentence naming who can change them.
- The review step of Edit roles and Add staff member states each change as a line under "Will be
  added" or "Will be deactivated": an organisation role by its name, a cohort role as "Cohort A,
  Cohort viewer", with no role description or scope.
- The role screen needs JavaScript; Add staff member's email and search step does not.
- With JavaScript off, Enter in Add staff member's email field runs Search and lists the matches.
  The person then presses a match, or Next for a typed address. The email step has no hidden
  first submit.
- Someone whose own change leaves them no staff role lands on the site home page with a short
  message that they no longer have staff access, never on an educator URL that now answers 404.
- Deactivating or reactivating a registration shows no success message, with or without
  JavaScript. The row's status badge changing is the confirmation.

## Audit log and History tables

A log or History table sorts on `created_at`, `actor_label`, `action` and `target_label` and
filters on who, what and when (`AuditActorFilter` and `AuditActionFilter` in
`freedom_ls/educator_interface/panels/audit_log/filters.py`, and the framework's `PeriodFilter`), on the organisation Audit log and on every History
tab alike.

- The Who filter names only the people who acted in the entries the viewer can read: a History
  tab offers the actors of that tab's own entries, never every actor in the organisation's log.
- A non-person Target names the entry's person subjects: its label, "for", then each person under their current name, linked to their learner page when the viewer may open it. Target sorts on `target_label` only, so the people named after "for" do not affect the order.
- A cohort admin can open the History tab of a learner in a cohort they administer
  (`LearnerHistoryPanel`). They see only the entries whose subjects include a cohort they
  administer: moves into, out of and between their cohorts, with reasons. Entries that name only
  the learner (extra attempts, mark moderation, deactivation) and entries about other cohorts stay
  hidden. A filtered viewer sees "Showing entries about the cohorts you administer." above the
  table, and the export is filtered the same way. A cohort viewer gets no History tab.
- A site-level admin's organisation Audit log also lists the site's entries that belong to no
  organisation, marked "Site-wide" beside the target, and the page carries the note "Site-wide
  entries show in every organisation's log." Every other viewer, organisation admins included,
  sees none of those rows, their actors or their count, in the table, the Who filter or the
  export. Read the viewer's rights through `sees_site_level_entries` and its queryset through
  `organisation_entries` (`panels/audit_log/scope.py`); never re-derive either.
- An "Audit log exported" entry belongs to the organisation and describes only the organisation's
  own rows, whoever exported: its count leaves out site-level rows, and its filters leave out a Who
  value that matches only site-level entries. The exported file still holds every row the viewer
  can read.
- A History tab shows no site-level entry to anyone, site-level admins included.
- The last page of the Audit log and of each History tab ends with "History starts on <date>.",
  from `AuditLogEntryTable.get_end_note`, never a per-table template edit. The date is the site's
  oldest entry in the viewer's time zone, the same on every tab, not the tab's own oldest entry. It
  hides when the site has no entries. An empty page shows it only when the When filter's period
  starts before that date. The export does not carry it.
- The When filter's periods run from the viewer's midnight, so its rows never show a day outside the
  period. The educator views run in the viewer's zone (`base/viewer_zone.py`), which the browser
  sends in a cookie; read the zone there, never from a second source.
- Every time in a CSV export is ISO 8601 with its offset, the learners' Last active included.

## Course outline and content previews

The course page has two tabs. Overview holds Course details, Cohort registrations and Direct
registrations. Content holds Course content, then Reference.

The educator course page lists the course outline as the panel framework's ordered-list data
table, with a "Preview" button on every row that has a preview. Every group starts collapsed, and its rows load when
it is opened (`CourseOutlineTable` in `panels/course/content_preview.py`).

- In "Course content", the course details are the table's first row, with the same small
  "Preview" button as every other row, never a button in the panel header.
- A course part, and a form with more than one page, is a group row with its children under it.
  A form with one page is one row, not a group.
- A content preview's type chip reads "Topic", "Form", "Form page", "Quiz", "Quiz page" or
  "Course details". The previewed content sits in the learner's reading column
  (`max-w-reading mx-auto`), as the learner page shows it, never the dialog's full width.
- A multi-page form previews one page at a time, each from its own outline row ("Page 2 of 3:
  Tell us more", with its "Shown only if…" line); the form's own row previews the learner's start
  page: title, intro and the question and page counts, with no button.
- A preview dialog ends in the stepping footer (Previous at the left, Next at the right, no Close;
  `partials/preview_stepping_footer.html`). Each list steps through its own preview sequence
  (`preview_sequence` in `panels/course/content_preview.py`): Course content runs from Course
  details to the last item or page, Reference stays within itself.
- A quiz's own preview row shows a facts block (`_quiz_facts`).
- For a viewer without the question bank viewer role, a quiz's own row shows the muted "Quiz
  questions hidden" in place of Preview, and its page rows show nothing but a comment count. One
  line under the table names the role (`CourseContentPanel.withheld_quiz_note`). The text on the
  quiz's row is the one exception to the panel framework's "a row the viewer cannot act on leaves
  its buttons cell empty" (`partials/course_outline_actions.html`).
- An outline card reads "<number> <icon> <title>", then "Type: <kind>", then its button or
  withheld text in the item footer (`partials/course_outline_card.html`).
- Every outline table on the course page shares one column layout: the `#`, Type and Actions
  columns have fixed widths and Title takes the rest, so stacked outline panels line their
  numbers, types and Preview buttons up in one column each.
- A "Reference" panel follows "Course content" and lists the course's reference parts the same
  way: each part is a group row with its topic rows under it, numbered `1.`, `1.1`, … within the
  panel. It has no details row and its own footer count. A course with no reference parts shows
  "No reference material in this course yet." and no count. It shows the same withheld note and
  opens the same preview as "Course content".
- An outline row's own open comments show as the `comment` icon with a count badge
  (`partials/course_outline_comment_badge.html`) straight after its Preview button or withheld
  text, in the table's last column and in the card's footer. It is a button that opens the same
  preview, with "2 open comments" as help text. A row with no count to show has no icon.
- A closed group row with open comments on rows inside it shows their total, its own included, in
  place of its own count. That badge opens the row and never a preview: a part has none, and a
  form's shows only the form's own comments (`partials/course_outline_comment_total.html`).
- The outline table declares `cards_when_narrow`: it shows as cards at 768, on a phone and beside
  an open quick view, and as a table only where its columns fit.

## Comments on content

People comment on content inside its preview, as in Google Docs. The preview has two columns that
scroll together: the content, then its comments on the right. The dialog fills the screen
(`data-modal-size="full"`), whatever the length of the content.

- The content is a page: a bordered white sheet at the reading width, with a light shadow. The
  comments sit outside its border, and the two are centred together.
- A comment is a white bordered card. The active one has the primary border.

- Selecting text shows a floating `comment` icon button, "Add comment". It opens the comment box
  level with the selection, and the quote is the selection. The icon button at the top of the column
  comments on the whole page.
- The comment box is a text box, the optional tag chips (Unclear, Error, Outdated, Urgent), Cancel and
  Comment.
- A comment sits level with the text it is about, which is highlighted. A comment on the whole page,
  or one whose text is gone, sits at the top; the second shows its quote.
- Below 1024px the comments follow the content and the comment box is pinned to the dialog's bottom
  edge.
- Reply opens a text box inside the comment, never a dialog.
- Resolved comments are hidden, and their quotes unhighlighted, until the reader ticks "Show
  resolved". With JavaScript off they show, marked "Resolved".
- A link from a comment to its content shows the comment in context: it goes to the course's Content
  tab with the preview open, that comment active and in view beside its text, resolved ones included.
  A viewer the preview would refuse gets no link.
- A course part has no preview, so it takes no comments.
- A withheld quiz has no preview, so its comments are out of reach; its count still
  shows, as an icon that is not a button.

## Content comments section

The section (`freedom_ls/educator_interface/panels/content_comments/config.py`) sits inside each
organisation but is site-wide: it lists every comment on the site, whichever organisation is open.

- Reply, Resolve and Reopen share one box at the end of the comment thread in the quick view, never
  a dialog.
- A holder of `triage_content_comments` can open and preview every course on the site, whichever
  organisation owns it, hidden, coming-soon and retired ones included. A quiz's Preview still needs
  `view_course_questions`. The Courses list keeps the organisation's own rows.
- Without `view_cohort` in the organisation they see no cohort or learner facts on the Courses list
  or a course page, and opening a course gives no right to register anyone for it.

## People who wrote something

The author of a comment, a reply or a note is shown as a person is everywhere else in FLS:
`<c-panel-avatar-chip>` with their picture or `initials`, and `display_name`, which is their email
when no name is saved. The date goes beside it. A removed author reads "Deleted user", with the
person icon.

## Submitted answers

A page that shows a learner's submitted answers draws them through the answer templates in
`form_engine/templates/form_engine/answers/`, never through the form's input templates with
`read_only`. A disabled field looks editable.

- Each question's heading reads "n. question text", with no id line.
- A text answer (short or long text, number, date, time, email, URL, phone) reads as plain text
  under a "Learner's answer" label, with its line breaks kept. It sits in the same box as a chosen
  option row: `rounded-md border border-primary bg-primary/5`. Never a callout or admonition look.
- A choice answer (multiple choice, checkboxes, dropdown) lists every option as a row, with a
  round indicator for single-select and a square one for multi-select. The chosen rows carry
  "Learner's answer" and the correct rows carry "Correct answer".
- A file answer names the file and its size, and has no upload controls.

## Course names

A course another organisation owns names its owner wherever an educator reads or picks it, so two
courses with one title stay apart.

- A picker option, a filter choice and a dialog title read "<title> (<owning organisation>)".
- A table cell shows the title with a muted "Shared by <owning organisation>" line under it.
- A course with several owning organisations names them all, comma-separated.
- A course the viewing organisation owns, and a course with no owning organisation, show the title
  alone.
- One label helper on `Course` writes every one of these labels; no surface formats its own.

## Notification links

A notification opens a page only in an organisation whose learners it counts for that educator.
An educator reached through another organisation's learners would land in an interface they
cannot open, so for them the notification carries no link.

## Visual checklist

What QA checks in a screenshot of an educator page, on top of the panel framework's checklist.

- A cohort's Staff list shows each person on one row naming every role that reaches the cohort,
  cohort role first; only a row with a cohort role has Edit roles and Remove from cohort.
- Each instance-page action sits where the Placement table puts it; a Settings tab holds only
  actions that have no home beside the thing they change.
- A log or History table has sort headers and the Who, What and When filters; Who lists only
  people who acted in the entries the viewer can read.
- The Content tab's outline groups start collapsed, and a preview has Previous and Next, not Close.
- The "Course content" outline has the course details as its first row and a multi-page form
  expanded into one row per page; a content preview sits in the reading column, not the dialog's
  width.
- The "Reference" panel after it numbers its parts and topics from `1.`, has no details row and
  shows its own footer count, or "No reference material in this course yet." when empty.
- Stacked outline tables line up: the `#`, Type and Preview columns start at the same x in every
  outline panel on the course page; at 768 and on a phone every outline shows as cards.
- A withheld quiz's own row shows the muted "Quiz questions hidden" and no button, its page rows
  nothing but a comment count, and one line under the table names the role; an outline card shows
  "Type: <kind>" with its button or withheld text 12px below.
- A course another organisation owns shows its owner: "(<organisation>)" after the title in a
  picker, filter or dialog title, a muted "Shared by <organisation>" line in a table cell; the
  viewing organisation's own courses show the title alone, and no label wraps out of its control.
- An educator's notification opens a page in an organisation whose learners it counts; one about
  another organisation's course is plain text, not a link.
- An outline row's open comments are an icon button with a count, straight after Preview; the Preview
  buttons still line up down the column.
- A preview fills the screen at every content length, and its content sits on a bordered page with the
  comments outside the border.
- A preview shows comments on the right from 1024px up, each level with its highlighted text and none
  overlapping; below that they follow the content.
- A link from a comment opens the preview on the course's Content tab with that comment in view.
- The comment box holds one text box, four chips and two buttons. No reason, no quote field.
- A comment is a white bordered card showing a picture or initials, a name (the email when none is
  saved) and a date, with no organisation.
- A page showing submitted answers has no form fields: text answers read as text under "Learner's
  answer" in a thin-bordered box like a chosen option row (no thick start bar), and every choice
  question, a dropdown included, lists its options as rows. Each question heading is "n. text"
  with no id line.
- Every name on the dashboard is a link: tiles, learner, cohort and (when visible) course names. A
  learner or cohort name has a quick view button beside it, in the attention rows and in Cohort
  progress.
- A learner's Courses tab has no row buttons except Reactivate on an inactive registration, and
  Deactivate on one with no course progress record. The quick view beside a course name offers the
  same actions as its learner course page.
- With two cohorts granting the same course, only one of the two learner course pages offers Restart
  course.
- A learner's Courses tab is the table of registrations and nothing else: a course's name is a link
  with a quick view button beside it for a viewer who holds `view_deadlines` or may act on the
  registration. For anyone else it is
  plain text until the learner has completed an item, sat a quiz or recorded learning time. Its Learning time column is
  absent when no course has a minimum.
- A learner course page has a "Back to <learner>" link, no header badge, and these panels:
  badges above a definition list of figures, then Registration for a viewer who may act on it,
  then Pause and policy, Deadlines and Extensions for a viewer who holds `view_deadlines`, Automatic exits and Form answers
  when the run has any (Form answers after Quiz results), Quiz results with every quiz row collapsed
  and a "N quizzes" footer,
  Completed items with its footer count. On a course with a minimum there is also a Learning time
  row (with "Quiz minimum ..." under it), a quick view Learning time row, and a Learning time
  panel with its muted note, a first column headed "Item", one row per opened topic in course
  order with a "Part" row before the topics of each part that has a minimum, and an items
  footer; a course with no minimum has none of these.
- Pause and policy offers Pause course or Resume course, never both. A viewer without
  `change_deadlines` sees the deadline panels with no buttons and no reasons, and an earlier run, a
  completed course and the viewer's own learner page show no deadline buttons. A retired course
  shows only Revoke, and Resume course while it is paused.
- A cohort's Courses tab has a Deadlines column reading "Course default" or "N set for this cohort",
  with Edit deadlines and Extend for cohort; for a viewer without `view_deadlines` the column is
  absent, header included.
- The Edit deadlines dialog has an Item, Inherited value and Current setting header above its rows
  from 768 up, and stacked fields on a phone.
- A deadline dialog shows only the inputs its chosen option uses: none under "Inherit" or "No
  deadline", and in Extend deadline either the days or the new date.
- Every deadline, pause, granted and revoked time names the site's zone, never UTC unless that is
  the site's zone. Every other date-time, and every date of something that happened, reads in the
  viewer's zone, with no zone named, so one event shows the same day everywhere on a page.
- On a learner or cohort page, Edit follows the name in the header on every tab, and the Settings
  tab has no Name panel.
- An inheritable setting reads as its label, an "Inherited from <place>: <value>" line (or
  "Inherited:" over one line per context) and a "Current setting" control, with no Override button
  and no explanatory paragraph. The roles checkboxes are hidden under "Inherit".
- A settings page mixing identity and behaviour shows them on separate tabs.
