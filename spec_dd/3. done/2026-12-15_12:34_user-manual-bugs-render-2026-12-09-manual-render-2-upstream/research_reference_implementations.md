# Research: reference implementations

Confidence note: only Canvas and Open edX were searched in this run. The Moodle, Chamilo and table-library points come from background knowledge and are marked "unverified". Re-check them before citing in a spec.

## Archived / concluded courses in progress views

### Canvas (verified via docs and university guides)
- Concluding a course keeps it reachable under Courses > All Courses. It leaves the dashboard. Participants stay enrolled.
- Students keep read access to content and grades. The instructor cannot change the gradebook.
- Concluded enrolments are hidden from the default gradebook view. The instructor must opt in to see them through the Gradebook "Concluded Enrollments" filter.
- Takeaway: progress and grades are kept as a frozen record. The status is explicit ("concluded") and read-only. Canvas does not recompute progress against current content.
- Sources:
  - https://community.canvaslms.com/t5/Student-Guide/How-do-I-view-my-grades-in-a-concluded-course/ta-p/492
  - https://www.celt.iastate.edu/course-conclusion-in-canvas/
  - https://help.ohio.edu/TDClient/30/Portal/KB/Article/851/Viewing-Student-Information-After-Their-Course-Access-Concludes

### Open edX (verified, partly)
- Archived courses (past the end date) stay viewable. The learner dashboard offers "View Archived Course".
- Graded submissions are blocked, so grades are frozen. The Progress page still shows the final grade.
- Status in reports: the Learner Progress Report marks a learner "Failed" after the end date if they missed the minimum grade. This is a status derived from the frozen state, not "Not started".
- Sources:
  - https://docs.openedx.org/en/ulmo/learners/SFD_content_availability.html
  - https://support.edx.org/hc/en-us/articles/207201017
  - https://groups.google.com/g/edx-code/c/--Ig0y_uq9M/m/mxKU_PN4CQAJ

### Moodle (unverified, from background knowledge)
- Hiding a course (visibility off) or letting it pass its end date does not delete completion data. Course completion and grade records stay in the DB.
- Reports (Course completion report, Grader report) read stored `course_completions` and grade rows. They do not recount live activities. Past courses move to the dashboard "Past" filter.
- Self-enrolment and "unenrol" controls disappear once the enrolment period ends or the enrolment method is disabled.

### Chamilo (unverified)
- Sessions have an end date. After it, learners get read-only access and their tracking data (progress %, scores) stays in the tracking tables. Reports still show the stored progress.

### Cross-system pattern
1. Progress is read from a stored or frozen record, not recomputed from the live item list. This is the fix pattern for bug 3.
2. An explicit status label (concluded, archived) sits next to the data. This is the fix pattern for bug 2.
3. Write actions (restart, re-enrol, submit) are disabled or hidden once the course is closed. Learners keep read access.
4. Concluded enrolments are sometimes filtered out of default staff views and shown on request. This is a possible option, but the idea asks for the work to stay visible.

## Wrapping a badge-list cell while keeping actions visible

These come from background knowledge and are unverified. They are consistent patterns, so check the URLs before relying on them.

- Common CSS recipe: put the badges in a `flex flex-wrap gap-1` container. Give the cell a `min-w-0` and a `max-w-*` or percentage width. Use `table-layout: fixed` or `w-full` on the table so the cell wraps instead of growing the table. Flex children and `white-space: nowrap` badges are what usually force the width.
  - Tailwind flex-wrap: https://tailwindcss.com/docs/flex-wrap
  - Tailwind table-layout: https://tailwindcss.com/docs/table-layout
- Tailwind UI and Flowbite tables: the markup puts `whitespace-nowrap` on the name and action cells only. Variable-length cells (tags) are left to wrap. The actions column is a narrow `text-right` last cell. Flowbite: https://flowbite.com/docs/components/tables/
- GitHub organisation members table and GitLab members table: each is a list or card row, not a strict table. GitLab's members table (Pajamas design system) puts the role/badges in a wrapping flex area. The actions dropdown stays at the row end. GitLab Pajamas: https://design.gitlab.com/components/table
- django-tables2: columns take `attrs` for the `td` class, so a CSS class can be set per column. It has no built-in wrapping. https://django-tables2.readthedocs.io/en/latest/pages/column-attributes.html
- Django admin: change-list cells wrap by default (no `nowrap` except date columns). Many-valued columns are joined strings. The admin's actions column is the first column (checkbox), so it never goes off-screen. Admin CSS: https://github.com/django/django/blob/main/django/contrib/admin/static/admin/css/changelists.css
- Sticky actions column: for tables that must scroll, `sticky right-0` on the last column with a background keeps actions visible. This is a fallback, not the first choice.

## Suggested direction for the spec
- Bug 1: wrap the badges (`flex-wrap`), constrain the Roles cell width, and keep nowrap only on the name and actions cells. Check that the panel framework cell template does not force `nowrap` on every cell.
- Bug 2: reuse the Retired badge component already used on the other educator screens in the learner Courses tab. Hide or disable Restart course for a retired course.
- Bug 3: count progress from the learner's recorded completions, not the live item set. Alternatively show a "Retired" status in place of "Not started 0/0". Canvas and Open edX both show the frozen result and mark the course status.

status: ok
