# Research: codebase (audit-log-describe-test-flake)

Question: what in the existing codebase does this work touch, reuse or conflict with?

Method: static reading only (Read/Grep). No test was run, so no cause is proven. The Grep tool skips `.venv` (gitignored), so claims about Django/pytest-django internals come from files I could open directly (`django/utils/translation/__init__.py`, `django/test/signals.py`) or from memory, and are marked as such.

## 1. The test, and what in its strings depends on global state

`freedom_ls/audit_log/tests/test_actions.py`, `test_course_progress_actions_describe_their_details`, lines 201-231.

- Marks: `@pytest.mark.django_db` (line 201) plus `@pytest.mark.parametrize` (202-225). Fixture: `mock_site_context` (site fixture from `freedom_ls/conftest.py:311`).
- Body: `entry = AuditLogEntryFactory.build(action=code, details=details)` then `assert get_audit_action(code).describe(entry) == expected`.
- Seven cases, literal expected strings:

| code | details | expected | state it reads |
|---|---|---|---|
| `course.paused` | `planned_resume_on: "2026-03-20"` | `"Until 20 Mar 2026"` | active language (month name "Mar" via `dateformat` `M`); nothing else |
| `course.paused` | `planned_resume_on: None` | `"No planned resume"` | none (literal in `actions.py:162`) |
| `course.resumed` | `shift_days: 1` | `"Deadlines moved by 1 day"` | active language (`ngettext`) |
| `course.resumed` | `shift_days: 4` | `"Deadlines moved by 4 days"` | active language (`ngettext`) |
| `deadline.extended` | collection_item "Week 1", `days: 3` | `"Week 1 +3 days"` | active language |
| `deadline.extended` | `time_limit`, `days: 1` | `"Course time limit +1 day"` | active language |
| `deadline.extended` | `course`, `days: 5` | `"Whole course +5 days"` | active language |

- Not dependent on: time zone (the date is a plain `date`, so `display_date` skips `_in_current_zone`, `base/date_display.py:22-24`), the current date (`timezone.now()` is never called on this path; `display_short_date` is the only function that calls `timezone.localdate()` and is not used), `USE_L10N` (removed in Django 5; `get_format` always localises), database state, or site.
- Only 6 of the 7 cases touch language; the `None` case is a pure literal.
- This is the only parametrised `build()` test in the module whose output goes through `gettext`/`ngettext`/`dateformat`. The sibling `build()` tests (`test_question_viewed_describes_its_surface_and_form_titles` line 266, `test_mark_moderated_describes_the_question_and_both_marks` line 281) and the `create` test at line 160 assert pure literals and are not reported flaky. That fits a language-dependent cause and is the best discriminating evidence, but it is also a small sample, and the `describe` failure text was never kept.

## 2. Global/process state read by the describers

Path: `AuditLogEntry.description` (`audit_log/models.py:155`) calls `self.audit_action.describe(self)`; `audit_action` is a `cached_property` over `get_audit_action` (`audit_log/actions.py:451`). The test calls `get_audit_action(code).describe(entry)` directly.

Describers (in `freedom_ls/audit_log/actions.py`):
- `_describe_paused` (159-163): `display_date(date.fromisoformat(...))`.
- `_describe_resumed` (166-168): `days_text(days)`.
- `_describe_extended` (171-177): `days_text(days)`; the labels "Course time limit" and "Whole course" are literals.

`freedom_ls/base/date_display.py`:
- `display_date` (20-24): `formats.date_format(value, "j M Y")`. `get_format("j M Y")` is not in `FORMAT_SETTINGS`, so it returns the literal string without touching `formats._format_cache` or any locale format module (from my knowledge of `django.utils.formats.get_format`; not re-read here). So the format cache is not a plausible cause. The month text is the exception: `dateformat` `M` renders `MONTHS_3[month].title()`, a lazy `gettext` string, so "Mar" depends on the active translation.
- `days_text` (42-44): `ngettext("%(count)d day", "%(count)d days", days)`, so it depends on the active translation and its plural rule. No `.po` files exist under `freedom_ls/` (Glob found none), so under English this falls through to the msgid/msgid_plural.
- Reads, in full: the thread-local active translation (`django.utils.translation.trans_real._active`, an `asgiref.local.Local`), `trans_real._default` (built from `settings.LANGUAGE_CODE`), `trans_real._translations`, and `settings.LANGUAGE_CODE`. Nothing else.

State NOT read on this path: `timezone.now()`, active time zone (for `date` values), `_format_cache`, ContentType cache, site thread-locals, `AUDIT_LOG_EXTRA_ACTIONS` beyond the registry lookup.
- The registry `_registry` (`actions.py:417`, `@cache` keyed on the extra-actions tuple) could only leak if a test changed an FLS code's describer, and `setdefault` makes FLS codes win (line 422). Not a plausible cause.

