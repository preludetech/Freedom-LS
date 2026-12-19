# QA data conventions for FreedomLS

`sdd:qa-data-helper` reads this file before it creates, resets or deletes development data. Paths are from the project root.

## Factories first

Create data with factory_boy factories (conventions, including the `SiteAwareFactory` base: `claude_plugins/fls-dev/resources/factory_boy.md`). Search `tests/`, each app's `factories.py`, `conftest.py` files and the `qa_helpers` app for an existing factory before writing a new one. A new factory goes in the app that owns the model.

## The `qa_helpers` app

QA data scripts, management commands and helpers go in the `qa_helpers` app, commands in `qa_helpers/management/commands/`. A seed carries a `dev_tooling` test of its re-run (a second run adds no rows, audit entries included) and of its names. Any other `qa_helpers` command carries no test unless it deletes data; a test for a deleting command carries the `dev_tooling` marker.

## Site-aware data

Every record belongs to a Site, so give created data the site the tester browses. Site-aware managers do not filter outside a request, so a plain `Model.objects.filter(...)` in `manage.py shell` sees every site. Print each record's site when locating records to delete.

## Ways to create data

1. A management command, for a scenario that will be wanted again: `uv run python manage.py <command_name>`.
2. A one-off script: `uv run python manage.py shell -c "<script>"`, or `uv run python manage.py shell < script.py`.
3. A management command with arguments, for quantities and specific attributes.

## Seed identities

The seeds name nothing "QA": no `QA ...` organisation, cohort or person, and no `@qa.test`, `qa_*` or `qa-*` email. A new seed follows the same rules. These rules exist because user-manual flows reuse the seeds; only data a manual capture shows must be realistic. Other QA data, dev data and demo course content may be made up, and their realism is never a bug, an idea or a question for the owner.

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
