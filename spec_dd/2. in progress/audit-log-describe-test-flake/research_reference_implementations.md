# Reference implementations: keeping locale-dependent tests independent of leaked state

Installed copies checked in `.venv/lib/python3.13/site-packages/`. Web findings carry URLs.

## Summary

- Django resets the active translation once per process, not per test (`setup_test_environment` calls `deactivate()`).
- Django resets format and translation caches only on `setting_changed`, so a test that mutates state outside `override_settings` leaks it.
- Django's `translation.override` restores the previous language on exit. A bare `translation.activate()` never undoes itself.
- pytest-django does nothing about translations. Its FAQ recommends an autouse fixture that calls `activate('en')`.
- Django itself calls leaked language a known hazard. Ticket 34180 closed with a docs note that tells users to reset the language in teardown.
- No ContentType-cache reset exists in `django/test/testcases.py` or `django/test/utils.py`.

## Django (installed copy)

### `django/test/utils.py`, `setup_test_environment` (line 156)

Runs once per process. The runner calls it, and pytest-django calls it at session setup.

```python
    mail.outbox = []

    deactivate()
```

- Where: the process-wide setup hook.
- When: before the first test only.
- What it resets: the active translation, to "none active".
- Not per test. A test that calls `activate("xx")` without restoring it leaks the language into every later test in that process.

### `django/utils/translation/__init__.py`, `override` (lines 189-207)

```python
    def __enter__(self):
        self.old_language = get_language()
        if self.language is not None:
            activate(self.language)
        else:
            deactivate_all()

    def __exit__(self, exc_type, exc_value, traceback):
        if self.old_language is None:
            deactivate_all()
        elif self.deactivate:
            deactivate()
        else:
            activate(self.old_language)
```

- A suspect using `with translation.override("ce")` restores the previous language on exit.
- Quirk: if no language was active on entry, `get_language()` returns `settings.LANGUAGE_CODE` (not `None`). Exit then calls `activate(<LANGUAGE_CODE>)`. A previously inactive state therefore becomes "explicitly active in the default language".
- Behaviour to verify for the suspect: `override("ce")` and `override("udm")` use language codes that may not be in `LANGUAGES`. Whether the exit state differs from the pre-test state is worth testing directly.

### `django/test/signals.py`, `setting_changed` receivers (installed copy, full file read)

Translation and locale caches:

```python
@receiver(setting_changed)
def language_changed(*, setting, **kwargs):
    if setting in {"LANGUAGES", "LANGUAGE_CODE", "LOCALE_PATHS"}:
        from django.utils.translation import trans_real

        trans_real._default = None
        trans_real._active = Local()
    if setting in {"LANGUAGES", "LOCALE_PATHS"}:
        from django.utils.translation import trans_real

        trans_real._translations = {}
        trans_real.translation_catalog_exists.cache_clear()


@receiver(setting_changed)
def localize_settings_changed(*, setting, **kwargs):
    if setting in FORMAT_SETTINGS or setting == "USE_THOUSAND_SEPARATOR":
        reset_format_cache()
```

- `INSTALLED_APPS` change also clears `trans_real._translations = {}`.
- Timezone:

```python
@receiver(setting_changed)
def update_connections_time_zone(*, setting, **kwargs):
    if setting == "TIME_ZONE":
        ...
        timezone.get_default_timezone.cache_clear()
```

- Where: signal receivers, fired by `override_settings` and `settings` fixtures on enter and exit.
- When: on enter and on exit of a setting override, not between tests.
- What they reset:
  - Active-language state (`_active`, `_default`) when `LANGUAGES`, `LANGUAGE_CODE` or `LOCALE_PATHS` change. This drops an activated language even if a test leaked it, but only when such a setting is overridden.
  - The translation catalog cache.
  - The format cache, via `reset_format_cache()`, when a format setting changes.
  - The default timezone cache, plus `TZ` env and DB connection timezone.
- Useful for this spec: any test using `settings.LANGUAGE_CODE = ...` or `override_settings(LANGUAGE_CODE=...)` wipes `_active` on both entry and exit. A test that does the same around the failing test would mask the leak, and the reverse holds too.
- There is no ContentType receiver.

### `django/test/testcases.py` (installed)

- `_pre_setup` and `_post_teardown` (lines 379, 389 for `SimpleTestCase`; 1143, 1232 for `TransactionTestCase`) handle client, mail, urlconf, DB flush and fixtures. A grep for `translation|ContentType|clear_cache` finds nothing.
- Django's own test classes do not reset the active language or ContentType cache between tests.
- `ContentType.objects` caches per process (`ContentTypeManager._cache`). Django clears it in the manager on `post_migrate`/flush paths, not in the test base classes.

