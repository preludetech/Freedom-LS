# Research: best practices for a translation/format-dependent flaky test

Sources marked (fetched) were read this session. Sources marked (recalled) are from prior knowledge of the docs or source and were not re-fetched, so verify them before relying on details.

## 1. Active translation: storage and lifecycle

- (fetched) `trans_real._active` is an `asgiref.local.Local()`. Each thread or async context gets its own `value`. https://github.com/django/django/blob/main/django/utils/translation/trans_real.py
- (fetched) `activate(lang)` sets `_active.value`. `deactivate()` deletes it, so lookups fall back to the default translation built from `settings.LANGUAGE_CODE`. `deactivate_all()` sets a `NullTranslations`, so nothing is translated (msgids come back). Treat this as a different leak signature from a stray "ce" or "udm" activation.
- (fetched) With no active translation, `gettext` uses `_default`, built lazily from `LANGUAGE_CODE`.
- (recalled) `translation.override(lang)` is a context manager. It saves the previous `_active.value` and restores it on exit, or calls `deactivate_all()` for `override(None)`. A leak therefore needs a bare `activate()` or `deactivate_all()` with no matching restore, or an `override` entered and never exited (for example, an `__enter__` in a fixture without a `finally`). https://docs.djangoproject.com/en/stable/topics/i18n/translation/#django.utils.translation.override
- (recalled) `LocaleMiddleware.process_request` calls `translation.activate()`. `process_response` does not deactivate. The `request_finished` signal does not reset it either. Django's handler resets URL prefixes, not translation. So a test-client request through `LocaleMiddleware` can leave that request's language active in the test thread. Django docs say a view/middleware that activates should be aware that it persists on the thread. Check whether FLS has `LocaleMiddleware` in `MIDDLEWARE`, and whether the leaked language is the user's, a `?lang`, or a URL-prefix language. https://docs.djangoproject.com/en/stable/topics/i18n/translation/#how-django-discovers-language-preference
- (recalled) Django's `SimpleTestCase` and the test runner do not reset the active translation between tests. Django's own i18n tests wrap `override` or call `translation.deactivate()` in `tearDown`. pytest-django does not reset it either. Its autouse fixtures cover settings, DB access, mail outbox and `_dj_autoclear_mailbox`, plus URLconf/caches. https://pytest-django.readthedocs.io/en/latest/helpers.html
- (fetched) The `setting_changed` handler `language_changed` replaces `trans_real._active` with a fresh `Local()`, and resets `_default`, when `LANGUAGE_CODE`, `LANGUAGES` or `LOCALE_PATHS` change. `LANGUAGES` and `LOCALE_PATHS` also clear `_translations` and `translation_catalog_exists`. The `settings` fixture or `override_settings` of these settings therefore resets the active language as a side effect, and can mask or move a leak. https://github.com/django/django/blob/main/django/test/signals.py
- Implication for the project: a test that uses `translation.override("ce")` or `override("udm")` is safe if used as a context manager. The thing to check is whether those languages have no catalog. Activating a language with no catalog falls back to a `DjangoTranslation` with fallback to `LANGUAGE_CODE`, and the format-module lookup for an unknown locale may cache a result. See section 2.

## 2. `django.utils.formats` caches

- (recalled) `_format_cache` is keyed by `(format_type, lang)`. `_format_modules_cache` is keyed by lang. `reset_format_cache()` clears both. https://github.com/django/django/blob/main/django/utils/formats.py
- (fetched) `localize_settings_changed` calls `reset_format_cache()` when a format setting changes, or when `USE_THOUSAND_SEPARATOR` changes. https://github.com/django/django/blob/main/django/test/signals.py
- (recalled) `get_format` is keyed on the active language, so a changed cache entry only matters if some test populated the cache while a different language, or a `FORMAT_MODULE_PATH`/format setting override, was in force and did not trigger a reset. Typical pollution: a test mutates a format setting directly (not through `settings`/`override_settings`), or monkeypatches `get_format`. That is a second candidate beside the active language.
- `date_format(value)` uses `DATE_FORMAT` from `get_format(..., use_l10n)`. If the leaked language is "ce" or "udm", output could be a different locale's format, or fall back, and the failure would show as a date-format diff. If `ngettext` is the diff, the cause is the active catalog or plural rule, not the format cache. The failure output tells you which.

## 3. ContentType cache

- (recalled) `ContentTypeManager` keeps a per-database cache, `_cache = {}` keyed by `self.db`. `get_for_model` fills it. `clear_cache()` empties it. Django clears it on `post_migrate`, and on `flush`-style transactions it does not clear it automatically. https://docs.djangoproject.com/en/stable/ref/contrib/contenttypes/#django.contrib.contenttypes.models.ContentTypeManager.clear_cache
- (recalled) Stale cached ContentType rows are the known cause of `IntegrityError`/wrong-id errors in `TransactionTestCase` runs with `serialized_rollback`, or after tests that flush the table. For `build()`, only the id of the type is used. A stale id won't change formatted dates or plurals, so the ContentType cache is unlikely to explain a text-diff failure. It is a plausible cause only if the failure is a `DoesNotExist` or an FK error. Note `build()` still hits the DB for `get_for_model` on a cache miss, so the test needs DB access (the `db` mark).
- factory_boy: `build()` does not save the main object. A `LazyAttribute` or `SubFactory` that calls `ContentType.objects.get_for_model` still queries. https://factoryboy.readthedocs.io/en/stable/introduction.html#strategies

## 4. Finding the polluting test

All of these are established, and (recalled) from tool docs:

