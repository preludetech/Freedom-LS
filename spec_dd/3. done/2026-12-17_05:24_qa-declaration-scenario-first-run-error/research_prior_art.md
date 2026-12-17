# Prior art: first-run traceback in QA seed commands

## Which spec fixed the shared helper

`spec_dd/3. done/2026-12-09_21:50_user-manual-bugs-2026-12-09/` (bug 9, requirement R10, plan slice 10). Commit `70d2a06a9` is not visible to me (no git), but the recorded fix matches your description.

- `idea.md` line 27: bug 9 was reported as `qa_create_fresh_course_learners` raising `LearnerCourseRegistration.DoesNotExist` on a first run, fine on the second.
- `1. spec.md` R10 (line 185) and `2. plan.md` slice 10 (line 460): start by reproducing and keeping the traceback. If the fix lands in `_register`, also run `qa_create_quiz_declaration_scenario` on a first run and record the result in that sister idea.
- `answers.md` line 9: the user decided NOT to absorb `qa-declaration-scenario-first-run-error` into that spec. Fix bug 9, check the sister command, record the result on its idea.
- `todo.md` line 21 (ticked) records the cause: not a failure but a stray logged traceback, exit 0. `_register` used `get_or_create`. Its create runs inside the `except DoesNotExist` block, so the registration's on-commit hooks (the webhook task) fired there. Django's task logger attached the live exception to every record. The receivers are correct and untouched. Fix: `filter().first()` then `create()`.
- `research_codebase.md` "Bug 9" (line 142) and `research_best_practices.md` (lines 61-68) held the earlier hypotheses (new-user path, signals ordering). The best-practices note called its own cause "a hypothesis to verify by reproducing". Reproduction showed it was wrong about a hard failure.

## Tests that work added

`freedom_ls/qa_helpers/tests/management/commands/test_qa_create_fresh_course_learners.py` (module marker `dev_tooling`, `django_db(transaction=True)` "so commit hooks run inside the command, as they do on a real database"):
- `test_first_run_for_a_new_email_registers_the_learner_without_a_stray_traceback`: runs under `caplog.at_level(logging.DEBUG)`, then asserts `[r.getMessage() for r in caplog.records if r.exc_info] == []`, plus learner-ready facts (active, verified primary email, one registration, no FormProgress).
- `test_second_run_leaves_the_same_state`: arrange run, act run, same facts.
- Plan slice 10 originally said "the first run succeeds", written before the cause was known; the caplog `exc_info` assertion is what came out of the reproduction.

## Why the declaration scenario has no first-run test

- The plan only required running it by hand and recording the result. That result is in this spec's `idea.md` (last section): first run, exit 0, no traceback.
- It was not given a test. I found no recorded reason beyond that. The sister idea was kept out of scope by the user's answer above.
- Existing `freedom_ls/qa_helpers/tests/management/commands/test_qa_create_quiz_declaration_scenario.py` covers only a rerun (`test_rerun_resets_scenario_sittings_and_spares_other_learners`): runs `_run()` twice and checks sittings. It uses `--extra-course-slug COURSE_SLUG`, a factory course with a topic and two declaration quizzes, `qa_site` fixture (site renamed "DemoDev"). Gaps: plain `django_db` (not `transaction=True`), so on-commit hooks do not fire inside the command; no `caplog`; both runs happen before any assertion, so a first-run traceback is invisible.

## Recorded decision on capturing logged tracebacks

Only the pattern in the fresh-learners test above: `caplog` at DEBUG, filter `records` on `r.exc_info`, `transaction=True`. No document states it as a convention. I found no other `caplog` or `exc_info` use under `freedom_ls/qa_helpers/tests`.

## Earlier attempts that did not work

- The hypothesis-driven suspects list (`ensure_course_progress_record`, `_clear_form_progress`, signals) in this spec's `idea.md` and bug 9 research: wrong, since no lookup failed.
- A plain `call_command` test with default `django_db` cannot see the bug: on-commit hooks never run, so no traceback is logged (inferred from the fresh-learners test's own comment).
- `spec_dd/2. in progress/user-manual-bugs-render-2026-12-13/idea.md` (lines 96-102) mentions `qa_create_fresh_course_learners` only for an unrelated password reset on re-run; it does not touch `_register`.

## Elsewhere
Other mentions of the two commands in `spec_dd/3. done/` (sacaa quiz declaration QA report, user-manual-cloud-parity) are usage notes, not attempts at this bug.

status: ok