## 3. `AuditLogEntryFactory.build()`

`freedom_ls/audit_log/factories.py`:
- `target = factory.SubFactory(OrganisationFactory)` (line 21): under `build()` it builds an unsaved `Organisation`. `OrganisationFactory.slug` (`organisations/factories.py:18-20`) is a `LazyAttribute` calling `get_unique_slug(Organisation, o.site, ...)`, which queries the DB. So `build()` still needs DB access and the ambient site.
- `target_content_type` (25-27): `ContentType.objects.get_for_model(entry.target)`. This reads the process-wide `ContentTypeManager._cache`; on a miss it does a DB query. The test is `django_db`, so the query is allowed.
- `target_label` is `str(entry.target)`; `subjects` is `subject_key(entry.target)` (`writer.py:34`), which interpolates `obj.pk`; with `build()` the pk is the model default (or `None`), and nothing raises.
- The entry is never saved, so a stale or wrong `ContentType` pk can never reach a foreign-key write. It can only affect `entry.target_content_type`, which no describer reads. A stale ContentType cache therefore cannot change the asserted strings. At worst (a cached object from a flushed DB) nothing happens under `build()`. Django's `post_migrate` handler `create_contenttypes` clears the cache after a `transaction=True` flush (from memory).
- `SiteAwareFactory.site = LazyFunction(_get_current_site)` (`site_aware_models/factories.py:33`) reads `_thread_locals.request`, set by `site_context` (`freedom_ls/tests/site_context.py:15`), which restores it in `finally`. It is restored properly.
- Conclusion: the `build()` path is DB- and site-sensitive, but those inputs do not feed the asserted strings. They could only make the test error (not mismatch), which is not what the idea describes. The idea says "fails", with no output, so an error from setup cannot be excluded.

## 4. Tests and fixtures that change global state

Language and translation:

| Where | What | Restores? |
|---|---|---|
| `freedom_ls/form_engine/tests/test_phone_numbers.py:139` (line 138 test) | `with translation.override("ce")` | Yes (context manager). `override.__exit__` (`django/utils/translation/__init__.py:201-207`) calls `activate(self.old_language)`, where `old_language = get_language()`. With nothing active that is `"en-us"` (the setting), so the thread is left with `"en-us"` explicitly activated rather than no translation active. Harmless for English output. |
| `test_phone_numbers.py:156-165` | `settings.LANGUAGE_CODE = "fr"` (pytest-django `settings`) plus `override("udm")` | Restored by the `settings` fixture finalizer. `django/test/signals.py:144-149` (`language_changed`) resets `trans_real._default = None` and `trans_real._active = Local()` whenever `LANGUAGE_CODE` changes, on enter and on disable. Between the `override` exit and the finalizer the thread has `"fr"` activated (since `old_language` was `"fr"`), but the finalizer wipes it. |
| `test_phone_numbers.py:168-177` | `settings.LANGUAGE_CODE = "udm"` plus `override("udm")` | Same as above. |
| `test_phone_numbers.py:145-153` | fixture `_fresh_locale_caches` clears `phone_numbers._locale` and `_country_choices` `lru_cache`s before and after | Yes. |
| `freedom_ls/content_engine/tests/test_prices.py:253, 263, 277, 293` | `override_settings(LANGUAGE_CODE="en-us")` and `PRICE_LOCALE` | Yes (context managers). |

Not restored by `language_changed`: `trans_real._translations` is only cleared for `LANGUAGES`/`LOCALE_PATHS` changes (`signals.py:150-154`), not `LANGUAGE_CODE`. After the `"fr"` test, `_translations["udm"]` is a `DjangoTranslation` with a French fallback (and `_translations["fr"]` exists). Nothing English resolves through those objects, because `DjangoTranslation._add_fallback` skips English variants (from memory). This is a leak of cache content, not of the active language, and I found no path from it to the audit_log assertions.