1. Get the failing output first. Re-run with `-p no:randomly` to fix order, and with `-p randomly -p "randomly_seed=N"` (the flag form is `-p randomly --randomly-seed=N`) to replay a recorded seed. pytest-randomly prints `Using --randomly-seed=N` in the header; keep it from CI logs. https://github.com/pytest-dev/pytest-randomly
2. Under xdist, each worker gets a subset, so the order differs from a single-process run. `-n0` removes xdist. To replay a worker, use `--collect-only -q`, filter by the worker's test ids (from `-v` output prefixed `[gw3]`), and pass those ids in the same order with `-p no:randomly -n0`. https://pytest-xdist.readthedocs.io/en/stable/distribution.html
3. `pytest --lf` / `--ff` reruns the last failures. It only helps once the failure has been recorded in `.pytest_cache`. https://docs.pytest.org/en/stable/how-to/cache.html
4. Bisect: `detect-test-pollution` (asottile) automates finding the polluting test for a given victim, with `--fail-test`/`--failing-test` and a `--tests` list. It bisects the list by halving. https://github.com/asottile/detect-test-pollution
   `pytest-bisect-tests` and `pytest-find-dependencies` exist too (recalled; less used). Manual halving works: run `<half of tests before victim> + victim` in order.
5. Cheap direct approach for this case: add a temporary autouse fixture or `conftest` hook that asserts `translation.get_language()` and `trans_real._active` have not changed at the end of each test (`pytest_runtest_teardown`/`yield` fixture) and fails the test that leaks. This names the culprit in one full run, with no bisecting. It is the standard "leak detector" pattern.
6. Check `get_language()` at the start of the victim and print it: the failure output then shows what was active (e.g. `ce`, `None` for `deactivate_all`).

## 5. Established fixes

- Fix the leaking test or code first (use `override` as a context manager, or `try/finally: deactivate()`, or a fixture that yields and restores). This is the community consensus: the test that does the polluting is the bug.
- Autouse reset fixture: acceptable as a second layer. Usual placement is the root `conftest.py` (as the translation state is process-global and affects every app), with a `yield` then `translation.deactivate()` (or save/restore the previous `_active` value). Example:

  ```python
  @pytest.fixture(autouse=True)
  def _reset_translation():
      yield
      translation.deactivate()
  ```
  Restoring before the test as well (`translation.activate(settings.LANGUAGE_CODE)` on entry) guards against leaks from fixtures, session scope, or `setUpClass`. A reset that runs after each test makes the polluter's own failure invisible, so pair it with a leak assertion if you want to still find leaks.
- Django ships this pattern: its own test runner/test cases call `translation.deactivate()` in `tearDown` for i18n tests, and `SimpleTestCase` has no automatic reset. https://docs.djangoproject.com/en/stable/topics/testing/tools/
- Pinning the language in the victim (`with translation.override("en"):`) is regarded as treating the symptom: it fixes this one test, but every other test that depends on the default language remains exposed, and the actual leak keeps affecting them. It is acceptable only when the test is meant to assert English output (many projects do this on purpose for i18n-sensitive assertions, and it is defensible as a hardening step in addition to a fix). It also hides a real leak.

## 6. Proving a flake fix

- Reproduce deterministically before the fix: a fixed-order command (polluter then victim, `-p no:randomly -n0`) that fails on unmodified code. Record it in the spec.
- After the fix, the same command must pass, and a full-suite run with the recorded randomly seed and xdist worker count that failed must pass.
- Repeat runs: several full runs with different `--randomly-seed` values, or `pytest-repeat` (`--count=N`) / a shell loop for the narrow pair. A flake is only shown fixed by a deterministic reproducer going green, since "N green runs" alone cannot prove it.
- Regression test that asserts the invariant: a test (or a conftest teardown check) that fails when a test leaves a translation active, e.g. after the polluting test body, `assert translation.get_language() == settings.LANGUAGE_CODE` (note `get_language()` returns `None` after `deactivate_all()`). A polluter-then-check pair in one ordered test file (or a unit test of the polluter's fixture) covers it. Put it next to the fixture it protects.

## Suggested checks for this project (derived)

1. Read `freedom_ls/form_engine/tests/test_phone_numbers.py`: is every `override("ce")`/`override("udm")` a `with` block? Any bare `activate`? Any fixture entering `override` without exit?
2. Grep `freedom_ls` tests and code for `translation.activate`, `deactivate`, `deactivate_all`, `override(None)`, `set_language`, `LocaleMiddleware`, `LANGUAGE_CODE` assignments, `format_cache`, and `monkeypatch` of `formats`/`get_format`.
3. Check whether the test client in any test sends `Accept-Language`/cookie/`?language` through `LocaleMiddleware`.
4. Add the temporary leak-detector fixture and run the full suite once with the seed that failed.

## References

- https://github.com/django/django/blob/main/django/utils/translation/trans_real.py (fetched)
- https://github.com/django/django/blob/main/django/test/signals.py (fetched)
- https://docs.djangoproject.com/en/stable/topics/i18n/translation/
- https://docs.djangoproject.com/en/stable/ref/contrib/contenttypes/
- https://docs.djangoproject.com/en/stable/topics/testing/tools/
- https://pytest-django.readthedocs.io/en/latest/helpers.html
- https://github.com/pytest-dev/pytest-randomly
- https://pytest-xdist.readthedocs.io/en/stable/distribution.html
- https://github.com/asottile/detect-test-pollution
- https://docs.pytest.org/en/stable/how-to/cache.html
- https://factoryboy.readthedocs.io/en/stable/introduction.html

status: ok
