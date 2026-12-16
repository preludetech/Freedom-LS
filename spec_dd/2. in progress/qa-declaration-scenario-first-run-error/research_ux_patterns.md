# UX patterns research: regression test for qa_create_quiz_declaration_scenario

Scope: no end-user UI. The "user" is a developer or QA agent reading a failing pytest run. Nothing here was web-sourced; all findings come from reading the repo.

## Where UX patterns do not apply
- No screens, HTMX, Tailwind or accessibility concerns. Only the test name and the assertion message matter.

## Key fact: the bug is a logged traceback, not a raised exception
- The idea's result section says `DoesNotExist` came from on-commit hooks firing inside `get_or_create`'s `except` block. Log records then carried `exc_info`. The command still exited 0.
- So "completes" is not enough. `call_command` returning without raising would pass even with the bug. The test must inspect log records (`caplog`), as in the next section.

## Existing precedent to copy (same app)
- `freedom_ls/qa_helpers/tests/management/commands/test_qa_create_fresh_course_learners.py` lines 76-94:
  - Name: `test_first_run_for_a_new_email_registers_the_learner_without_a_stray_traceback`. It is a sentence that states the scenario and the expected outcome.
  - Body: `with caplog.at_level(logging.DEBUG): _run(course)`, then `assert [r.getMessage() for r in caplog.records if r.exc_info] == []`.
  - A second test, `test_second_run_leaves_the_same_state`, runs twice and re-asserts state.
- `freedom_ls/qa_helpers/tests/management/commands/test_qa_create_quiz_declaration_scenario.py` already exists. It has helpers `_course()`, `_run()` and a `qa_site` fixture, and one test that runs twice. Add the new tests there. Do not create a new file.
  - Its `_run()` passes `--extra-course-slug COURSE_SLUG`, the demo course itself. The fix concerned `functionality-demo-presence-rule`. The test should use a separate extra course built with `CourseFactory`, so the first-run path for a distinct extra course is covered.

## Test name and failure message guidance
- Name pattern: `test_first_run_with_an_extra_course_logs_no_traceback` and `test_second_run_also_completes`. These name the command's behaviour, not the ticket, and match the sibling's sentence style.
- A bare `== []` on `getMessage()` shows only the log message. In the original bug the message was a webhook task line, which does not say `DoesNotExist`. Make the failure point at the cause by rendering the traceback text:
  - Collect `logging.Formatter().formatException(r.exc_info)` (or `r.exc_text`) for each record with `exc_info`.
  - Assert on the joined text with a message, for example `assert not tracebacks, "first run logged tracebacks:\n" + "\n".join(tracebacks)`.
  - Then a failure prints `LearnerCourseRegistration.DoesNotExist` and the frames, which is what the QA agent saw originally.
- Filter on `exc_info` and also `r.levelno >= logging.WARNING` only if unrelated DEBUG tracebacks appear. Siblings do not filter, so start unfiltered.
- Use pytest's default assertion rewriting with a short custom message. Do not add logging, per CLAUDE.md. `caplog` only reads existing logs.

## Output conventions of the command and its siblings (what "completes" can rely on)
- Success is silent in the exit-code sense: no explicit "Done" line. `call_command` returning without raising is the only exit signal. Failure paths raise `click.ClickException` (`_answer`, `_completed_signed_sitting`), which `call_command` surfaces as an exception.
- Printed lines on a normal run, via `click.secho`/`click.echo` (djclick):
  - `Site: <name> (<domain>)` (cyan, bold)
  - `Learner A|B|C: <email> (pk N)` (green, bold), then `  registered on <title> (<slug>)` per course
  - `  FormProgress <pk> at '<slug>': ...` lines for B and C
  - `Start screens:` followed by `  <Form title>: /courses/<slug>/<n>/` lines (the last output)
- A "completes" assertion can safely rely on the last block: capture stdout with `call_command(..., stdout=StringIO())` and check for `Start screens:`. This proves the command reached its end. djclick may write through `click.echo` to `sys.stdout` and not the `stdout` kwarg, so use `capsys` if the kwarg captures nothing. Verify this when writing the test.
- Weaker but sufficient alternative: assert the end state (three users exist, `LearnerCourseRegistration` rows exist), as `_assert_learner_ready` does in the sibling. Prefer the state assertions, since the printed text is cosmetic and could change.

## Recommendation
Two tests in the existing file, both on an empty database with a distinct extra course:
1. First run under `caplog.at_level(logging.DEBUG)`. Assert no record has `exc_info`, with the formatted traceback text in the message. Also assert the end state.
2. Second run after the first. Assert it raises nothing and the state is unchanged. Optionally assert no tracebacks again.

status: ok
