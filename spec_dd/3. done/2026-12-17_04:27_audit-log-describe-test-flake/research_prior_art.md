# Prior art: audit-log describe test flake

Question: what has already been tried for this, here or elsewhere, and what happened?

## Here

### Short answer

No earlier spec, plan, QA report or idea in `spec_dd/` mentions this test, translation leaks, or
a locale reset fixture. The only prior work on flaky tests is general (tooling and policy). It
bears on the fix's shape, not on the cause.

### Earlier work on flaky and order-dependent tests

| Where | What it found or did | Bears on this flake? |
|---|---|---|
| `spec_dd/3. done/2026-04-28_07:25_testing-best-practice/` (`idea.md`, `1. spec.md`, `2. plan.md`, `research_tooling.md`) | Chose `pytest-randomly` and `pytest-xdist`; rejected `pytest-rerunfailures` ("masks flakes"); plan.md:169 says a test that fails alone or only in the full run "is order dependence; treat it as a bug, not a flaky test". `research_tooling.md` section 8.4 suggests printing the randomly seed and `pytest-flakefinder` for a periodic hunt. | Yes, as policy. Rules out rerun or quarantine markers as the fix. |
| `spec_dd/3. done/2026-04-29_09:05_testing-best-practice-phase-2-tooling-quick-wins/` | Installed `pytest-randomly` first so order flakes surface during cleanup. | Explains why this flake can show up: order is shuffled, and a seed is printed. |
| `spec_dd/3. done/2026-05-02_18:13_testing-best-practice-phase-3-cleanup-flaky-and-redundant-tests/` | Fixed the flakes `pytest-randomly` had surfaced by removing the shared-state leak; no `@pytest.mark.order`, no silent skips; production code untouched. | Precedent for "fix the leak, not the symptom". Predates both the audit_log test and the phone test. |
| `spec_dd/1. next/multi-step-course-applications-5-requirements-and-resolver/research_requirements_and_forms.md:17` | A new loader that lacks its own fixture in the shared conftest gives "order-dependent test failures". | Pattern only (cache not reset). |
| `spec_dd/1. next/faster-test-runs-11-record-failed-full-runs/idea.md` and `faster-test-runs/research_finish_worktree_reruns.md` | Cost of re-running after a flaky failure in `finish_worktree`; says the flaky-test guide owns diagnosis. | Context only. This is probably why no failure output was kept (the idea says none was). |
| `claude_plugins/fls-dev/resources/flaky_tests.md` | Guide: never skip, delete, mark or retry-wrap. Section "Test order": reproduce with the printed seed plus the preceding tests, bisect for the one that leaves state behind (module cache, settings override, thread-local, env var), make that test restore it. Has no section on translation or locale state. | Yes. It is the procedure the idea's direction follows. Its list of leaked-state kinds lacks "active language". |
| `pyproject.toml` | `addopts` line 97 includes `--dist loadfile`; deps include `pytest-randomly` and `pytest-xdist`; no `pytest-rerunfailures`, no `flaky` marker, no quarantine. Line 476 passes `-p no:randomly` in a separate options list (a tooling run, not the default). | Yes. Default runs are shuffled and xdist-distributed by module. |

### Existing reset fixtures in conftests

`freedom_ls/conftest.py` has autouse resets for: the Django cache (`_clear_django_cache`, line 69),
the course-access backend cache, the rule-kind cache, the messaging-policy cache (also listens to
`setting_changed`), the deadline-policy cache, `MEDIA_ROOT`, and the force-site-name flag (module
scope). There is none for the active language, `ContentType` cache or Django's format cache.
Other conftests with resets: `educator_interface/tests/conftest.py` (`cache.clear`),
`icons/tests/conftest.py` (`_fresh_icon_cache`). The root `conftest.py` only caps xdist workers.

So: no autouse fixture pins or restores the language. The `ContentType` cache is not reset anywhere
(pytest-django's db fixture does not clear it either, and `build()` calls `get_for_model`; the
`.test_durations` file shows the test is parametrised, 7 cases).

### The phone-number tests (`freedom_ls/form_engine/tests/test_phone_numbers.py`)

Facts from the code (no spec records them; the module `form_engine/phone_numbers.py` shipped under
`spec_dd/3. done/2026-11-12_16:29_phone-number-form-field/`):

- `test_country_choices_fall_back_to_the_code_when_the_language_has_no_name` (line 138) runs
  `with translation.override("ce")`, with no cache fixture. Its result is cached by
  `_country_choices("ce")` / `_locale("ce")` (`functools.cache`, never cleared by this test).
- The two `udm` tests (lines 156, 168) use the local `_fresh_locale_caches` fixture, which clears
  `_locale` and `_country_choices` before and after. They also set `settings.LANGUAGE_CODE` to
  `"fr"` and `"udm"`.
- Django's `override.__exit__` (`django/utils/translation/__init__.py:201`) calls
  `activate(old_language)` on exit. With nothing active, `get_language()` returns
  `settings.LANGUAGE_CODE`, so the old language is that code. After test 1 the thread has
  `en-us` explicitly activated. Inside the `settings.LANGUAGE_CODE = "fr"` test, the exit
  activates `"fr"`, and the `settings` fixture teardown restores `LANGUAGE_CODE`.
