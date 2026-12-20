# Best practices: user-manual-bugs-render-2026-12-16

Written from established Django and web guidance. URLs are the canonical references. Nothing was fetched this run, so check a URL before quoting it.

## 1. One datetime shown to two users (A1)

- Keep `USE_TZ = True`. Store and compare in UTC. Convert only at display time.
- A 2 hour gap between two pages means one page renders the stored UTC value and the other renders `localtime`, or the two pages use different active timezones. Pick one rule for both pages.
- Django converts datetimes to the current timezone in templates when `USE_TZ` is on. It uses the active timezone, falling back to `TIME_ZONE`. Do not call `.strftime` in a view on an aware datetime. That skips conversion. Use the template filter or `timezone.localtime(value)` first.
- If each viewer should see their own zone, store a timezone on the user (or organisation) and activate it in middleware with `timezone.activate(...)` per request. Otherwise show every viewer the site `TIME_ZONE`. Either way, both the learner and educator pages must go through the same path.
- To pin a zone for one value, use `{% timezone "Africa/Johannesburg" %}...{% endtimezone %}` or `{{ value|timezone:"..." }}`. Show the zone name or offset when two zones can meet.
- Test with `override_settings(TIME_ZONE=...)` and `timezone.override`. Assert the rendered text on both pages is equal.
- https://docs.djangoproject.com/en/stable/topics/i18n/timezones/
- https://docs.djangoproject.com/en/stable/ref/templates/builtins/#timezone

## 2. History / audit log: snapshot or resolve (A4, A7 audit icon)

- Audit trail guidance: record who acted as a stable foreign key (user id), and show the current display name by resolving it at read time. A log row then follows renames, which is what A4 expects ("Amara Okafor").
- Snapshot the actor's identifier (email or name) as well, only so the row still reads after the account is deleted or anonymised. Use the snapshot as a fallback when the FK is null (`on_delete=SET_NULL`), not as the first choice.
- Fall back in display order: current full name, then email, and make the initials tile use the same chain. A row with no initials (the generic person icon in A7) is the same fault: the avatar helper needs the fallback too.
- Do not rewrite old rows to fix names. Resolve at render, with `select_related("actor")` to avoid N+1.
- django-simple-history keeps `history_user` as an FK and shows the current user. django-auditlog stores `actor` as an FK plus `actor_email`. Both follow the "FK first, snapshot as fallback" shape.
- https://django-simple-history.readthedocs.io/en/latest/user_tracking.html
- https://django-auditlog.readthedocs.io/en/latest/usage.html

## 3. Absolute URLs in emails (A6)

- `request.build_absolute_uri()` is right whenever a request exists. It uses the request's host and port, so it is correct behind a dev server on any port. The footer should use the same source as the email's link, so they cannot disagree.
- The Sites framework (`Site.objects.get_current()`) is a stored `domain` value. It is the right tool when there is no request (management commands, Celery) and for multi-site. It goes stale on non-default ports unless the Site row is updated. Port 8000 in the footer is the usual sign of a Site row set to `127.0.0.1:8000`.
- FLS is site-aware, so keep the Site row for request-less sending. In request context, build the footer host from `request.get_host()`. In dev, keep the Site row in step with the serving port in the seed, or derive it from an env var.
- In production, set `ALLOWED_HOSTS` and `SECURE_PROXY_SSL_HEADER`, and `USE_X_FORWARDED_HOST` if behind a proxy, so `build_absolute_uri` is right.
- https://docs.djangoproject.com/en/stable/ref/contrib/sites/
- https://docs.djangoproject.com/en/stable/ref/request-response/#django.http.HttpRequest.build_absolute_uri

## 4. Selection and expansion across responsive layouts (A2, A3)

- Hold selection and expansion state in one place, not in two DOM trees. Either render the table and the cards from one server-side state (selected ids in a hidden input, a session, or the URL), or keep one set of ids in one client store (for example one Alpine `x-data` object) that both layouts bind to with `:checked` and `:open`.
- Prefer one DOM with CSS-only responsive change (grid or `display` changes on one set of elements) over two parallel markups switched at a breakpoint. Then the checkboxes are the same inputs at every width. Where two markups must stay, give both the same `value=id`, bind each to the shared id set, and re-apply the set on resize or after an HTMX swap.
- The "2 selected" bar with unticked cards is the symptom of the count and the checkbox state living in different places. Derive the count from the id set.
- A2: opening a side panel narrows the content container, so a viewport media query is the wrong trigger. Use container queries (`@container`, Tailwind `@container` and `@md:`), so the layout depends on the table's own width, or keep the table layout and let it scroll. Keep expanded row ids in the shared state so a layout switch or an HTMX swap cannot collapse them. Use `<details>` or `aria-expanded` bound to that state.
- HTMX swaps replace DOM. Use `hx-preserve` for state that must survive, or send the selected and expanded ids back with the request and re-render them.
- https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_containment/Container_queries
- https://tailwindcss.com/docs/responsive-design#container-queries
- https://htmx.org/attributes/hx-preserve/

## 5. Idempotent, realistic dev seed data (part B)

- Make each seed rerunnable: `get_or_create` / `update_or_create` keyed on a natural key (email, slug), and set the fields that must hold on each run. A second run must not make a second user or reset a renamed one (the `--email-a` case). Key on a stable identifier that survives a rename, not on the display name.
- Use realistic names, titles and domains. Reserve `example.com`, `example.org` and `.test` addresses (RFC 2606 and 6761) for fake mail. Avoid `.invalid` placeholders in anything a screen shows. Do not name rows after the test scenario ("Capped quiz", "QA ...") when the output is shown to readers. Name them after the domain story.
- Share one persona and organisation set across seeds (one Amara, one Your Brand) instead of each seed inventing its own. A shared base seed that others call removes duplicate names and duplicate courses in filters.
- Put people in the organisation the screens show (Your Brand). Pass the organisation as a parameter with that default.
- Make scenario seeds produce the state they claim (retired content, a restarted learner), and make the "already used" state reset or pick a fresh learner on rerun.
- Keep summary output derived from the object just created, so it cannot name another learner.
- Do not build into seeds what the manual does not need. Per the answers, demo-course content (B1) stays as it is, and QA naming need not be preserved.
- https://docs.djangoproject.com/en/stable/howto/custom-management-commands/
- https://docs.djangoproject.com/en/stable/ref/models/querysets/#update-or-create
- https://www.rfc-editor.org/rfc/rfc2606

## 6. AUTH_PASSWORD_VALIDATORS in development (part C)

- Django's own guidance is to configure validators in the settings. There is no reason to disable them in dev, and an empty list hides the screens the manual must show. Use the same four default validators in base settings (similarity, minimum length, common password, numeric) so dev matches production.
- If dev convenience needs weak passwords, let a developer opt out through an env var that is off by default. Do not make an empty list the default.
- Seeds that set passwords with `set_password` skip validators. If a seed must run through them, call `validate_password`. Seed passwords should still satisfy the rules, so the demo users can log in after a password change flow.
- Tests: assert the validators are present in dev settings, and test that a weak password is rejected on the create-account and reset-password forms.
- https://docs.djangoproject.com/en/stable/topics/auth/passwords/#password-validation
- https://docs.djangoproject.com/en/stable/ref/settings/#auth-password-validators

status: ok
