# Idea: the Learners table is wider than its card at 1280px

## What

At 1280px wide, the educator Learners table is wider than the card it sits in. The last column,
**Last active**, runs past the card's right edge.

Make the table fit its card at 1280x800 with every column inside it, and keep each learner's name
and email whole.

## Why

1280px is an ordinary laptop width and one of the QA viewports. An educator on it has to scroll
sideways to read when a learner was last active.

## History

The earlier bug is bug 1 in
`spec_dd/3. done/2026-12-16_05:20_user-manual-bugs-render-2026-12-09-manual-render-1-upstream`:
the Learners table cut names and emails short at 1280px ("Thab…"). Its fix went into
django-panel-framework v0.18.1: `panel-person-link` keeps a minimum width (`[td_&]:min-w-84`) when
it sits in a table cell and has a second line. On the FLS side the Courses cell
(`educator_interface/data-table-cells/learner_courses.html`) was capped at `max-w-56`.

That fix made the Learner column wide enough for a full email, and the table grew with it. On
v0.18.1 the Last active column was cut by the card edge. FLS now pins v0.19.0 and the table is
still wider than its card.

## Analysis from the upgrade run

The run that upgraded the package measured the columns and found the Courses column takes 300px.
These are that run's findings, not re-measured for this idea:

- The lasting fix is in FLS: the Courses column gives up width.
- The person cell keeps the package's minimum width, so emails show in full. The Learner column
  takes no FLS width class and does not opt out with `[td_&]:min-w-0!`.

## Settled

- The fix is in FLS, not in django-panel-framework.
- The Learner column keeps the package's width floor.
- The Courses column is the one that gets narrower.

## Open until the spec

- How narrow the Courses column goes, and what a course title does when it no longer fits. The
  earlier spec tried `max-w-32` and reverted it because it cut titles to "QA Progress Cour…".
- Whether the cohort Learners tab and a course's registrations table, which share the Learner
  column, overflow at 1280px too.
- Why `test_learners_table_fits_its_scroll_container_at_1280` in
  `educator_interface/tests/playwright/test_learners_table_layout.py` did not catch this. It
  compares the table with the box that scrolls it, which may not be the card edge the eye sees.

## Reproduce

As an organisation admin, open the educator interface at 1280x800, then **Learners**, on a site
whose learners have courses and cohorts.

## Resources

- `freedom_ls/educator_interface/panels/learner/data_tables.py`: the table's columns (Learner,
  Status, Cohorts, Courses, Last active).
- `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learner_courses.html`:
  the Courses cell.
- `freedom_ls/educator_interface/tests/playwright/test_learners_table_layout.py`: the layout tests
  from the earlier fix.

Found during the django-panel-framework upgrade run, 2026-12-17.
