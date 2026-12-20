# Research: reference implementations

Written from background knowledge of these projects. No pages were fetched in this pass, so check the URLs before relying on details.

## 1. Quiz attempt times, learner vs educator (idea A1)

- Moodle stores attempt `timestart` and `timefinish` as UTC unix timestamps. It formats them at display time with `userdate()`, which uses the **viewing user's** timezone. Learner and teacher can see different clock times for one instant if their timezones differ, and Moodle accepts that. https://docs.moodle.org/en/Quiz_attempts_report
- Open edX stores UTC and renders in the user's preferred timezone. Some views fall back to the browser's local time. https://docs.openedx.org/en/latest/
- Takeaway: a two-hour gap is the signature of a UTC vs local-zone mismatch. Sources of it are one page using `timezone.localtime` or `|date` under `USE_TZ` and the other a raw UTC value, or a pre-formatted string. Reference systems either use one formatter for both roles or show the zone. Both are options for FLS.
- Django: with `USE_TZ=True`, templates convert aware datetimes to the current timezone. `{% timezone %}` and `localtime` control it. https://docs.djangoproject.com/en/stable/topics/i18n/timezones/

## 2. Audit-log actor names (idea A4)

- django-auditlog stores `actor` as a nullable FK to the user. It also stores `actor_email` and `remote_addr` as a snapshot. Rendering the name does an FK lookup, so it follows later renames. The email is a fallback if the user is deleted. https://django-auditlog.readthedocs.io/en/latest/
- django-simple-history stores `history_user` as an FK, set null on delete. The name always comes from a lookup. There is no snapshot, so the name is current. https://django-simple-history.readthedocs.io/en/latest/historical_model.html
- Takeaway: both reference libraries resolve the **live user** by FK for display. A snapshot is only a fallback. FLS showing a stale email suggests it displays a stored string. Switching the display to the FK, with the stored value as a fallback, matches the references.

## 3. Absolute URLs in emails (idea A6)

- Django `Site` (`django.contrib.sites`) stores a static `domain`. It can't know the port a request came in on. `get_current_site(request)` falls back to `RequestSite` (the request host, port included) when `SITE_ID` is unset. A footer built from `Site.domain` shows the seeded value (for example `127.0.0.1:8000`) whatever port serves. https://docs.djangoproject.com/en/stable/ref/contrib/sites/
- django-allauth builds email links with `build_absolute_uri(request, path)`. That uses the request host, or `Site` when there is no request. The email context carries `current_site`, so link and footer come from one source. https://docs.allauth.org/en/latest/
- Takeaway: derive the link and the footer from the same source. Either both use the request host, or both use `Site.domain`. A split between them produces this bug. For a dev server, update the `Site` row or use the request.

## 4. Table row selection across responsive re-render (idea A2, A3)

- TanStack Table keeps selection in table state (`rowSelection`, keyed by row id), apart from the DOM. Any layout change re-renders from state, so ticks survive. Row ids are stable (`getRowId`). https://tanstack.com/table/latest/docs/guide/row-selection
- Django admin changelist is server-rendered with checkboxes `name="_selected_action"`. The row-count text ("2 of 100 selected") comes from JS counting the checked inputs in the DOM. It has no responsive duplicate markup. Actions.js reads the DOM. https://docs.djangoproject.com/en/stable/ref/contrib/admin/actions/
- Takeaway: the bug (a "2 selected" bar with unticked cards) means the table and card layouts hold **separate inputs** and only one set was ticked. Fixes in the references' style are:
  - Keep selection in one store (a set of ids) and render every checkbox's `checked` from it.
  - Render one set of DOM and restyle it with CSS.
- The same applies to expansion state (A2). Store expanded quiz ids apart from the layout, so a breakpoint change doesn't reset them.

## 5. Django default `AUTH_PASSWORD_VALIDATORS` (idea C)

- `startproject` (project template `settings.py-tpl`) sets four validators. Each uses `django.contrib.auth.password_validation.`:
  - `UserAttributeSimilarityValidator`
  - `MinimumLengthValidator` (default minimum 8)
  - `CommonPasswordValidator`
  - `NumericPasswordValidator`
- https://docs.djangoproject.com/en/stable/topics/auth/passwords/#enabling-password-validation
- Django's own default `global_settings` value is `[]`, so a project that dropped them in dev disables validation. Restoring the four names in dev settings, or in a dev-only override, is the standard fix. The manual's password-rules screens then show Django's validator help texts.

status: ok
