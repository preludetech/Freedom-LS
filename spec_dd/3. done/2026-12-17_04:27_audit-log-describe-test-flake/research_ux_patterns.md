# Research: ux_patterns (developer experience only)

## End-user facing

Nothing. No page, template, copy or HTMX behaviour changes. The only "users" are developers and agents running the test suite. Everything below is developer experience.

## 1. Failure message for a locale-dependent assertion

Pattern (from general pytest/Django practice, not web-sourced):

- The assertion carries the active language as its message, so the next failure names it. For example `assert text == expected, f"language={translation.get_language()!r}"`. Add the format-affecting state too if it is cheap: `settings.LANGUAGE_CODE`, `settings.USE_L10N`/`FORMAT_MODULE_PATH`.
- Pytest's string diff alone shows "1 day" vs "1 dag" or a reordered date. It does not say why. The language is the missing fact, and it is what this flake lacked ("No failure output was kept, so the cause is unproven").
- Keep the message on the one assertion in `test_course_progress_actions_describe_their_details`, not in a shared helper. This adds no framework.
- Pinning the language (`translation.override("en")`) is the fallback fix per the idea. If used, the pin is also the documentation: the test states which language it depends on.

## 2. Surfacing leaked global state

Two common patterns:

| Pattern | Effect | Fit here |
|---|---|---|
| Autouse guard fixture that records the global (here `translation.get_language()`) before the test and asserts it is unchanged afterwards | The failure lands on the leaking test (`test_phone_numbers`), with a message naming the leaked value. The victim stops failing. | Best for diagnosis and prevention. It matches the idea's "fix the leaking test". |
| Autouse fixture that silently resets (`translation.activate(default)` or `override`) | Hides the leak. The suite passes, and the leaking test is never fixed. | Avoid as the primary fix. It is the "fix the symptom" the idea rules out. |

Notes:

- A guard belongs in the conftest closest to the tests that change the state (idea, direction 3), or the root `freedom_ls/conftest.py` if the leak could come from anywhere. Keep it narrow: one global, one assertion.
- Prefer fixing the leak at its source: `translation.override(...)` as a context manager restores on exit. A bare `translation.activate(...)` without `deactivate()` is the usual leak. If `test_phone_numbers.py` uses `override` correctly, look elsewhere (format cache, `ContentType` cache).
- Reporting the guard failure in the leaking test's teardown (an `error`, not a `fail`) is acceptable. The message must name the test, the global and the leaked value.

## 3. What the project's own docs expect

- `claude_plugins/fls-dev/resources/flaky_tests.md`:
  - Find the cause in the code or the test and fix it there. Never skip, delete, mark or retry-wrap.
  - The "Test order" section is the matching case. It says to reproduce with the failing run's `pytest-randomly` seed (printed at the top of the run), then bisect the preceding tests for the one that leaves state behind (it names "a module-level cache, a settings override, a thread-local site context, a changed environment variable") and make that test restore it.
  - It has no entry for an active translation or locale. The spec could add a short one.
  - It says to read the failure output first.
- `claude_plugins/fls-dev/skills/testing/SKILL.md`:
  - Points to flaky_tests.md for pass-then-fail tests.
  - Reports remote failures as `run: failed <node id>` lines and `.sdd-work/remote_full_run_<branch>.txt`, which holds each failed node ID and its failure text. Read it before re-running.
  - So the failure text and node ID are what get kept. The language in the assertion message makes that kept text diagnostic.
- ds testing skill (`/home/sheena/workspace/control_plane_plugins/plugins/django-stack/skills/testing/SKILL.md`):
  - "Delete flaky tests, or fix the flakiness" is listed under the don't-do items (line 109).
  - Anti-pattern table: a session-scoped fixture whose rows a test mutates gives order-dependent failures. Reset the mutable part per test (line 142). The same principle supports a per-test guard or reset for the active language.
  - Tests must not swallow exceptions (line 139).

## Recommendation (for the spec)

1. Reproduce with the seed and keep the output (per flaky_tests.md "Test order").
2. Fix the leaking test at its source.
3. Optionally add a narrow autouse guard that fails the leaking test with the language named. Do not add a silent reset.
4. Put the active language in the failing assertion's message.
5. Consider adding a "leaked translation or locale" entry to flaky_tests.md.

Sources: none web-sourced. The findings come from the three project docs read directly and from general pytest practice.

status: ok
