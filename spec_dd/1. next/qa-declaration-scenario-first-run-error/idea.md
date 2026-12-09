`uv run python manage.py qa_create_quiz_declaration_scenario --extra-course-slug functionality-demo-presence-rule` printed a `LearnerCourseRegistration.DoesNotExist` traceback on its first run during a frontend QA pass on the `improve-user-docs-plugin` branch. Run a second time with the same arguments, it completed. The branch did not change the command or the code it calls.

## What is known

- The command is `freedom_ls/qa_helpers/management/commands/qa_create_quiz_declaration_scenario.py`. It sets up learners A, B and C (`qa-decl-a@example.com` and so on), registers them through `_register` from `qa_create_dashboard_paging_fixtures.py`, clears their form progress and creates signed sittings.
- `_register` uses `get_or_create` for the registration, so the lookup that raised is probably somewhere else: `ensure_course_progress_record`, `_clear_form_progress`, `_complete_topic`, `start_attempt` or a signal one of them fires.
- The failing run was probably the first for at least one of those users or for the extra course `functionality-demo-presence-rule`. The second run found the rows the first had already made.
- No traceback was kept, so the failing line is unproven.

## Proposed direction

1. Reproduce: delete the three `qa-decl-*` users, or register learner A on an extra course they have never had, then run the command once and keep the traceback.
2. Fix the cause in the command or the helper it shares, so a first run on a clean database completes.
3. Add a test that runs the command twice on an empty database and checks that both runs complete. Put it beside the command's existing tests, if it has any.

## Out of scope

- Other QA seed commands, unless the cause is in a helper they share.

## Result of running the command on a first run after the shared fix

`_register` no longer uses `get_or_create` (the `DoesNotExist` traceback came from the on-commit hooks firing inside its `except` block, so it was a logged traceback, not a failure). `qa_create_quiz_declaration_scenario example.com --email-a qa-decl-a@example.com --email-b qa-decl-b@example.com --email-c qa-decl-c@example.com --extra-course-slug functionality-demo-presence-rule` then ran on a first run with no traceback and exit 0.