### Django's own i18n tests

Not read in detail. Django's `tests/i18n` uses `translation.override` or `@override_settings(LANGUAGE_CODE=...)` per test, not a global fixture. I did not fetch the source to quote it.

### Django ticket 34180

URL: https://code.djangoproject.com/ticket/34180

- Reporter set the language through a cookie or `HTTP_ACCEPT_LANGUAGE` in a test, and later tests failed depending on order.
- Cause: `LocaleMiddleware` activates a translation and never deactivates it.
- Outcome: a documentation note, committed January 2023 and backported to 4.1.x and 4.2.x. The note advises resetting the language in test teardown.
- Carlton Gibson suggested "a `translation.deactivate()` at the end of the test may be the best option".
- This is a second leak vector for this project: any test using `client` with an `Accept-Language` header or language cookie, or any view that activates a language, leaks into later tests.

## pytest-django (installed copy)

- `grep -i translation|activate|deactivate` over `.venv/.../site-packages/pytest_django` returns nothing. pytest-django has no translation reset of its own.
- It relies on Django's `setup_test_environment()` (once per session, which runs `deactivate()`).
- Its `settings` fixture goes through `override_settings`, so it fires the `setting_changed` receivers above.

FAQ entry "How can I make sure that all my tests run with a specific locale?"
URL: https://pytest-django.readthedocs.io/en/latest/faq.html

```python
from django.utils.translation import activate

@pytest.fixture(autouse=True)
def set_default_language():
    activate('en')
```

- Where: the project's top-level `conftest.py`.
- When: before each test (autouse, function scope).
- What it resets: only the active language. It sets the language before the test and does not restore afterwards. Format and ContentType caches are untouched.

## Large Django projects

### Wagtail

- Test settings (`wagtail/test/settings.py`, URL https://raw.githubusercontent.com/wagtail/wagtail/main/wagtail/test/settings.py) pin the default language: `LANGUAGE_CODE = "en"`.
- A search result describes its root `conftest.py` as calling `translation.activate("en")` at module level, after Django setup, so the test client sends a matching Accept-Language. I could not fetch the current file (the raw URL returned 404). This rests on a search snippet from an old fork (https://github-redirect.dependabot.com/dwasyl/wagtail/blob/master/conftest.py), not a verified quote.
- Where: root conftest, run once at import. It is not per test, and it does not restore anything.

### Sentry, Saleor, Zulip, django-cms, Open edX

Not verified. The search returned no hit for an autouse fixture that pins a language in these projects, and I did not fetch their sources. I could not confirm that any of them have such a fixture, so treat them as unknown.

## What this means for the spec

1. Django's baseline gives the first test a clean language state only. Order-dependent leaks from any later `activate()`, a language-setting request through the test client, or a format-cache mutation outside `override_settings` are not caught by Django or pytest-django.
2. The pytest-django FAQ pattern is the standard fix. It pins only the language, before each test. To also cover leakage in the other direction, a fixture would use `yield` and then `deactivate()` in teardown, as ticket 34180 recommends. This is my inference. Neither source shows that exact shape.
3. Resetting the format cache needs `django.utils.formats.reset_format_cache()` (imported in `signals.py` line 14). Django triggers it only from a `setting_changed` for format settings or `USE_THOUSAND_SEPARATOR`.
4. A `setting_changed` for `LANGUAGE_CODE`, `LANGUAGES` or `LOCALE_PATHS` also clears `trans_real._active` and `_default`. A fixture that overrides one of these is therefore an alternative reset, though a heavy one.
5. For the ContentType cache, no reference implementation resets it in test fixtures. `ContentType.objects.clear_cache()` is the manager's own API, which I did not confirm in the installed copy.
6. Candidate suspects in this repo: `freedom_ls/form_engine/tests/test_phone_numbers.py` (`translation.override("ce")` / `("udm")`) and any test using the client with a language header or cookie. No conftest in the repo resets translation. The only matches for `translation|ContentType|LANGUAGE|clear_cache` in conftests are the icons cache fixture in `freedom_ls/icons/tests/conftest.py`.

## References

- https://pytest-django.readthedocs.io/en/latest/faq.html
- https://code.djangoproject.com/ticket/34180
- https://raw.githubusercontent.com/wagtail/wagtail/main/wagtail/test/settings.py
- https://github-redirect.dependabot.com/dwasyl/wagtail/blob/master/conftest.py (search snippet only, not fetched)

status: ok
