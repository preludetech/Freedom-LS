---
name: reference-qa-command-site-arg-styles
description: Which qa_ commands take the site as a POSITIONAL arg vs a --site-name option, plus the required-option surprises; saves a failed run every time a QA plan lists them all as "cmd DemoDev"
metadata:
  type: reference
---

The `qa_*` commands are NOT consistent about how the site is passed. QA plans
routinely write `qa_x DemoDev` for all of them; two of the popular ones then
exit 2 with `Error: Got unexpected extra argument (DemoDev)`.

POSITIONAL `SITE_NAME` (`@click.argument("site_name")`):
`qa_create_course_visibility`
(default DemoDev), `qa_create_course_access_types` (default DemoDev),
`qa_create_rich_dashboard_learner` (default DemoDev),
`qa_create_course_player_learner` (default DemoDev),
`qa_create_organisations` (default DemoDev).

**`qa_create_organisations` is the one QA plans get wrong most often.** Its own
module docstring shows `--site-name DemoDev`, but the signature is
`@click.argument("site_name", default="DemoDev")`, so the documented form exits
with `Error: No such option: --site-name`. Meanwhile
`qa_create_report_fixtures` / `_cohort` / `_course` all use `--site-name`.

`--site-name` OPTION (no positional accepted):
`qa_create_organisation_scenarios`, `qa_create_password_reset_learner`.

Required-option surprises:
- `qa_reset_learner_progress` REQUIRES `--learner EMAIL`. Bare it exits 2 with
  `Error: Missing option '--learner'.` (QA plans list it bare.) Site is
  `--site-name` (default DemoDev); scope with repeatable `--course-slug`.
- `qa_complete_form` takes POSITIONAL `SITE_NAME` **and** required `--cohort-name`
  and `--form-slug`. It is **cohort-scoped, not learner-scoped**: there is no
  `--learner` flag, so it completes the form for EVERY member of the cohort
  (skipping anyone who already has a `FormProgress` for that form). To use it on
  one learner you must first put that learner in a cohort of their own.
  `demodev_quizqa@email.com` has ZERO cohort memberships, so the command cannot
  reach them at all as written; a nonexistent/empty cohort exits with
  `No learners found in cohort '<name>'.`
- `qa_create_bulk_learners --cohort-name X` takes `--course-slug` (repeatable, OPTIONAL); without
  it the cohort has its learners but zero course registrations, so the educator
  course-progress matrix has nothing to show.

Cohort defaults: `QA Progress Demo Cohort` (9 learners),
`QA Large Cohort` (25 learners, paginates at 20/page),
`QA Empty Learners Cohort` (0 learners).
