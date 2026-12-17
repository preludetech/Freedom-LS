# Research: best practices for the first-run regression test

Scope: one pytest-django test for `qa_create_quiz_declaration_scenario --extra-course-slug`. The cause is already fixed. The original symptom was a traceback logged from `transaction.on_commit` hooks, not a command failure. Items marked (verify) come from memory of Django source and were not fetched in this pass.

## 1. Calling the command, and idempotency

- Use `django.core.management.call_command("qa_create_quiz_declaration_scenario", "example.com", "--email-a", ..., "--extra-course-slug", slug)`. Pass the options as the command's real CLI args, so argparse parsing is covered too. Pass `stdout=io.StringIO()` to keep the output quiet. https://docs.djangoproject.com/en/6.0/ref/django-admin/#running-management-commands-from-your-code
- The idempotency test calls the command twice inside one test. It asserts that neither call raises. It can also assert that row counts are equal after the second run (users, registrations, sittings). That catches duplicated rows, which a "did not raise" check misses.
- The test starts from an empty database. `@pytest.mark.django_db` already gives that, but the course fixtures the command needs (the extra course slug, `functionality-demo-presence-rule`) must be created in the test. A seeded dev database would hide the bug, because the bug only appeared on a first run.
- The first run is the one that matters. Do not run a warm-up call before the first one. Assert on the first call's logs separately from the second's (use `caplog.clear()` between them).

## 2. Asserting "no traceback was logged"

- `caplog` is the right tool, because the symptom is a logged traceback and not output on stderr. The `capsys`/`capfd` stderr route only works if a handler writes to stderr. Under pytest the logging config in settings may route elsewhere.
- Assert on records at ERROR and above. A bare `assert not caplog.records` is too broad, because Django and the command emit INFO and WARNING records. Use:
  `errors = [r for r in caplog.records if r.levelno >= logging.ERROR]; assert not errors, [r.getMessage() for r in errors]`. Also check `r.exc_info` (a traceback sits in `exc_info`, and `logger.error(..., exc_info=True)` is still ERROR level).
- Pitfalls: https://docs.pytest.org/en/stable/how-to/logging.html
  - `caplog` attaches its handler to the root logger. A logger with `propagate = False` never reaches it. Check `LOGGING` in the test settings for `django.db.backends.base` or a parent. If it is non-propagating, attach with `caplog.at_level(logging.ERROR, logger="django.db.backends.base")`, or use `caplog.handler` on that logger, or set `propagate=True` for the test with `monkeypatch`.
  - A `disable_existing_loggers` of True, or a logger level above ERROR, would hide records. Setting `caplog.set_level(logging.ERROR)` on the root does not lower a child logger's own level.
  - `caplog.records` covers all phases. Use `caplog.get_records("call")` if setup logs are noise.
- A guard against a vacuous pass: before relying on the check, confirm the test setup would capture a deliberate error log (see section 4).

## 3. Making on_commit callbacks run

- Under `@pytest.mark.django_db` (without `transaction=True`) the test runs in a transaction that is rolled back. `on_commit` callbacks are registered and never run. A test that only calls the command would pass vacuously, even on the pre-fix code.
- Option A (preferred): the `django_capture_on_commit_callbacks` fixture. `with django_capture_on_commit_callbacks(execute=True) as callbacks: call_command(...)`. It runs the hooks when the block exits. It is fast and keeps the test in the rolled-back transaction. https://pytest-django.readthedocs.io/en/latest/helpers.html#django-capture-on-commit-callbacks and https://docs.djangoproject.com/en/6.0/topics/testing/tools/#django.test.TestCase.captureOnCommitCallbacks
  - Wrap each `call_command`, so the second run's hooks also run. Also assert `callbacks` is non-empty for the first run (guards against the hooks silently not being registered).
- Option B: `@pytest.mark.django_db(transaction=True)`. Real commits, so hooks fire naturally from the command's own `atomic` blocks. It is slower and flushes tables afterwards (check what data migrations seed, because flush removes it). Choose it only if option A cannot reproduce the order of hooks that fire inside the command's `except` block.
- Important: the command may run `transaction.atomic()` internally. Under option A the capture sees callbacks registered once the savepoint is released, so the nesting works. A hook that fires inside an `except` after a failed statement (the original bug) needs the real ordering. Check that the captured callbacks run in the same order and not after the whole command.
- Exception handling (verify against `django/db/backends/base/base.py`): `transaction.on_commit(func, robust=True)` (Django 4.2+) catches an exception from the callback and logs it with `logger.error("Error calling %s in on_commit() (%s).", ..., exc_info=True)` on the `django.db.backends.base` logger. It does not raise. With the default `robust=False` the exception propagates out of the commit. For the test:
  - If the hooks use `robust=True` (or run through a signal's `send_robust`), `call_command` will not raise. A test that only checks for no exception will pass against the broken code. The test must assert on the log (section 2).
  - If the hooks are not robust, the exception raises out of the `with` block, and the test fails on its own. Still keep the log assertion so both cases are covered.
  - `captureOnCommitCallbacks(execute=True)` calls the callbacks itself (verify whether it applies the `robust` handling in 6.x). It can raise where production would log. Look at the source for the version pinned, and assert on both paths (no raise and no ERROR record).

## 4. Proving the test fails on the pre-fix code

- Revert the fix locally (restore the `get_or_create` plus `except` form in `_register`, or `git stash` just that file, or `git revert --no-commit <fix commit>` on a scratch checkout), run the new test, and confirm it fails with the `DoesNotExist` record shown in the assertion message. Then restore the fix and confirm it passes. Record the result in the spec's QA notes.
- If a revert is awkward, use `monkeypatch` to reintroduce the cause in the test's own dev run (not committed), or write a second throwaway assertion that a known ERROR log through `django.db.backends.base` is captured by the same `caplog` setup. This proves the capture path works.
- Make the failure message explain itself: include `r.getMessage()` and `r.exc_text` in the assert message.

## Decisions this suggests

1. Put the test next to the command's existing tests in `freedom_ls/qa_helpers/tests/` (create the module if absent).
2. Use `django_db` + `django_capture_on_commit_callbacks(execute=True)` per call, `caplog` ERROR assertions with `exc_info`, and a row-count equality check after run two.
3. Check the `LOGGING` setting for propagation on `django.db.backends.base` before trusting `caplog`.

Sources:
- https://docs.djangoproject.com/en/6.0/ref/django-admin/#running-management-commands-from-your-code
- https://docs.djangoproject.com/en/6.0/topics/testing/tools/#django.test.TestCase.captureOnCommitCallbacks
- https://docs.djangoproject.com/en/6.0/topics/db/transactions/#performing-actions-after-commit
- https://pytest-django.readthedocs.io/en/latest/helpers.html#django-capture-on-commit-callbacks
- https://docs.pytest.org/en/stable/how-to/logging.html

status: ok
