# Bugs met while rendering the user manual (manual-render-2, 2026-12-09)

Three bugs from the render of nine manual flows on the `manual-render-2` branch. None of the
screens involved is customised by First Class LMS, so each fix lands in FLS or in the panel
framework package. Each bug records what was seen; the fix is left to whoever picks it up.

## 1. The Staff table hides names and actions at 1280px, even when filtered to one row

The idea `user-manual-bugs-render-2026-12-09-upstream` already records this overflow. This run
adds a worse case: filtering the table does not help.

### Observed

On the educator **Staff** page at 1280x800, as an organisation admin:

- With all 8 Your Brand staff listed, the table is 1208px wide inside a 958px card that scrolls
  sideways. **Staff member** cuts names to about four letters ("Bian…"), and **Staff member
  actions** (**Add role**, **Deactivate staff member**) is off-screen until the reader scrolls.
- Searched to one row ("Ayesha"), the table is still 1163px wide. **Staff member** shrinks to the
  "AP" initials and the eye icon, with no name at all. **Add role** stays off-screen.

The **Roles** cell causes it: Ayesha Patel's lists four cohorts, and Bianca Smit's lists
several, and the cell widens the table instead of wrapping.

### Expected

At 1280px the table fits its card. Names stay readable, every action shows, and a long cohort
list wraps inside the **Roles** cell.

### Why it matters

An organisation admin who cannot read the name cannot tell which row they are about to give a
role to. The manual's give-a-staff-role and give-access-to-quiz-questions pages have to tell the
reader to scroll the table sideways.

### Reproduce

1. In First Class LMS, run `uv run python manage.py qa_create_your_brand_world`, then
   `uv run python manage.py qa_manual_staff_roles`.
2. Set the browser to 1280x800 and sign in as `riaan.botha@yourbrand.test`.
3. Open the educator interface and select **Staff**. See the unfiltered table.
4. Search for "Ayesha". See the single row with no name and no visible **Add role**.

Evidence: `docs/user_manual/images/educator-give-access-to-quiz-questions-03.png` (no name, no
actions) and `-04.png` (scrolled to show **Add role**).

## 2. A learner's Courses tab shows no Retired badge on a retired course

### Observed

As an organisation admin, open **Learners**, then Kyle Govender, then the **Courses** tab. The
card for UASOC Operations Manual Workshop 2025, a retired course, has no **Retired** badge. It
shows Progress 0%, last completed Workshop Check (8 Dec 2026), and a **Restart course** button.

The same course carries a **Retired** badge in the Learners list, in the cohort's
**Registrations** panel and in the cohort report.

### Expected

The learner's **Courses** tab marks the retired course **Retired**, as the other educator screens
do.

### Why it matters

An educator on the learner's page cannot tell that the course is retired, and may restart a
course nobody can take any more.

### Reproduce

1. Run `uv run python manage.py qa_create_your_brand_world`, then
   `uv run python manage.py qa_manual_retire_content`.
2. Sign in as `riaan.botha@yourbrand.test`, open the educator interface, then **Learners**.
3. Open Kyle Govender and select the **Courses** tab.

Evidence: no capture; this tab is not a step on the manual page.

## 3. A retired course's report shows every learner as Not started

### Observed

On the cohort **Report** tab for Commercial Refresher Group 2026, the table for the retired
course UASOC Operations Manual Workshop 2025 shows every learner as **Not started** with 0 of 0
items. That includes Kyle Govender, who passed Workshop Check at 100%. Progress is counted against
the course's live items, and a retired course has none.

### Expected

The report does not say a learner never started a course they have recorded work on. It may
show the work done before retirement, or a status that says the course is retired.

### Why it matters

An educator reading the report would think nobody did any work on the course, which is false.

### Reproduce

1. Run `uv run python manage.py qa_create_your_brand_world`, then
   `uv run python manage.py qa_manual_retire_content`.
2. Sign in as `riaan.botha@yourbrand.test`, open the educator interface, then **Cohorts**.
3. Open Commercial Refresher Group 2026, select **Report**, and read the UASOC Operations Manual
   Workshop 2025 table.

Evidence: `docs/user_manual/images/educator-spot-retired-content-03.png`.
