# The Staff table overflows its card at 1280px wide

## Observed

On the educator **Staff** page at a 1280x800 viewport, the staff table is wider than its card.
Each name and email in **Staff member** is cut to a few letters ("Hana…", "qa.ho…"), and the
**Staff member actions** column is clipped at the card's right edge, so **Deactivate staff
member** reads "Deactivate sta". The table scrolls sideways inside the card.

It happens once one staff member holds a cohort role on several cohorts: the **Roles** cell
reads "RPL Intake February 2027, RPL Intake June 2026 +1 more" and widens that column. With only
whole-organisation roles, the same table fits.

## Expected

At 1280px, the table fits its card: names stay readable, and every action button shows in full.
A long cohort list wraps inside the **Roles** cell rather than widening the table.

## Why it matters

1280px is a common laptop width. An organisation admin who cannot read the names cannot tell
which row they are about to change. The user manual's Staff captures show the clipped table.

## Reproduce

1. In First Class LMS, run `uv run python manage.py qa_create_cohort_report_tour`, then
   `uv run python manage.py qa_create_question_access_scenario --organisation-slug your-brand`.
2. Set the browser to 1280x800 and sign in as `qa.nonholder@qa.test`.
3. Open the educator interface and select **Staff** in the sidebar.