- Django's `language_changed` receiver (`django/test/signals.py:144`) sets
  `trans_real._default = None` and `trans_real._active = Local()` whenever `LANGUAGE_CODE` changes
  (setting and restore), so the `"fr"` and `"udm"` tests are reset by pytest-django's `settings`
  teardown. It clears `trans_real._translations` only for `LANGUAGES` and `LOCALE_PATHS`.
- Hypothesis (unproven, from reading the source): the `"ce"` test is the only one that leaves
  the thread with a language activated and no `settings` change to reset it. That is `en-us`, so
  it would not change the audit_log result. A leak is therefore not shown to come from this file;
  the idea's first suspect is not confirmed by reading it. The reproduction step has to decide.
- Other tests that touch language or format state: `content_engine/tests/test_prices.py:253`
  (`override_settings(PRICE_LOCALE=None, LANGUAGE_CODE="en-us")`),
  `educator_interface/tests/panels/cohort/test_report_panels.py:800`
  (`settings.USE_THOUSAND_SEPARATOR`, which calls `reset_format_cache`), and
  `comms/tests/test_relative_time.py:58` (time zone override). No test calls
  `translation.activate` or `deactivate`. No production code calls `activate` either; there is no
  `LocaleMiddleware` in use (a comment in `phone_numbers.py:295` says it is avoided on purpose).
  Candidate leaks therefore need another route: a view or the Django admin/allauth setting a
  language, `USE_THOUSAND_SEPARATOR` leaving a stale format cache, or the test-only
  `LANGUAGE_CODE` teardown ordering. Not yet checked: `HTTP_ACCEPT_LANGUAGE` use in tests.

### When the audit_log test and `date_display.py` were introduced

No spec directory records the introduction of `freedom_ls/audit_log/tests/test_actions.py`
(no spec dir under `3. done/` has "audit" in its name; the test name appears only in
`.test_durations`). `git log` was not available to this worker, so the commit is unchecked.

What the specs do record about `freedom_ls/base/date_display.py`:

- `3. done/2026-11-10_15:16_design_learner-interface-deadlines/upgrade_notes.md:85-88`:
  `DATE_DISPLAY_FORMAT` and `DATETIME_DISPLAY_FORMAT` "moved from
  `freedom_ls.panel_framework.field_display` to `freedom_ls.base.date_display`". So the module
  dates from the deadlines design spec, about 2026-11-10 (it moved there then; whether the file was
  created in the same commit is unchecked).
- `3. done/2026-11-15_13:44_deadlines-3-extensions-and-pause/2. plan.md:28`: stored date text uses
  `DATE_DISPLAY_FORMAT` with `formats.date_format` from this file. The "Until 20 Mar 2026" and
  "Deadlines moved by N days" describers match this spec's pause and extension work, so the
  audit_log test most likely arrived with `deadlines-3` (about 2026-11-15) and `days_text` /
  `ngettext` with it. Unconfirmed.
- Later specs only reference it: `extract_panels_framework-1..4` (the package stopped importing it),
  `sacaa-...-1-force-delete`, `deadlines-4`, `deadlines-5`.

The test is parametrised (7 cases, `.test_durations` lines 1048-1054). Cases `[course.paused-details0-Until 20 Mar 2026]` use `formats.date_format`; the "1 day" and
"4 days" cases use `ngettext`. Both depend on the active language. The "Week 1 +3 days" and
"Whole course +5 days" cases also use `days_text`.

## Elsewhere

- Django ticket #34181, "The active locale context can leak across tests when using
  LocaleMiddleware": a view activates a language and nothing deactivates it, so a later test passes
  or fails depending on order. https://code.djangoproject.com/ticket/34181
- Django ticket #34180, "Document that setting language in tests affects other tests"; closed as a
  documentation fix (4.1). https://code.djangoproject.com/ticket/34180
- Django ticket #17197, translation leakage inside Django's own test suite (old).
  https://code.djangoproject.com/ticket/17197
- Django ticket #18395, an outcome that depends on a `translation.override`.
  https://code.djangoproject.com/ticket/18395
- pytest-django FAQ: an autouse fixture that activates a known language per test (example uses
  `activate('en')`). That sets the start state but does not restore the prior one.
  https://pytest-django.readthedocs.io/en/stable/faq.html
- Babel raises `UnknownLocaleError` for a locale with no data; no report was found tying this to
  `"ce"` or `"udm"` or to `django-phonenumber-field` region names (the search found nothing
  specific). https://babel.readthedocs.io/en/stable/api/core.html. FLS does not use
  `django-phonenumber-field`; it uses `phonenumbers` and Babel directly, and the `"ce"`/`"udm"`
  tests are FLS's own fallback tests.

## What this means for the spec

1. Nothing earlier solved this; no earlier effort kept failure output either.
2. Policy is settled: no reruns, no quarantine markers, no skip. Fix the leak (flaky_tests.md,
   testing-best-practice plan).
3. Reading the phone tests does not show them leaking a language that changes the audit_log result,
   so the idea's first suspect needs the reproduction step before it is blamed.
4. The Django-documented route for a leaking active language is a per-test autouse fixture in the
   conftest closest to the date and `ngettext` tests (or `freedom_ls/conftest.py`), plus `translation.override` in
   the tests that need a specific language.
5. `flaky_tests.md` lacks active-language state in its "Test order" list; a small addition belongs
   on the fix.

status: ok
