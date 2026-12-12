# Prior art: unclear 403s on form submission

Question: what has been tried already, here or elsewhere, and what happened?
Limits: the research worker had no shell, so `git log --grep` was not run. "Here" findings come from spec_dd/ and the current source. No commit hashes are cited, so a follow-up could search the git history for these specs.

## Here (this repo)

### No earlier spec, idea or bug covers 403 UX
- A search of `spec_dd/` (0. paused, 1. next, 2. in progress, 3. done) for CSRF, 403, `CSRF_FAILURE_VIEW` and `htmx:responseError` found no earlier spec or idea about CSRF-failure messaging, expired verification links or cookie-blocker guidance. This spec is the first. The hits are all incidental.
- `CSRF_FAILURE_VIEW` is not set anywhere in `config/` or `freedom_ls/`. A CSRF failure today therefore shows Django's stock `django/views/templates/csrf_403.html`, not FLS's styled page.
- No `htmx:responseError` handler was found in `freedom_ls/` or `config/` .py, .html or .js files, though the search was only partial. So a 4xx on an HTMX form is, in htmx 2, silently not swapped.

### The 403 page that exists
- `freedom_ls/base/templates/403.html` (with 404.html and 500.html) extends `_error_base.html` and uses the `c-error-page` component. Its only copy is "You do not have access to this page / Your account does not have permission... ask an administrator". That fits permission denials. It is wrong for a CSRF failure, a missing IP header, or an expired link, all of which also reach it through Django's `permission_denied` handler. This is the root of the "unclear 403" in the idea.
- The security-audit research (`spec_dd/3. done/2026-03-13_21:21_security-audit/research_iso27001.md:181`) recommended custom `400/403/404/500.html` templates. The audit spec (`1. spec.md`) set `CSRF_COOKIE_SECURE=True`, `CSRF_COOKIE_HTTPONLY=True` and `CSRF_COOKIE_SAMESITE="Lax"`. It said nothing about the failure experience. These cookie settings are relevant here: Lax and Secure cookies are what cookie blockers and in-app browsers most often break.

### Why `get_client_ip` refuses (decision history)
1. `spec_dd/3. done/2026-05-05_08:18_better-registration/` (`1. spec.md:103,216`, `2. plan.md:49-55`, `threat_model.md:117`) introduced `freedom_ls.accounts.utils.get_client_ip`. It was the single sanctioned source of IP for `LegalConsent`, replacing direct `REMOTE_ADDR` reads, which the threat model said was spoofable and wrong behind a proxy. The original plan took the leftmost value of a configured header and returned `""` when nothing was available. It never refused.
2. `spec_dd/3. done/2026-08-30_16:11_prepare-to-deploy/1. spec.md:252-293` ("Visitor identity behind the edge") changed the meaning of `TRUSTED_PROXY_IP_HEADER` to a plain header name such as `X-Real-IP`. Its reasoning:
   - It removed the comma-split, because the leftmost entry of `X-Forwarded-For` is whatever the visitor typed.
   - It validated the value with `ipaddress.ip_address()`. `LegalConsent.ip_address` and axes' `AccessAttempt.ip_address` are `GenericIPAddressField` columns written without `full_clean`, so a bad value reached Postgres as an `inet` and raised a `DataError`.
   - At that point a bad or missing header fell back to `REMOTE_ADDR`.
   - It set `AXES_CLIENT_IP_CALLABLE = "freedom_ls.accounts.utils.get_client_ip"` and `AXES_LOCKOUT_PARAMETERS = [["ip_address","username"]]`.
3. The current code (`freedom_ls/accounts/utils.py:24-61`) goes further and raises `PermissionDenied`. The docstring says a fallback address "that every other visitor behind the same misconfigured edge would also get" would collapse them all onto one axes key and one consent IP. A missing header means the edge is misconfigured or was bypassed. The message names the header, never the value, to keep attacker input out of logs. I did not find the spec that made the fallback-to-refuse change. It is not in spec_dd by the searched names, so look in git history.
4. `config/settings_prod.py:121-135` says naming the header "removes allauth's fallback to REMOTE_ADDR, so the edge header becomes load-bearing for login and signup" and that a different edge header "would otherwise 403 every login". The 403 on misconfiguration is deliberate, so the bug is the message and the consent case, not the refusal itself. `answers.md` already narrows the relaxation to consent records. Axes keeps refusing.
5. A queued idea, `spec_dd/1. next/settings-defaults-tests-assert-against-the-downstream-config-package/idea.md`, concerns tests that assert `TRUSTED_PROXY_IP_HEADER = "X-Real-IP"`. It is unrelated except that tests for this spec should not depend on the downstream config package.

### Other related
- `spec_dd/3. done/2026-07-17_09:57_support-concrete-project-deployment-1-prod-settings/` warns that `TRUSTED_PROXY_IP_HEADER` is not `SECURE_PROXY_SSL_HEADER`. Do not conflate the two in user-facing copy.
- `redirect_to_auth` in `accounts/utils.py:137-166` is the one existing example of HTMX-aware error handling here: a 204 plus `HX-Redirect` instead of a 302, because htmx follows redirects inside its XHR. It is a precedent for a response helper that branches on the `HX-Request` header.
- Expired verification links are handled by django-allauth's confirmation views. No FLS override or earlier decision exists in spec_dd.

## Elsewhere