Other global state:
- `translation.activate` without deactivate: no occurrence in `freedom_ls/`, `tests/` or `config/` (Grep, `.py`). Only `phone_numbers.py:33` reads `translation.get_language()`, and `form_engine/phone_numbers.py:292-307` documents that it deliberately avoids `LocaleMiddleware`.
- `LocaleMiddleware`: not in `MIDDLEWARE` (`config/settings_base.py:179-200`; dev adds only debug toolbar and browser-reload, `settings_dev.py:46,188`). The test client does not switch language.
- `locale.setlocale`, `FORMAT_MODULE_PATH`, `USE_L10N`, `_format_cache`, `reset_format_cache`, `timezone.activate`, `ContentType.objects.clear_cache`: no occurrences in tests or conftests.
- `timezone.override(...)`: `base/tests/test_date_display.py:26,33`, `base/tests/components/test_date_components.py:16`, `comms/tests/test_relative_time.py:58`. All context managers, and irrelevant to a `date`.
- `time_machine`: ~40 files, all as context managers or decorators with `tick=False` or default (`accounts/tests/*`, `api/tests/*`, `audit_log/tests/test_models.py:102`, `audit_log/tests/management/commands/test_prune_audit_log.py:27`, etc.). No `.start()` without a stop was found. freezegun is not used. Irrelevant to the asserted strings anyway.
- ContentType cache: `educator_interface/tests/migrations/test_0004_drop_legacy_panel_framework.py` (`transaction=True`, migrates back to 0003 and forward again, creates and deletes ContentTypes at lines 66-96) is the only test that churns ContentTypes. It cannot affect the asserted strings (section 3).
- Site cache and thread-locals: `site_context` clears `SITE_CACHE` and restores `_thread_locals.request` in `finally`. `drop_ambient_request()` (`site_context.py:58`) restores for streaming tests via `try/finally`.
- Module-scoped autouse `_disable_force_site_name` (`freedom_ls/conftest.py:50`) uses `override_settings`. `fast_password_hasher` (141) is session-scoped `override_settings`. Neither touches language.
- Scoped fixtures that write rows: `content_engine/tests/demo_content/conftest.py:12`, `tests/demo_content_fixtures.py:29,50,56`, `reports/tests/test_render.py:1880-1891` (module-scoped). Not shown to reach audit_log.
- Third-party code that activates a language (allauth, panel framework, django-axes, django-tasks, Django management commands): UNVERIFIED. Grep cannot read `.venv`. From memory, Django's `@no_translations` management commands restore the prior language, `LocaleMiddleware` is not installed, and allauth uses `translation.override`.

Verdict on `test_phone_numbers.py`: it restores in every path I traced (context managers plus the `settings` fixture, whose finalizer fires `setting_changed` and clears `_active`). It is first suspect only because it is the sole file in the repo that touches the active language. I could not show a leak.

## 5. Pytest configuration

- `pyproject.toml:89-105` `[tool.pytest.ini_options]`: `DJANGO_SETTINGS_MODULE = "config.settings_dev"`, `env = ["DJANGO_ALLOW_ASYNC_UNSAFE = True"]`, `testpaths = ["freedom_ls", "tests", "claude_plugins/fls-content"]`, `timeout = 300`, `--strict-markers -m 'not ci_only and not weasyprint and not dev_tooling' --disable-socket --allow-hosts=127.0.0.1,::1 --tracing=retain-on-failure --screenshot=only-on-failure --dist loadfile`.
- Plugins installed (`pyproject.toml:56-81`): pytest-django, pytest-env, pytest-mock, pytest-playwright, pytest-cov, pytest-randomly, pytest-socket, pytest-xdist, pytest-timeout, pytest-split. `-p no:randomly` appears only in the `mutmut` args (`pyproject.toml:475-480`), not the default. So `pytest-randomly` is active in normal and full runs: it shuffles module/class/function order and reseeds `random` per test, which makes an order-dependent leak intermittent. That matches the "some loaded full runs" description. `--dist loadfile` keeps a file's tests on one xdist worker, so phone-number and audit_log tests can share a worker process only if randomly/loadfile placement puts them there; each worker is its own process.
- Settings: `config/settings_base.py:282-288` `LANGUAGE_CODE = "en-us"`, `TIME_ZONE = "UTC"`, `USE_I18N = True`, `USE_TZ = True`. No `FORMAT_MODULE_PATH`, `LANGUAGES`, `LOCALE_PATHS` or `USE_L10N`. No `LocaleMiddleware`.
- Autouse fixtures, `freedom_ls/conftest.py` (re-exported by root `conftest.py:12`): `_disable_force_site_name` (module, 50), `_clear_django_cache` (69), `_isolate_media_root` (82), `_disable_preview_overrides` (127), `fast_password_hasher` (session, 141), `_clear_course_access_backend_cache` (183), `_clear_rule_kind_cache` (204), `_clear_messaging_policy_cache` (224), `_clear_deadline_policy_cache` (248). None touches translation, time zone or format caches. Per-app autouse: `comms/tests/conftest.py:9,15`, `course_applications/tests/conftest.py:12`, `deployment/tests/conftest.py:10`, `icons/tests/conftest.py:13`, `tests/conftest.py:6`.
- There is no `freedom_ls/audit_log/tests/conftest.py`, and no `freedom_ls/form_engine/tests/conftest.py` (not in the conftest Glob).
- Existing pattern for resetting a process cache around every test: the autouse fixtures at `freedom_ls/conftest.py:183-259` ("before and after each test", `cache_clear()`).

