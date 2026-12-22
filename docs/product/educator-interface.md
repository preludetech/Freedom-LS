# Educator Interface

_Last updated: 2026-12-22_

## Summary

- Educators work in one panel scoped to one organisation at a time, with Dashboard, Cohorts, Learners and Courses under Teaching, and Staff and Audit log under Administration. Staff is also open to the two staff viewer roles; Audit log is for admins. See [Organisation scope](#organisation-scope).
- The dashboard shows totals, the learners who need attention and each cohort's progress. See [Dashboard](#dashboard).
- Educators add learners by email or CSV file, see whether each is active, pending or inactive, manage their cohorts and course registrations, and deactivate or reactivate them. A quick view previews a learner or cohort without leaving the list. See [Learners](#learners).
- Educators can restart a learner's course, giving a reason. The learner starts again from the beginning, and the earlier run stays readable on the learner's page. See [The learner page](#the-learner-page).
- A mark moderator can award or remove the mark for one question in a learner's completed quiz attempt, giving a reason. The moderated result replaces the system's wherever educators see quiz results, with the system's result kept alongside it. See [The learner page](#the-learner-page).
- An educator can give a learner extra attempts at a quiz with an attempt limit, giving a reason, and revoke the ones the learner has not used. See [The learner page](#the-learner-page).
- Educators see when a presence rule exited a learner automatically, and a question bank viewer can read a learner's answers to surveys and other non-quiz forms in a course. See [The learner page](#the-learner-page).
- Educators see each learner's deadlines, can change or extend them for one learner, a selection or a cohort, and can pause and resume a learner's course. See [Deadlines and pauses](#deadlines-and-pauses).
- Educators can act on many learners or cohorts at once, including everything matching the current filter. See [Bulk actions](#bulk-actions).
- Educators create, rename, deactivate and delete cohorts, and register a cohort for courses. See [Cohorts](#cohorts).
- The Courses list shows each course's visibility and interest count. A course's page shows its details and registrations, where cohorts and learners can be registered, deactivated and reactivated, and an outline of its content and reference material, where any topic or form can be previewed as a learner would see it, stepping from one item to the next, without recording progress. Visibility is read-only here. See [Courses](#courses).
- Organisation admins add staff, assign and deactivate their roles, and deactivate or reactivate them. Cohort admins manage staff on their own cohorts, and two viewer roles can read the staff list. See [Staff and roles](#staff-and-roles).
- Organisation admins and site admins set the organisation's name, logos and bio, its messaging settings, and whether its registration rules act, from Organisation settings under Administration. Cohort and learner pages carry their own messaging settings, each showing the default it inherits. Cohort admins see none of this. See [Organisation settings](#organisation-settings).
- Site and organisation admins see who changed what and when, including changes made in the Django admin, on learner and cohort pages and in an Audit log, and a cohort admin sees it on the cohorts they administer and, for those cohorts only, on their learners. Each log says when its history starts. See [History](#history).
- A cohort's progress report shows on screen, with a PDF to download. See [Reports](#reports).
- Access is granted by role: site admin, organisation admin, organisation staff viewer, organisation staff and roles viewer, question bank viewer, mark moderator, cohort admin or cohort viewer. See [Access control](#access-control).
- Quiz questions, options and correct answers, and learners' answers to other course forms, are shown only to a question bank viewer or a mark moderator, and every view is recorded in the Audit log. See [Courses](#courses) and [Staff and roles](#staff-and-roles).
- **Limits:** the deadline policy is set in the Django admin, overdue learners are not listed as needing attention, and moving or deleting in bulk, restarting courses in bulk, and updating existing learners from a file are not built. See [Limits](#limits).

## Dashboard

![Dashboard with learner, cohort, average progress and needs-attention tiles above the list of learners needing attention](screenshots/educator_dashboard.png)

The dashboard is the first page an educator sees. It covers every active cohort they can see in the current organisation: tiles for learners, cohorts, average progress and learners needing attention, a list of flagged learners across those cohorts, and one progress row per cohort. A cohort larger than the report's learner limit is left out, and the dashboard says so. There are no charts. Learner, cohort and course names link to their pages, the learner and cohort tiles open their lists, and a named learner or cohort also opens its quick view.

A learner with nothing to do yet, because their cohort is not registered for a course, is never flagged as needing attention, and nor is a learner who has finished everything. Overdue learners are not flagged either; see [Limits](#limits). The figures are recalculated every few minutes rather than live, and the page says when they are from. See [Reports](#reports).

## Learners

### The list

![Learners list with search, status filter and Export CSV above a table of each learner's status, cohorts and course progress](screenshots/educator_learners_list.png)

The Learners list shows the learners of the current organisation the educator has access to: learners in cohorts they can see, plus, for an educator holding an organisation-wide role, everyone associated with the organisation, whether or not they are registered for anything yet. Someone studying with more than one organisation appears once per organisation, with only that organisation's cohorts and registrations. The Courses column shows up to three of each learner's courses with their progress, courses with at-risk flags first, naming each flag, then those in progress, and links to the rest on the learner's Courses tab.

Each learner is **Active**, **Pending** (staff created their account and they have not yet set a password and signed in) or **Inactive**. The list shows Active and Pending until the Status filter asks for others, and clearing the filter returns to that view. A learner with no name is shown by email. The list can be searched, filtered and sorted, and **Export CSV** downloads what the list shows (name, email, status, cohorts, courses and last active date), narrowed by the current search and filters. A cohort's Learners tab exports the same way.

### The learner page

![A learner's page with the name and email above Overview, Courses, Messages, Settings and History tabs](screenshots/educator_learner_page.png)

The header shows the name and email, and a badge only while the learner is Pending or Inactive. The tabs are:

- **Overview**: details, cohorts and course registrations. The Cohorts panel is where the learner's cohorts are changed.
- **Courses**: every registration with its progress, status and any at-risk flags. This tab is where the learner is registered for a course. Once a course is started, its name opens, in a quick view or on its own page, that learner's page for the course: their progress, their quiz results with every attempt and the quiz's pass mark, and the items they have completed. For a quiz with an [attempt limit](./learner-experience.md#quiz-attempt-limits), the quiz results and each attempt's review show how many attempts the learner has used and has left, "No attempts left" once they have none, and when their next attempt opens while a wait runs. On a course that sets a [minimum learning time](./learner-experience.md#minimum-learning-time), the Courses tab shows the learner's recorded learning time, set against the quiz minimum where the course has one, so an educator can see why a quiz is not yet open to them. The learner's page for the course adds a topic-by-topic breakdown against each topic's minimum, unfinished topics included, with a row for each course part that has a minimum placed just before that part's topics, and a course with recorded learning time and nothing yet completed can still be opened from the Courses tab. Learning time appears for individual learners only: the learners list shows none, and courses with no minimum show none. A completed attempt opens, in a quick view or on its own page, to show the paper the learner was served, in their order, with their answers and how each question was marked, and whether the learner submitted it, [time ran out](./learner-experience.md#quiz-time-limit), with the time limit that applied, or a [disturbance rule](./learner-experience.md#presence-rule) ended it, with how the learner left and when. An attempt failed by a disturbance still shows its per-question marks, with a note that they are not counted. The paper is shown only to a question bank viewer or a mark moderator; anyone else sees a note in its place. Questions and options read as the learner saw them, even if the quiz has been edited since, and an attempt sat before FLS recorded the served order says so. Each question also names the [question version](./content-editing-workflow.md#compliance-version-control-and-legal-documents) the learner answered, when it was saved and the commit it came from, and whether it is Current, Superseded by a later version or Retired; an attempt made before served papers were recorded takes the version, and the wording, from each answer, and a question with no recorded version reads "Version not recorded". A mark moderator can award or remove the mark for any one question in a completed attempt from its review, giving a required reason; the learner is told when that flips the attempt between passed and failed. The moderated result then replaces the system's in the attempt review and the learner's quiz results, the system's result stays visible alongside it, and each question keeps the history of changes with who made them and why. A moderator cannot change their own attempts, a quiz still in progress, or a question the system does not mark. After a restart the tab also lists the learner's earlier runs of the course, marked as earlier runs; each opens its own page, whose progress, completed items and quiz attempts can be read but not changed.
  - **Automatic exits**: each time a [presence rule](./learner-experience.md#presence-rule) exited the learner from this run of the course, with the page, when it happened, what triggered it, the learner's last interaction and the time allowed. There is no list across learners.
  - **Form answers**: the learner's sittings of the course's surveys and other non-quiz forms, finished or not. Each opens, read-only, with the questions as the learner saw them, the ones they skipped marked "Not answered", and any uploaded files to download. Only a question bank viewer or a mark moderator sees the answers; anyone else sees a note in their place. Answers on a course application are read in the [Django admin](./admin-interface.md#learner-progress).
- **Messages**: when direct messaging is turned on. See [Messaging from a learner](#messaging-from-a-learner).
- **Settings**: the actions with no home elsewhere: the name (shown with the learner's email, which is read-only here), the setup email, and deactivating or reactivating, plus the learner's messaging settings when direct messaging is on (see [Organisation settings](#organisation-settings)). Shown to anyone who may take at least one of them.
- **History**: see [History](#history).

![A learner's page for a course with a minimum learning time: progress figures including the learner's learning time against the quiz minimum, then each topic's learning time against its minimum](screenshots/educator_learner_course_learning_time.png)

Each control sits beside what it changes:

- **Add to a cohort, remove, or move** a learner to another active cohort in the organisation, from the Overview tab's Cohorts panel: Add to cohort under the list, Remove and Move on each row. Each confirmation names the courses the learner loses access to. A move carries course progress across, keeping whichever record is further along for a course both cohorts give access to. Nothing is deleted.
- **Register for a course** from the Courses tab, and deactivate or reactivate a registration from its row on the Overview tab's Course registrations list. Any course that is not coming soon can be registered, but not one that is closed to the learner's organisation, which is refused with a message. Deactivating a registration keeps progress and says whether a cohort still gives access to the course.
- **Restart a course**, from its row on the Courses tab, with a required **Reason**. The learner starts again from the beginning on a new run, and the earlier run is kept as it was (see [course runs](./learner-tracking.md#course-runs)). Only that learner's course is affected: their cohort and its other learners carry on unchanged. A restart cannot be undone, an earlier run cannot be restarted, deactivated or resumed, and a [retired](./content-editing-workflow.md#retiring-removed-content) course cannot be restarted. Restarting needs the same access as deactivating a course registration.
- **Give or revoke extra attempts** at a quiz with an attempt limit, for the learner's current run, with a required **Reason**. A give raises the learner's limit and can also end the wait before their next attempt; a revoke removes only extra attempts the learner has not used. The quiz's own limit does not change, a restart starts the learner with none, and a quiz the learner has passed cannot be given more. It needs the same access as deactivating a course registration.
- **Deactivate or reactivate** the learner, from the Settings tab. Deactivating removes access to this organisation's courses while keeping cohorts, registrations and progress, which return on reactivation. Only staff reactivate a deactivated learner: a deactivated learner who tries to register for a course themselves is refused (see [Self-Registration](./learner-experience.md#self-registration)). A deactivated registration, on an active learner, is reactivated if the learner registers for that course themselves on the site's default organisation.
- **Edit the name**, from the Settings tab. Only a site admin can. Email is the learner's login for every organisation, so it is changed in the [Django admin](./admin-interface.md).

Cohort admins manage membership and course registrations within their own cohorts. Adding, deactivating and reactivating learners, and resending the account setup email, need an organisation admin or site admin. Learners are deactivated here, never deleted. Each action sends a [webhook](./webhooks.md) event.

### Deadlines and pauses

![A learner's course page with the pause state and policy, each deadline with its date and where it was set, and the extensions given](screenshots/educator_learner_course_deadlines.png)

A learner's page for a course lists each due date and the course time limit, whether it comes from the course, the cohort or the learner, how far it has moved, and whether it is overdue. It also shows any pause, every extension given, and the [deadline policy](./admin-interface.md#deadline-policy) on pausing. The learner's Courses tab and quick view show the next deadline, or that the course is overdue or paused.

- **Set deadline** gives one learner their own due date or time limit, or none at all, in place of the cohort's or the course's. **Use default** goes back.
- **Extend deadline** adds days to the whole course, the time limit or one item. An item or the time limit can be extended to a date instead.
- **Revoke** takes an extension back. The deadline returns to its earlier date, which may already have passed, and the extension stays listed as revoked.
- **Pause course** closes the course to the learner until staff choose **Resume course** or an optional resume date arrives. Deadlines not yet met move later by the days paused. The policy's limits on pausing do not apply to staff.

The Registrations panel on a learner's page also has **Extend deadline** and **Pause course** for each course. On a retired course, staff can only resume a pause or revoke an extension.

On a cohort's Courses tab, **Edit deadlines** sets due dates and the time limit for the whole cohort, and learners who join later get them too. A learner who already has their own deadline keeps it. **Extend for cohort** adds days for the cohort's current learners only. **Extend deadlines** does the same for learners selected in a list (see [Bulk actions](#bulk-actions)).

Organisation admins and cohort admins can do all of this, cohort admins for their own cohorts. A cohort viewer sees deadlines and pauses but not the reasons given. Nobody can change their own deadlines here, and a completed course or an earlier run can be read but not changed. A reason is optional, and the learner never sees it. The learner is [notified](./notifications.md) of an extension, a revoke, a pause and a resume, but not of a changed due date.

### Quick view

![Learners list with a learner's quick view open on the right, showing status, cohorts, course registrations and a message box](screenshots/educator_learner_quick_view.png)

Selecting a learner's or cohort's preview control opens a summary beside the list, with a link through to the full page. On a wide screen it sits beside the list; on a phone it opens as a sheet. For a learner it shows email, status, cohorts, course registrations with progress, and when they were last active. Last active is the last time the learner used the site while signed in, not their latest course activity, and reads "Never" for a learner who has not been active. For a cohort it shows status, learner count and courses. Apart from last active, it shows only what the educator could already see on the full page. Last active covers the whole site, so it moves when the learner uses another organisation too. Courses have no quick view.

### Messaging from a learner

When direct messaging is turned on, the learner's quick view shows the latest messages with that learner and a composer to reply, and the learner's Messages tab shows the signed-in educator's own conversation with them. Who an educator may message follows the messaging policy; see [messaging](./messaging.md).

Organisation admins and site admins also see, on the Messages tab, a read-only list of the learner's other conversations with their educators, and can open one to read it. Each open is recorded in the learner's History. No other role has this.

### Adding learners

Organisation admins and site admins add a learner by email, with an optional name and cohort, one at a time: **Add** reports what happened and offers **Add another**, and **Add and add another** goes straight to the next, keeping the cohort. An address that already has an account on the site joins the organisation and keeps its name; a new one gets an account and an **account setup email** with a link to choose a password, which can be resent from the learner's page. A list of people is [imported from a file](#importing-learners). Staff-created people still meet the site's terms and registration forms at first login.

### Importing learners

![Import preview with a count for each row label, the error rows and their reasons, and the table of rows below](screenshots/educator_learner_import_preview.png)

Organisation admins and site admins import larger lists from a CSV file, from the Learners list or into one cohort from its Learners tab, in three steps: upload, preview, result. A downloadable template shows the columns: `email` (required), `first_name`, `last_name` and `cohort`. On a cohort's page everyone goes into that cohort; otherwise `cohort` is matched by name to an existing active cohort. Cohorts are never created from a file, and people are treated as in the Add learner dialog.

The preview labels every row (new account, joined, reactivated, added to cohort, already a member, or error) with counts, before anything is written. Rows with errors are listed with their line and reason on the preview and the result page, can be downloaded as a CSV, and do not stop the valid rows. A file is rejected whole if it is over 1 MB or has more rows than `LEARNER_IMPORT_MAX_ROWS` (default 2000). Imports over `BULK_BACKGROUND_THRESHOLD` rows (default 250) continue in the background with a result page that shows progress; no notification is sent when an import finishes. Background runs need the worker process described in [deployment](./deployment.md#background-tasks). Cohort admins cannot import, and an import cannot update an existing person's details.

### Bulk actions

![Bulk add to cohort confirmation, with the cohort picker above a sentence saying what will change](screenshots/educator_bulk_add_to_cohort.png)

Tick rows in the Learners or Cohorts list, or on a cohort's Learners tab, and a selection bar takes the place of the search and filters above the table, at every screen size, and stays in view while the list scrolls. It shows how many rows are selected and up to four actions, with the rest under **More**, where a destructive action such as removing learners from a cohort is always listed last. **Select all N** extends the selection to every row the filter matches, across pages, and **Clear** empties it. Changing page, sort or filters clears the selection.

- **Learners**: add to a cohort, remove from a cohort, register for a course, deactivate a course registration, extend a course's deadlines, deactivate, reactivate, and resend the account setup email.
- **Cohorts**: register for a course, deactivate a course registration, deactivate and reactivate.

Each action offers only what the educator could do to a single learner or cohort, and each row is checked on its own. Rows the educator may not change are skipped rather than blocking the rest. Nothing runs before a confirmation that says what will change and how many rows will be skipped, and why. Afterwards a result gives the counts (how many changed, how many were skipped and why) and names only the rows that failed. Each row is handled as if done by hand, so [webhook](./webhooks.md) events and emails fire once per learner or cohort changed. A run that happens within the request cannot be closed or cancelled until it finishes; if it fails, the educator is told to reload the list and run it again.

Runs over `BULK_BACKGROUND_THRESHOLD` rows (default 250) continue in the background: the educator can leave the list, and an in-app notification says when the run is done.

## Cohorts

![Cohort page on its Overview tab, with details, course completion and needs-attention list](screenshots/educator_cohort_overview.png)

The Cohorts list shows each cohort in the current organisation the educator has access to, with its status, learner count and registered courses. Inactive cohorts are hidden until **Show inactive** is switched on, and the list can be filtered by course. Creating, deactivating and deleting a cohort, and registering it for a course or deactivating that registration, happen in a dialog over the current page; renaming is a field on the cohort's Settings tab. The list takes [bulk actions](#bulk-actions).

- **Creating and renaming.** A name is all a cohort needs, and names are unique within an organisation. **Save and add another** keeps the dialog open to create several in a row. The name is changed in place on the Settings tab, with the error shown beside the field when the name is taken.
- **Cohort page.** Tabs are *Overview* (details, completion for each registered course and a needs-attention list), *Learners*, *Courses*, *Report* (see [Reports](#reports)), *Settings* (the name, the staff assigned to the cohort with their roles, the cohort's messaging settings when direct messaging is on, deactivation and deletion) and *History* (see [History](#history)). The Learners tab adds learners, and removes or moves one from their row.
- **Registering for courses.** The Courses tab registers the cohort for any course that is not coming soon and not closed to the organisation, and deactivates a registration from its row. Deactivating is reversible and everyone keeps their progress. The confirmation says how many learners lose access and names those who keep it through another registration.
- **Deactivating.** An inactive cohort's registrations give no access to their courses and the cohort becomes read-only, so it takes no membership action. Learners keep their place and progress, and reactivating restores access. See [learner tracking](./learner-tracking.md#what-is-recorded).
- **Deleting.** Only while the cohort has no learners and no course registrations, inactive ones included; otherwise the Settings tab says what still depends on it. Deleting a cohort also deletes the cohort roles held on it.

Renaming, deactivating, reactivating and deleting need an organisation admin or site admin, as does changing the messaging settings of the cohort or of one of its course registrations. A cohort admin can register their own cohort for courses and deactivate those registrations. An organisation admin or the cohort's admin can add staff to the cohort, change a person's role on it and remove them from it, from the Settings tab's Staff list. A cohort admin chooses only among staff they can already see. Adding a new person to the organisation's staff is for organisation admins; see [Staff and roles](#staff-and-roles).

## Courses

![Courses list with each course's visibility, interest, active learners, active cohorts and cohorts](screenshots/educator_courses.png)

The Courses section is scoped to the current organisation, and a course itself cannot be changed here. It lists every published course, plus any course registered to a cohort or learner the educator can see, so a hidden or coming-soon course appears only where this organisation uses it. A course that belongs to other organisations is listed only once one of them shares it with this organisation, and a shared course names the organisation that owns it wherever an educator reads or picks it; see [multi-tenancy and isolation](./multi-tenancy-and-isolation.md#organisations). Cohorts and learners are registered for a course from the course's page, the cohort page or the learner page.

Each course shows its **visibility** (published, coming soon or hidden), its active learner and cohort counts, and the cohorts registered for it. Counts and links include only what the educator can see, and inactive cohorts are not counted. A course's page shows the title and category, the course's details (subtitle, level, duration, time limit, learning outcomes and lesson count), the cohorts registered with each cohort's status, and any direct registrations. These make up the page's *Overview* tab; the content and reference outlines make up its *Content* tab.

From the Overview tab an educator registers a cohort or a learner for the course, deactivates a registration, and reactivates a learner's inactive one, with the same confirmations, reasons and permissions as on the cohort and learner pages. A row the educator may not act on shows no actions, and registering is not offered when the course is closed to the organisation.

The Content tab has a **Course content** outline of the course's parts, topics, forms and form pages; a part can be collapsed, the whole outline shows on one page, and its footer counts the parts, topics, forms and form pages it holds. **Preview** beside a topic, form or form page, and beside the course details, shows it as a learner would see it, in a wide dialog. A preview is read-only: nothing can be submitted, and opening one records no learner progress. Non-quiz forms show the answer key. Previewing a quiz shows its questions, options and correct answers, so it needs the question bank viewer or mark moderator role; each quiz preview is recorded in the [Audit log](#audit-log). Without either role a quiz's Preview is shown disabled with the reason, and stepping with **Previous** and **Next** skips quizzes. A quiz page that draws questions from a pool says how many each attempt draws out of how many, and still lists the whole pool with the answer key; the quiz's question count is what one attempt serves. A quiz's own preview also lists its pass mark, its time limit (or that none is set), how many attempts a learner gets and the wait after a failed attempt (or that there is no limit or wait), and its other settings, such as whether it shows incorrect answers and what it shuffles. **Previous** and **Next** step through the outline the preview came from without closing it. Parts cannot be previewed. A **Reference** outline lists the course's [reference parts](./content-editing-workflow.md#course-frontmatter-options) and their topics, and a topic there previews the same way; a course with none says so. The outline and previews are shown even while the course's outline is still marked in development for learners, with a notice saying learners cannot see it yet. Anyone who can open the course page can preview its content, except quizzes. The quick view on the Learners and Cohorts lists is a side summary of a person or group; a course's Preview shows its content.

![A form preview open over a course page: the form's title marked Preview, its questions, and Previous and Next](screenshots/educator_course_content_preview.png)

Each course also shows an **interest count**: the learners who have expressed interest through the coming-soon waitlist, counted site-wide rather than per organisation and shown for every course, so a launched course still shows the demand it attracted. Who expressed interest, and when, is read in the Django admin; see [admin interface](./admin-interface.md).

Visibility is set only in the course's content frontmatter and takes effect on import; see [content editing workflow](./content-editing-workflow.md). Learners' experience of coming-soon and hidden courses is in [learner experience](./learner-experience.md).

## Staff and roles

![Staff list with each staff member's organisation roles and their role on each cohort, an Edit roles button for each person, and an Add staff member button](screenshots/educator_members.png)

Staff are the people who help run an organisation, whether or not they teach. A staff member holds one or more roles in the organisation, or none yet:

- **Organisation admin**: manages learners, cohorts and staff in this organisation.
- **Organisation staff and roles viewer**: sees who is on the organisation's staff and the roles they hold, and changes nothing.
- **Organisation staff viewer**: sees who is on the organisation's staff, without their roles, and changes nothing.
- **Question bank viewer**: sees quiz questions, options and correct answers in course previews, cohort reports and learners' quiz attempts, and learners' answers to other course forms, and changes nothing. Each view is recorded in the [Audit log](#audit-log).
- **Mark moderator**: awards or removes the mark for a single question in a learner's completed quiz attempt, giving a reason that is kept in the [Audit log](#audit-log). Sees every learner and cohort in the organisation, and each question's correct answer.
- **Cohort admin**: manages the learners and course registrations in their cohorts, and the staff on them.
- **Cohort viewer**: sees the learners and progress in their cohorts, and changes nothing.

The two staff viewer roles open the Staff section and no other section. The question bank viewer opens no section by itself: it adds question detail to what the person's other roles already let them reach. Of the other roles only Mark moderator carries it, so an organisation admin who needs to see question detail is given it as well. Likewise no other role can change marks, so an organisation admin who moderates marks is given Mark moderator too. A further role, **site admin**, gives full access to every organisation on the site. It is not given from this interface (see [Limits](#limits)), and a site admin is listed as staff of an organisation only through a role they hold in it. A learner is a staff member only if they also hold one of these roles.

The Staff section is open to organisation admins, site admins and the two staff viewer roles. It lists each staff member with their organisation roles and their role on each cohort, and a person's quick view adds who gave each role and when. The list can be searched by name, email or cohort, and filtered by role. An organisation staff viewer sees names only. From it an organisation admin can:

- **Add a staff member** by typing a name or a full email. Matches appear as you type, drawn from the organisation's staff and active learners; a full email also reaches an account that is not yet in the organisation. An existing account shows that person's name and email before anything is saved; a new address gets an account and an [account setup email](#adding-learners). The admin then sets the person's roles as in **Edit roles**, or adds them with no roles yet.
- **Edit roles.** One dialog sets every role a person holds: any number of organisation roles, and Cohort admin, Cohort viewer or no role on each cohort. A review step lists what will be added and deactivated, and the changes are saved together or not at all. Roles the admin cannot change are shown but locked. Someone who loses a role keeps their account and any place as a learner.
- **Deactivate a staff member**, which stops everything they can do in this organisation while keeping their roles, and **reactivate** them.

![Edit roles dialog with a checkbox for each organisation role and a role choice for each cohort](screenshots/educator_edit_roles.png)

Admins can give only roles at or below their own; organisation admins grant the question bank viewer and the mark moderator, and a cohort admin cannot. A change that gives someone access they did not have, or takes access away, is confirmed first and says what changes. Organisation roles add up, and a cohort role does not extend to cohorts created later. The person is not notified when a role is assigned or deactivated, a setup email cannot be resent from this section, and staff members have no page of their own. Adding a staff member, role changes and staff deactivations are recorded in the [Audit log](#audit-log).

## Organisation settings

Organisation settings, under Administration, is where an organisation's name, branding, messaging policy and registration rules switch are set. It is open to organisation admins and site admins only; an organisation admin cannot reach another organisation's settings.

- **Profile**: rename the organisation, to a name no other organisation on the site has; upload, change and remove the organisation's three logos (for light backgrounds, for dark backgrounds, and the profile logo), each with a preview of where learners see it, and edit the organisation's bio. Uploads are checked as described in [security and data handling](./security-and-data-handling.md).
- **Settings**: the organisation's messaging settings: whether learners can message their educators, others in their cohort and others on their course, and which educator roles the organisation's learners can message. Shown when [direct messaging](./messaging.md) is turned on. With the optional HR attributes app installed, also the switch that decides whether the organisation's [registration rules](./hr-attributes.md#registration-rules-switch) act.

Cohort and learner pages have messaging settings on their Settings tab, and a course registration, from a cohort's or a learner's Courses tab, has a Messaging settings action for whether learners can message others on that course. Each setting shows the default it inherits and where that default comes from, and the admin keeps it or overrides it with Open or Closed. An inactive cohort or learner shows its settings read-only. The site's own messaging settings are set in the [Django admin](./admin-interface.md#messaging-configuration).

An organisation chooses among the organisation and cohort roles that can see learners, such as organisation admin and cohort admin; site-wide roles are the site's to offer. Its choice replaces the site's for those roles, and choosing none offers none of them.

Every change is recorded in the [Audit log](#audit-log) with each setting's old and new value, and a cohort's or learner's messaging change also shows on its History tab.

## History

### History tabs

![A cohort's History tab listing when, who, what, target and details for each change](screenshots/educator_history.png)

FLS records who changed what, and when, for the actions educators take here and for changes made in the Django admin: learner changes, cohort membership and course registrations, deadline changes, extensions and pauses, extra quiz attempts given and revoked, cohort changes, and staff roles and deactivations. The record shows as a **History** tab on a learner's page and on a cohort's page. A move between cohorts appears on the learner and on both cohorts. Each entry is one line showing when, who and what, with any description, reason and, for a bulk change, the entries it made opening beneath it; the cohort tab also names the person each row is about. A History tab sorts on its columns and filters by who, what and when, as the Audit log does. Deleting a cohort also records each role that went with it, and the learner's History tab shows each time an admin opened one of the learner's conversations and each time someone was shown the questions in one of the learner's quiz attempts or read their answers to another course form, and each download of an answer file. Changes with no user behind them show as "System". A History tab shows no site-wide entries (see [Audit log](#audit-log)). It ends with a "History starts on" line giving the date of the site's first recorded entry, so nothing earlier should be expected.

### Reasons

![Deactivate dialog for a learner, saying what is kept and offering an optional Reason shown only to staff](screenshots/educator_confirm_with_reason.png)

Confirming a removal or deactivation (removing a learner from a cohort, deactivating a course registration, deactivating a learner or cohort, deleting a cohort, deactivating a role, deactivating a staff member) offers an optional **Reason**, shown in the history to staff only. Every confirmation says what stops, what is kept and how to undo it. A restart is the exception: its Reason is required, and its confirmation says it cannot be undone.

### Audit log

![Audit log table of when, who, what, target and details, with an Add filter control](screenshots/educator_audit_log.png)

The Audit log, under Administration, lists the current organisation's entries, newest first, sorted by any column and filtered by who, by what and by when, and names the person each row is about. The Audit log and both History tabs export to CSV with their current filters, and each export is itself recorded in the Audit log. Only site admins and organisation admins see the Audit log. A cohort admin sees the History tab of a cohort they administer and of each learner in it. On a learner, they see only the entries about the cohorts they administer, such as a move in or out with its reason, and their export holds the same entries; entries about the learner alone, and about other cohorts, stay with site and organisation admins. Cohort viewers see none of these.

The Audit log also holds changes made in the Django admin: records added, changed, deleted and exported, and bulk admin actions. It also holds changes to site administrator roles, changes to registration rules and each time a rule runs, and each cohort report request and download. Some entries belong to no organisation, for example an edit to a user. Site admins see these in every organisation's Audit log, marked "Site-wide". Organisation admins and cohort admins never see them, and History tabs show none. The Audit log ends with a "History starts on" line, so a reader can tell the log has nothing from before that date. For which admin fields keep old and new values, see [admin interface](./admin-interface.md#audit-log-coverage).

Every time question detail is viewed, in a course preview, a cohort's Report tab or a learner's quiz attempt, the Audit log records who viewed it, which quizzes it covered and where. Reading a learner's answers to another course form, and downloading a file from them, is recorded too. Superusers are logged like everyone else. The entry belongs to the viewer's organisation, so for a course shared from another organisation the owning organisation's Audit log does not show it.

Every mark change is recorded in the Audit log and the learner's History tab, with the quiz, attempt and question, the old and new mark, the quiz score before and after, the mark moderator and their reason.

Every give and revoke of extra attempts is recorded in the Audit log and the learner's History tab, with the quiz, how many, the learner's limit before and after, who made the change and their reason.

A superuser who force deletes a learner, or a user with learners, leaves a "Learner force deleted" entry in each affected organisation's log, with the reason and how many of each kind of record were erased; see [security and data handling](./security-and-data-handling.md).

Not recorded: logins, changes made in a Django admin that is not built on the site-aware bases, and anything before the "History starts on" date (there is no backfill). The log has no search, and entries cannot be edited or undone. For how long entries are kept and how they are protected, see [security and data handling](./security-and-data-handling.md#audit-log-built).

## Reports

![A cohort's Report tab with a Downloads table and a Generate report button beside its title, above the on-screen cohort report](screenshots/educator_cohort_report.png)

A cohort's **Report** tab shows the [cohort report](./reports.md) on screen: the cohort at a glance, the learners needing attention, a progress summary per course with quiz scores, and the quiz confusions. The confusions show question and option text, so only a question bank viewer or a mark moderator sees them; everyone else sees a note in their place. Each load or refresh that shows them is recorded in the [Audit log](#audit-log). Per-learner detail stays in the PDF. An educator with the report download capability generates the PDF from the same tab, with a button beside the Downloads title, and the table under it lists the last five finished reports with who generated each one and when. A report that has not finished after ten minutes can be started again. While the cohort is over the report's learner limit the button is disabled and the reason sits beside it.

On-screen figures, here and on the dashboard, are recalculated every few minutes (see `REPORTS_SCREEN_CACHE_SECONDS` in [configuration and extension](./configuration-and-extension.md#settings-reference)) and each page says when its figures are from. Adding or removing a learner, or registering a course or deactivating a registration, shows at once; new progress shows at the next recalculation, or when the Report tab's Refresh is pressed.

## Organisation scope

The educator interface is scoped to one **organisation** at a time. See [multi-tenancy and isolation](./multi-tenancy-and-isolation.md#organisations) for what an organisation is and where the isolation boundary sits. Organisations are created by a superuser from the switcher.

The current organisation is part of every page's address, so two browser tabs can sit on two organisations at once and any page can be linked to directly. A switcher at the top of the sidebar names the current organisation. It opens a list to switch between organisations where an educator can reach more than one, and always for a superuser. Switching while viewing a cohort or learner that does not belong to the new organisation returns to the equivalent list with a notice.

A superuser's list ends with **Create organisation**, which asks for a name and, on saving, opens the new organisation. No role grants this, so an organisation admin does not see it. On a site with no organisations yet, a superuser is offered the same dialog; anyone else gets "not found".

![Organisation switcher open in the educator sidebar](screenshots/educator_organisation_switcher.png)

## Access control

Access comes from **role assignments**; permissions granted on a cohort or organisation in the Django admin have no effect here. The roles are described in [Staff and roles](#staff-and-roles).

A person holding several roles gets all of them. Question detail needs the question bank viewer or mark moderator role held on the organisation; a role held only on a cohort does not give it. A role on an organisation covers every cohort in it, including ones created later; a role on a cohort covers that cohort and its learners. Organisation and cohort roles count only while the person is an active staff member of that organisation: deactivating a staff member switches off their access without deleting their roles, and reactivating restores it. A person whose role is switched off this way is told so when they open the educator interface, with the role and the organisation named. Organisation admins can assign roles only within their own organisation. Organisation settings and every messaging setting are for organisation admins and site admins only. A person can change their own organisation or cohort role wherever they could give that role to someone else. Nobody can deactivate their own staff membership. An organisation's last admin can have the role deactivated, or be deactivated as a staff member, only by a site admin.

Listings and detail pages are limited to what the educator's roles cover, and an educator who opens a page outside their access gets the same "not found" as for a record that does not exist. Every write is checked before it runs, and a control the role does not allow is hidden rather than shown disabled. The one exception is Preview on a quiz in a course outline: an educator with neither the question bank viewer nor the mark moderator role sees a disabled "Needs permission" button in its place, so they can tell why the quiz cannot be previewed. If an educator acts from a page that was open when their access was removed, or the record has left their access, a dialog says the action can no longer be used there and names who to ask: the organisation's admins by name where the educator may see them, otherwise "an administrator".

All queries stay scoped to the current site, so nothing here crosses a tenant boundary. See [multi-tenancy and isolation](./multi-tenancy-and-isolation.md).

The interface is built on the open-source panel framework, whose [reference](https://github.com/preludetech/django-panel-framework/blob/main/docs/reference.md) covers the settings and building blocks a project uses to add or change pages like these.

## Accessibility and small screens

![Learners list at phone width, with each learner as a card showing status, cohorts, courses and last active](screenshots/educator_learners_mobile.png)

The interface is designed for phones as well as desktop. On a phone, tables become cards, filters open in a sheet, sorting is a menu of columns, and the quick view is a sheet; controls are at least 44px high on phones. Both themes, default and first class, are light only: there is no dark mode.

Every action works by keyboard. Dialogs and the quick view take their names from their headings, move focus in when opened, close on Escape and return focus afterwards; tables are labelled and mark the sorted column; and results and notices are announced to screen readers. Text and borders are designed to meet WCAG contrast targets in both themes.

Dialogs also work with JavaScript turned off: they open, submit, show their errors and cancel, and the educator lands back on the same page with its filters, sort and page kept. The quick view and the choice of staff roles still need JavaScript.

Not done: no screen reader (NVDA, VoiceOver or TalkBack) has been run through the screens, only a browser check of names, announcements and keyboard flow. Inline links inside table cells and the footer's Terms and Privacy links are smaller than 44px on a phone.

## Limits

These are not available in the educator interface:

- **Bulk operations**: moving several learners between cohorts, deleting in bulk, and bulk actions on Staff. Imports cannot import anything but learners.
- **Email changes**: a learner's email is changed in the [Django admin](./admin-interface.md).
- **Deleting a learner**: learners are deactivated, never deleted, here.
- **Site admin**: the role is not assigned or deactivated from the educator interface, nor from the Django admin.
- **Deadlines**: the deadline policy is set in the [Django admin](./admin-interface.md#deadline-policy), and overdue learners do not appear in needs-attention lists. When the deadline policy's notify-educators setting is on, educators get a rolled-up "Missed deadlines" in-app notification that opens the cohort page, or the course page for individually registered learners; see [notifications](./notifications.md). An item the course gives no due date cannot be given one, and a cohort's deadlines can be changed only while it has a current learner on the course. Learners cannot ask for an extension, and courses cannot be paused in bulk.
- **Quiz attempts**: a learner's attempt count cannot be reset, extra attempts cannot be given to many learners at once or at a quiz with a wait but no attempt limit, and an organisation cannot turn extra attempts off; see [quiz attempt limits](./learner-experience.md#quiz-attempt-limits).
- **Mark moderation**: marks change one question at a time in one attempt; a quiz's total cannot be overridden, one change cannot cover several attempts, and a learner cannot appeal a mark from FLS.
- **Restarting a course**: a restart cannot be undone or done to many learners at once, and learners have no way to restart a course themselves.
- **Dark mode**: neither theme has one.

Educators cannot send email to learners from FLS, and there is no group or broadcast messaging; see [messaging](./messaging.md#not-built). Remaining gaps are in the [roadmap](./roadmap.md).