### Django CSRF failure UX
- #21322 "Cookie-averse users get CSRF failure without a clear explanation" was fixed in 2013 ("Fixed #21322 -- Error message when CSRF cookie is missing"). The stock `csrf_403.html` shows a specific no-cookie paragraph when the failure reason is `REASON_NO_CSRF_COOKIE`. That is the hook the answers file chose: use the failure reason, with no JS pre-check. https://code.djangoproject.com/ticket/21322
- #17732 asked for an "ensure cookies are enabled" message. It was closed because a fix should not couple to the session framework or change existing behaviour. https://code.djangoproject.com/ticket/17732 This supports detecting cookies only on failure, not up front.
- #35328 "Improve CSRF Origin checking messaging" shows the messaging is still being refined. https://groups.google.com/g/django-updates/c/7yK-HCDKa50
- #34830 "csrf_failure view missing context processors" is a trap for a custom `CSRF_FAILURE_VIEW`. The default view renders without context processors, so a styled page that extends the site base template may break or lose context (site, user, request). Test the custom view with a real extending template. https://groups.google.com/g/django-updates/c/3iwTt7X-9zA/m/AFIzCVlIAwAJ
- #27763 notes the docs on `CSRF_FAILURE_VIEW` are hard to follow, especially for AJAX. https://groups.google.com/g/django-updates/c/dzIHiXx7mQs/m/u8ldEwXQAwAJ
- A django-users thread, "Only Two Users Get: Forbidden (403) CSRF verification failed", gives the usual advice: point `CSRF_FAILURE_VIEW` at a custom view and tell users to enable cookies. https://groups.google.com/g/django-users/c/EIOu3KO5io4
- `django/views/csrf.py` (`csrf_failure(request, reason="", template_name=...)`) takes `reason`. The `CSRF_FAILURE_REASON` constants (`REASON_NO_CSRF_COOKIE`, `REASON_BAD_TOKEN` and others) live in `django.middleware.csrf`. A custom view receives the same `reason`.

### allauth and expired confirmation links
- Expiry is `ACCOUNT_EMAIL_CONFIRMATION_EXPIRE_DAYS` (default 3). https://docs.allauth.org/en/dev/account/configuration.html
- allauth's stock behaviour on an expired or invalid link renders `email_confirm.html` with an "invalid link" message and a link to request a new one (the `email_confirmation` page and the `account_email` management page). This was not verified against the installed version, so check the installed allauth.
- Codeberg issue #4832 "Expired verification or password reset code: the user is redirected without any message" is the same problem class: the user is redirected with no explanation. It was reported for the code-based flow, not the link flow. https://codeberg.org/allauth/django-allauth/issues/4832
- A mintlify mirror lists `ACCOUNT_EMAIL_VERIFICATION_MAX_RESEND_COUNT`. This is unverified, so check the official docs. https://www.mintlify.com/pennersr/django-allauth/concepts/email-verification
- The lesson for the chosen "show a Resend button, send nothing automatically" design: rate limits on confirmation emails already exist in allauth (`ACCOUNT_RATE_LIMITS`, which FLS already sets per the audit and prepare-to-deploy specs). The button must be a POST, because a GET that sends mail is triggered by link prefetchers and scanners.

### htmx and 403
- htmx 2.x does not swap 4xx and 5xx responses by default. It fires `htmx:responseError`, and the form appears to do nothing. https://htmx.org/quirks/ and https://htmx.org/extensions/response-targets/
- Common workaround: a `document`-level listener for `htmx:responseError` that reads `evt.detail.xhr.status` and writes a message. Alpine's `@htmx:responseError` has been reported as unreliable, so use `addEventListener` on `document`. https://flaviocopes.com/courses/htmx/handle-http-errors/
- The FLS convention is HTTP 422 for HTMX validation errors (CLAUDE.md), which htmx 2 does not swap either unless configured. How FLS swaps 422 (`htmx:beforeSwap` config) is where a 403 CSRF branch belongs. Check the existing handler before adding another.
- htmx 4 changes the event name to `htmx:response:error` and swaps error HTML by default, restoring 2.x behaviour through `htmx.config.noSwap`. FLS is on 2.x, but write the handler so it is easy to port. https://four.htmx.org/reference/events/htmx-response-error

## Takeaways for the spec
1. The 403 template is permission-denied copy only. CSRF, IP and link failures need their own pages or messages. Do not reuse 403.html as is.
2. Django already distinguishes the no-cookie reason, and Django's own tickets chose to detect cookies only at failure time. This matches the answers file.
3. A custom `CSRF_FAILURE_VIEW` must render safely without context processors (#34830), and must branch on `HX-Request` so HTMX forms get an inline fragment that keeps their typed input, with a 4xx status that the htmx handler swaps.
4. The refusal in `get_client_ip` is deliberate (spoofing and key-collapse risk). The change is confined to the consent caller, where a null IP is stored, as the answers file says. Axes must keep the refusal. `LegalConsent.ip_address` must be nullable. Check the model and migration.
5. Resend must be a POST behind a button and go through allauth's rate limits.

Not done: `git log --grep` for csrf, 403, error page, ip, consent, verification and proxy (no shell available). This is the gap in the "here" coverage.

Sources: https://code.djangoproject.com/ticket/21322 , https://code.djangoproject.com/ticket/17732 , https://groups.google.com/g/django-updates/c/3iwTt7X-9zA/m/AFIzCVlIAwAJ , https://groups.google.com/g/django-updates/c/7yK-HCDKa50 , https://groups.google.com/g/django-updates/c/dzIHiXx7mQs/m/u8ldEwXQAwAJ , https://groups.google.com/g/django-users/c/EIOu3KO5io4 , https://codeberg.org/allauth/django-allauth/issues/4832 , https://docs.allauth.org/en/dev/account/configuration.html , https://htmx.org/quirks/ , https://flaviocopes.com/courses/htmx/handle-http-errors/ , https://four.htmx.org/reference/events/htmx-response-error

status: ok