## 6. Project guidance

`claude_plugins/fls-dev/resources/flaky_tests.md`:
- Find the cause in the code or the test; never skip, delete, mark or retry-wrap it.
- Run the failing test with the preceding tests, with the seed pytest-randomly printed; "bisect the preceding tests for the one that leaves state behind (a module-level cache, a settings override, a thread-local site context, a changed environment variable) and make that test restore it" (section "Test order").
- This matches the idea's step 2. It lists no language-specific recipe.

`claude_plugins/fls-dev/skills/testing/SKILL.md`:
- Line 13 points flaky tests at `flaky_tests.md`.
- "Fixture placement" (line 61; the line is long and was omitted from my grep output, so I did not read it in full) and "conftest.py vs. plain module" (55-59) govern where a shared fixture goes. The visible rule: a fixture lives in the conftest closest to the tests that use it; root-conftest fixtures are for broad needs. Read lines 55-75 before choosing a location. Unread by me.
- Any test touching a site-aware model must take `mock_site_context` (81-83); this test does.

## 7. Where an edit would go

- The leaking test (if one is found): `freedom_ls/form_engine/tests/test_phone_numbers.py`, lines 138-177 (the three language tests and the fixture at 145-153).
- A narrow pin for this test: `freedom_ls/audit_log/tests/test_actions.py`, the test signature at line 226 or a `with translation.override("en")` around line 231. Requires `from django.utils import translation`. This is the idea's fallback.
- A suite-wide guard (if the leak is not found or is outside the repo): a new autouse fixture in `freedom_ls/conftest.py` near line 259, beside the other "reset before and after each test" fixtures, which calls `translation.deactivate_all()` or `translation.activate(settings.LANGUAGE_CODE)` before and after each test. This also protects downstream projects that star-import `freedom_ls.conftest`. A concrete project's own tests could be affected, so weigh it.
- A new conftest `freedom_ls/audit_log/tests/conftest.py` would be the closest placement for an audit_log-only pin.

## 8. Candidate causes, ranked

1. **Some earlier test in the same worker leaves a non-English (or `None`) active translation** (likelihood: highest, but unproven). Evidence for: the failing test is the only one in its module whose asserted text depends on `gettext`/`ngettext`/`dateformat` `M`; it passes alone; it fails only in some full runs; pytest-randomly is on; `test_phone_numbers.py` is the only file that sets the active language and `LANGUAGE_CODE`. Evidence against: every path in that file restores the state (context manager plus the `settings` fixture finalizer, whose `setting_changed` receiver wipes `_active`); nothing else in `freedom_ls/`, `tests/` or `config/` activates a language; `LocaleMiddleware` is absent. The unchecked space is third-party code in `.venv`. A leak would also be expected to break `test_date_display.py` ("3 Nov 2026", `days_text`), which is not reported; that is a point against, unless those tests ran before the leak.
2. **Cache content left by `LANGUAGE_CODE="fr"/"udm"` tests in `trans_real._translations`** (low). `LANGUAGE_CODE` changes do not clear `_translations`, so `"udm"` keeps a French fallback. I found no way for it to reach an English lookup. Unproven.
3. **`build()` raising or misbehaving under DB, site or ContentType state** (low as a source of a wrong string, since none of it feeds the asserted text; moderate as a source of an error). `OrganisationFactory.build` queries the DB for the slug; `ContentType.get_for_model` can hit the DB or a stale cache. The idea says "fails" without saying assertion or error, so the failure type is itself unknown.
4. **Time, time zone, format cache, locale caches** (very low). The code path uses a plain `date`, a literal format string, and no `now()`.

## 9. What is unproven

- No failure output exists, so I do not know whether the failure is an `AssertionError` (and which of the 7 cases) or an error in setup.
- I have not run anything. I did not reproduce, bisect, or confirm any ordering.
- Third-party leaks in `.venv` are unchecked (Grep skips it).
- `django/utils/formats.py` and `django/utils/dateformat.py` behaviour for `date_format(value, "j M Y")` is from memory, not re-read.
- The "Fixture placement" paragraph of `skills/testing/SKILL.md` was not read in full.
- Whether any run actually placed `test_phone_numbers.py` before this test in one process is unknown (randomly seed and xdist assignment were not kept).

Reproduction suggested by this reading (matches the idea's step 1): in one process with a fixed order, run `freedom_ls/form_engine/tests/test_phone_numbers.py` then `freedom_ls/audit_log/tests/test_actions.py -k course_progress` with `-p no:randomly` and no `-n`. To make a leak visible without a full run, add a temporary `print(translation.get_language())` or an assertion on `trans_real._active` at the start of the audit_log test. If it passes, bisect with the printed randomly seed.

status: ok
