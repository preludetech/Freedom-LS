# Reference implementations: first-run "no traceback" and re-run tests for QA seed commands

## Summary

One model in the repo does both checks: `test_qa_create_fresh_course_learners.py`. No other
`qa_*` command test asserts "no traceback logged". No shared helper or fixture for that assertion
exists. The "no traceback" check is an inline one-liner, so the new test can copy it or extract it.

Searches run: `caplog|Traceback|exc_info|django_capture_on_commit_callbacks|transaction=True` over
`freedom_ls/` test files, and over `freedom_ls/qa_helpers/` including `conftest.py`. A search for
helper or fixture definitions (`def .*(caplog|no_traceback|assert_no_log|no_logged)`) in
`conftest`/`fixtures`/`helpers` files found none.

## (b) First run logs no traceback: one hit

File: `freedom_ls/qa_helpers/tests/management/commands/test_qa_create_fresh_course_learners.py`
Test: `test_first_run_for_a_new_email_registers_the_learner_without_a_stray_traceback` (line 76)

```python
# transaction=True so commit hooks run inside the command, as they do on a real database.
pytestmark = [pytest.mark.dev_tooling, pytest.mark.django_db(transaction=True)]
...
with caplog.at_level(logging.DEBUG):
    _run(course)
_assert_learner_ready(course, quiz)
assert [r.getMessage() for r in caplog.records if r.exc_info] == []
```

- Why it works: `transaction=True` makes on-commit hooks fire inside the command. This is the
  mechanism of the original bug, where the hooks fired inside an `except` block and logged a
  `DoesNotExist` traceback. Under plain `django_db` the hooks never run, so the bug is invisible.
- The assertion checks `r.exc_info` on every captured record, at any logger and any level
  (`caplog.at_level(logging.DEBUG)` sets the root logger). Failure output lists the messages of the
  records that carried a traceback.

## (a) Second run completes: several hits

- `test_qa_create_fresh_course_learners.py::test_second_run_leaves_the_same_state` (line 88): calls
  `_run(course)` twice, then `_assert_learner_ready(course, quiz)`. It is the closest model.
- `test_qa_create_quiz_declaration_scenario.py::test_rerun_resets_scenario_sittings_and_spares_other_learners`
  (line 100, the same command as the new test): calls `_run()` twice, then asserts final state. Its
  `_run()` already passes `--extra-course-slug COURSE_SLUG`.
- About 23 files under `qa_helpers/tests/management/commands/` call `call_command` more than once.
  Those are the idempotence tests (for example `test_qa_create_deadlines_seed.py` and
  `test_qa_create_organisations.py`). I did not read them, since none involves log capture.

## Existing declaration-scenario test: the gap

`test_qa_create_quiz_declaration_scenario.py` already exists. It is non-transactional
(`@pytest.mark.django_db`, no `transaction=True`) and has no `caplog`. It builds the fixtures with
`_course()`, `_quiz()`, the `qa_site` fixture and `_run()`. The existing test seeds a bystander
learner first, so it is not an empty-database first run. The regression test should reuse these
helpers and add:

1. a `django_db(transaction=True)` test on the first run with no bystander. Either mark that test
   alone, or move the module's `pytestmark` as the fresh-learners file does.
2. `caplog.at_level(logging.DEBUG)` around the first `_run()`, then
   `assert [r.getMessage() for r in caplog.records if r.exc_info] == []`.
3. a second `_run()` that completes.

Check the final-state assertions of the existing rerun test still pass under `transaction=True` if
the module-level mark is moved. The two tests could also stay in the same file with per-test marks.

## Closest model, and reuse

Closest model: `test_qa_create_fresh_course_learners.py`. It has the same shape: `qa_site` fixture,
`_run()` wrapper, module-level `transaction=True` with a comment explaining why, then caplog on the
first run and a second-run test.

Shared helper: none exists. The `qa_site` fixture is copy-pasted per file (identical in the
fresh-learners and declaration files), so the repo's local convention is per-file duplication. The
one-line `exc_info` assertion appears once. Options for the spec:

- Copy the inline line, as the nearest convention. Two uses is not a strong case for extraction.
- Or extract an `assert_no_logged_tracebacks(caplog)` helper into
  `freedom_ls/qa_helpers/tests/` and use it in both files. This follows the repo's "avoid repeating
  code" rule, but it touches the fresh-learners test, which is outside the bug's own scope.

Other `django_capture_on_commit_callbacks(execute=True)` users in `qa_helpers`
(`test_qa_create_minimum_learning_time_course.py:79`, `test_qa_create_timed_quiz_sittings.py:73`,
`test_qa_create_application_review_accounts.py:31`) run hooks without `transaction=True`. They run
the hooks outside the command's own atomic block, so they do not reproduce hooks firing inside an
`except`. Prefer `transaction=True`.

## Other `Traceback` assertions in the repo

`claude_plugins/fls-content/validate/tests/test_validator.py` asserts
`"Traceback" not in combined` on subprocess stdout and stderr. It checks the process output, not
logged records, so it is not reusable here.

## External examples

None added. The in-repo pattern is more specific than Django's own `on_commit` tests.

status: ok
