# QA data conventions for FreedomLS

`sdd:qa-data-helper` reads this file before it creates, resets or deletes development data. Paths are from the project root.

## Factories first

Create data with factory_boy factories (conventions, including the `SiteAwareFactory` base: `claude_plugins/fls-dev/resources/factory_boy.md`). Search `tests/`, each app's `factories.py`, `conftest.py` files and the `qa_helpers` app for an existing factory before writing a new one. A new factory goes in the app that owns the model.

## The `qa_helpers` app

Only the manual's seeds and the general tools below live in `qa_helpers/management/commands/`. A seed carries a `dev_tooling` test of its re-run (a second run adds no rows, audit entries included) and of its names. Any other `qa_helpers` command carries no test unless it deletes data; a test for a deleting command carries the `dev_tooling` marker.

### Kept commands

A command is kept only if the manual's flows run it, First-Class-LMS runs it, or it is one of the general tools. Data for one QA run is made on the spot and never committed.

- Manual seeds (named in `.claude/user-docs/flows.md` or `config.md`): `qa_apply_persona_map`, `qa_create_attempt_review_scenario`, `qa_create_audit_log_history`, `qa_create_content_repo_scenario`, `qa_create_course_content_preview`, `qa_create_course_restart_scenario`, `qa_create_deadlines_seed`, `qa_create_direct_messaging_scenario`, `qa_create_disturbance_quizzes`, `qa_create_extra_attempts_scenario`, `qa_create_force_delete_users`, `qa_create_form_answers_scenario`, `qa_create_fresh_course_learners`, `qa_create_learner_administration_scenario`, `qa_create_manual_deadline_changes`, `qa_create_manual_public_profile`, `qa_create_mark_moderation_scenario`, `qa_create_multiselect_quiz_scoring`, `qa_create_question_access_scenario`, `qa_create_quiz_declaration_scenario`, `qa_create_report_cohort`, `qa_create_retire_walkthrough_scenario`, `qa_create_seeded_courses`. Commands those seeds call: `qa_create_public_profile_scenario`, `qa_create_educator_deadlines_scenario`, `qa_create_retired_content_scenario`, `qa_create_cohort_administration_scenario`, `qa_create_clean_applicant`, `qa_create_standalone_form_sitting`, `qa_create_dashboard_paging_fixtures`, `qa_seed_attempt_status`.
- First-Class-LMS (run from its `apps/` or `system_qa/`): `qa_create_application_docs_scenario`, `qa_create_course_access_types`, `qa_create_course_player_learner`, `qa_create_course_visibility`, `qa_create_dronex_demo`, `qa_create_form_question_types`, `qa_create_free_text_survey`, `qa_create_incomplete_registration_learner`, `qa_create_organisations`, `qa_create_organisation_scenarios`, `qa_create_password_reset_learner`, `qa_create_quiz_progression_block`, `qa_create_report_course`, `qa_create_rich_dashboard_learner`, `qa_create_single_org_educator`, `qa_set_item_completion`. Called by `qa_create_dronex_demo`: `qa_create_report_fixtures`.
- General tools: `qa_clear_form_sittings`, `qa_complete_form`, `qa_course_deadline_config`, `qa_create_bulk_learners` (also makes a cohort registered on courses: `--cohort-name`, `--course-slug`), `qa_login_session`, `qa_register_org_course`, `qa_reset_course_application`, `qa_reset_learner_progress`, `qa_toggle_cohort_learner`.

Check `ls freedom_ls/qa_helpers/management/commands/` before relying on this list.

## Site-aware data

Every record belongs to a Site, so give created data the site the tester browses. Site-aware managers do not filter outside a request, so a plain `Model.objects.filter(...)` in `manage.py shell` sees every site. Print each record's site when locating records to delete.

## Ways to create data

1. A one-off script, the default: `uv run python manage.py shell -c "<script>"`, or `uv run python manage.py shell < script.py`. It is not saved to the repo or to agent memory.
2. A general tool with arguments, for quantities and specific attributes (for example `qa_create_bulk_learners --count 25 --cohort-name "Cohort A" --course-slug <slug>`).
3. A manual seed, when the scenario is one a user-manual flow runs: `uv run python manage.py <command_name>`.

A new command is added only as a manual seed or as an option on a general tool.

## Seed identities

The seeds name nothing "QA": no `QA ...` organisation, cohort or person, and no `@qa.test`, `qa_*` or `qa-*` email. These rules apply to the manual's seeds only. A new manual seed follows them too, because user-manual flows reuse the seeds and only data a manual capture shows must be realistic. Other QA data, dev data and demo course content may be made up, and their realism is never a bug, an idea or a question for the owner.

- Organisations: seeds build in Your Brand (`ensure_your_brand_organisation(site)`, slug `your-brand`, from `freedom_ls/qa_helpers/your_brand.py`). A scenario that needs a second organisation uses Northwind Logistics (`ensure_northwind_logistics(site)`, slug `northwind-logistics`, from `freedom_ls/dev_tools/demo_organisations.py`). Both are reused when they exist.
- People: emails are `first.last@yourbrand.test` with a realistic name, for example `tumelo.sithole@yourbrand.test` (`qa_create_deadlines_seed`) and `lindiwe.dlamini@yourbrand.test` (`qa_create_course_content_preview`). Cohorts read like real ones, for example "Warehouse Induction Cohort" and "Northwind Drivers Cohort".
- Courses, quizzes, questions and options: titles read like real training content ("Warehouse Induction", "Stock Counting"), never the scenario under test. Flows get their courses from `qa_create_seeded_courses`, which builds the courses in `freedom_ls/qa_helpers/seeded_courses.py`; extend those builders instead of making a second copy of a course.
- Persona map: where a seed creates a person the map (`.claude/user-docs/personas.md`) names, it creates them under the map's email and name, for example `elena.rossi@yourbrand.test` (`qa_create_direct_messaging_scenario`), `claire.dubois@yourbrand.test` (`qa_create_course_restart_scenario`) and `moses.banda@yourbrand.test` (`qa_create_mark_moderation_scenario`). Read each seed's docstring for its people and cohorts rather than assuming.
- Example seeds: `uv run python manage.py qa_create_seeded_courses` for the courses alone, then `uv run python manage.py qa_create_fresh_course_learners DemoDev --email rory.flynn@yourbrand.test --course-slug warehouse-induction` for a learner registered on one, or `uv run python manage.py qa_create_direct_messaging_scenario` for educators, learners and conversations.
- Re-runs: a seed finds its records by email, slug, uuid or cohort name within the organisation, so running it twice makes no second copy. A rename does not break it.

## A demo site with courses and no users

When the caller seeds its own users, skip `create_demo_data`: it creates demo users whose names differ from the seed's. Build the site alone:

1. Get or create the `Site` with the DemoDev domain from `demo_sites` in `freedom_ls/dev_tools/management/commands/create_demo_data.py`. Its default organisation comes from the `Site` post-save receiver.
2. Call `ensure_demo_organisations(site)` from `freedom_ls/dev_tools/demo_organisations.py`.
3. Run `uv run python manage.py content_save demo_content DemoDev`.

No user exists afterwards, the superuser included.

## What the report carries

- Credentials for every created user: email and a simple password such as `testpass123`.
- Names of the courses, cohorts and other entities created.
- Counts of each entity.
- Relationships: which users are in which cohorts, registered on which courses.
- The URL paths where the data shows, when you can determine them.
