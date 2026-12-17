# Known complaints: fixing order-dependent tests from leaked global state

Scope: Django 6 / pytest / pytest-django suites. Items marked UNVERIFIED were not confirmed by a source I could open.

## 1. Pinning the language in the victim test moves the leak elsewhere
- The victim passes, but the leaking test still pollutes every other test that reads the active language (any `date_format`, `ngettext`, `gettext`).
- Django's own tracker has this pattern: LocaleMiddleware activates a language and never deactivates it, so it leaks into later tests. Ticket 34180 suggests `translation.activate(settings.LANGUAGE_CODE)` in tearDown, and the discussion is about documenting that setting a language in tests affects other tests.
  - https://code.djangoproject.com/ticket/34181
  - https://groups.google.com/g/django-updates/c/bYDSiCe3H9g/m/Sh8-VT9ZAwAJ
  - https://code.djangoproject.com/ticket/17197
- Implication for the spec: find the leaker first. The idea's "fix the cause, pin as fallback" order matches this complaint. If a pin is added, record why.

## 2. Autouse reset fixtures hide leaks or slow the suite
- Not found as a sourced complaint (UNVERIFIED, general experience). An autouse "reset language and caches" fixture makes the leak invisible, so the leaking test is never fixed, and it adds per-test cost. `ContentType.objects.clear_cache()` forces a DB query on the next `get_for_model`, which can shift `assertNumQueries` counts. Django ticket 23746 shows ContentType-cache tests and query-count tests being coupled this way.
  - https://code.djangoproject.com/ticket/23746
- Django's own tests use a targeted `self.addCleanup(ContentType.objects.clear_cache)` next to the code that fills the cache, not a global reset. Ticket 15622 was exactly a missing clear in one tearDown.
  - https://code.djangoproject.com/ticket/15622
  - https://code.djangoproject.com/ticket/10827
- Another global-cache example, SITE_CACHE assumed empty: https://code.djangoproject.com/ticket/31121
- Implication: put any reset in the conftest nearest the test that dirties the state (as the idea proposes), not in a root autouse fixture.

## 3. Declared done without a reproduction, so the flake returns
- No single canonical source (UNVERIFIED as a documented complaint). The failure mode is generic: with no failure output kept, a fix cannot be shown to work. The idea notes "no failure output was kept". Spec should require a deterministic red reproduction (the suspect test, then the victim, in one process, `-p no:randomly`) before the fix, and the same command green after.

## 4. `translation.override` restore semantics
Django main source (`django/utils/translation/__init__.py`):
- `__enter__`: `old_language = get_language()`; if `language is not None` then `activate(language)`, else `deactivate_all()`.
- `__exit__`: if `old_language is None` then `deactivate_all()`; elif `self.deactivate` then `deactivate()`; else `activate(old_language)`.
- Consequences:
  - With `deactivate=True`, exit calls `deactivate()` (removes the thread's active translation, falling back to settings.LANGUAGE_CODE), not a restore of the previous language. If a test had `activate("fr")` before, `override("de", deactivate=True)` leaves it on the default, not `fr`.
  - If no language was active before (`get_language()` returned None, which only happens after `deactivate_all()`), exit calls `deactivate_all()`, which installs a NullTranslations and so keeps the "no translation" state rather than reverting to LANGUAGE_CODE.
  - If a test calls `translation.activate(x)` bare (no override), nothing restores it. `override` only protects against leaks from itself, so a leak comes from bare `activate` calls, LocaleMiddleware via the test client, or `override` used incorrectly (not as context manager or decorator).
  - Note `get_language()` normally returns LANGUAGE_CODE when nothing is active, so the previous language is rarely None in practice. On exit, `activate(old_language)` therefore leaves an explicit activation of the default in place, which is harmless for equal values but is state that was not there before.
- Source: https://raw.githubusercontent.com/django/django/main/django/utils/translation/__init__.py
- Implication: a test using `override("ce")` is itself safe. Check that suspect tests use `override` as a context manager, and that other tests (client requests through LocaleMiddleware, bare `activate`) are not the leaker.

## 5. xdist workers versus within one worker
- Each xdist worker is a separate process, so leaked thread-local translation state, ContentType cache and format cache stay inside one worker. A failure then depends on which tests the scheduler gives that worker and in what order, so it can look random and cannot be reproduced by rerunning the same command.
- pytest-randomly with xdist: before 3.3.0 workers needed an explicit `--randomly-seed`; later versions share the master's seed. A reported xdist issue says an explicit seed with `--dist=loadgroup` still did not give workers the same order.
  - https://pypi.org/project/pytest-randomly/3.3.0
  - https://pypi.org/project/pytest-randomly/3.3.1
  - https://github.com/pytest-dev/pytest-xdist/issues/1055
- Implication: reproduce serially first (`-p no:randomly`, no `-n`), then try xdist as a second step, as the idea says.

## 6. pytest-randomly reseeding and replaying a failing order
- It prints the seed at start of the run. Replay with `-p randomly --randomly-seed=<N>`; `--randomly-seed=last` reuses the previous seed but needs the cacheprovider plugin. `-p no:randomly` disables it; `--randomly-dont-reorganize` stops shuffling only; `--randomly-dont-reset-seed` stops per-test random reseeding.
  - https://pypi.org/project/pytest-randomly
  - https://pypi.org/project/pytest-randomly/3.14.0
- Complaint: the seed is only useful if it was captured. CI logs that drop the header line lose it. A failing order is also only replayable with the same test selection and plugin set. Alternative that records the exact order: pytest-replay, https://pypi.org/project/pytest-replay/
- Implication: whether pytest-randomly is installed in this repo is unchecked; confirm in `pyproject.toml` before writing the reproduction steps.

## 7. Passes locally, fails in CI (OS locale, LANG/LC_ALL)
- Django format and translation lookups use Django's own language setting, not the process locale, so `LANG`/`LC_ALL` rarely matter for `date_format`/`ngettext`. They do matter for anything using `locale`, `strftime`, `str.lower` on special cases, or sorting via `locale.strcoll`. Not found as a sourced complaint for this exact case (UNVERIFIED). Check whether `base/date_display.py` uses `strftime` or `locale` anywhere, and whether CI sets `LANGUAGE_CODE` / `USE_L10N`-related settings differently from local.
- Also the order of tests differs: xdist worker count differs between local and CI, which changes which tests share a process.

## 8. `ngettext` for languages without a Django catalogue ("ce", "udm")
- Django merges `.po` catalogs per language and takes the plural equation from the first catalog loaded; ngettext can therefore use the wrong plural form or fall back to English. Docs say plural forms in other po files are ignored. For a language with no catalog, the fallback is the original (English) strings and gettext's default two-form rule (n != 1).
  - https://code.djangoproject.com/ticket/30439
  - https://code.djangoproject.com/ticket/28221
  - https://docs.djangoproject.com/en/5.2/topics/i18n/translation
- Implication: if "ce"/"udm" leaks, `days_text` would likely still produce English singular/plural, but `formats.date_format` would use the language's format module if one exists (Django has ce? not confirmed, UNVERIFIED). So the symptom from a leaked "ce"/"udm" depends on whether Django ships locale formats for it. Verify by running the suspect then victim test in one process before assuming this is the leaker. Do not assume it from the idea alone.

## Summary of risks for the spec
1. Reproduce before fixing; keep failure output.
2. Do not pin language in the victim unless the leaker cannot be found.
3. Keep resets local (nearest conftest), not autouse at root.
4. Remember `override` itself is safe; look for bare `activate`, the test client with LocaleMiddleware, and ContentType cache.
5. Verify under both serial and xdist runs.

status: ok
