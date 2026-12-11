# Research: best practices for clear 403 errors (better-error-messages)

Scope: Django 6 + HTMX 2 + django-allauth + django-axes. Constraints from `answers.md`: resend button for expired verification links; consent records continue with a null IP while axes lockouts still refuse; HTMX CSRF failures show an inline message and keep typed input; cookie-blocking detected only from the CSRF failure reason.

## 1. Django CSRF_FAILURE_VIEW and `reason`

- `CSRF_FAILURE_VIEW` defaults to `django.views.csrf.csrf_failure`. The middleware calls `view(request, reason=reason)`, so the signature must be `def csrf_failure(request, reason="")`. Return a response with status 403 (the default view's template is `403_csrf.html`).
- Reason constants in `django.middleware.csrf` (messages from Django source):
  - `REASON_NO_CSRF_COOKIE` "CSRF cookie not set." Raised when the cookie secret is absent. This is the cookie-blocked or cookie-expired signal.
  - `REASON_CSRF_TOKEN_MISSING` "CSRF token missing." No token in POST body or `X-CSRFToken` header. For FLS this usually means a template lacking `{% csrf_token %}` or an HTMX request outside the `hx-headers` scope. It is a developer bug, not a user error.
  - Bad token: `_bad_token_message()` text, such as "CSRF token from POST incorrect.", plus a format variant. The token is stale (rotated at login, another tab, back button) or the cookie was replaced. The user fix is to reload.
  - `REASON_BAD_ORIGIN`, `REASON_NO_REFERER`, `REASON_BAD_REFERER`, `REASON_MALFORMED_REFERER`, `REASON_INSECURE_REFERER`: origin and referer checks. These point to proxy or `CSRF_TRUSTED_ORIGINS` misconfiguration, or privacy tools that strip Referer. The user can't act on them except by retrying. Admins can.
- The `reason` string contains internals, such as the origin or host. It is meant for logs and DEBUG, not users.
- Practical design: map the reason to a small internal category in the view, for example `cookie_missing`, `stale_token`, or `other`. Match on the constants, never on message text. Render a fixed, friendly message per category.
- Django FAQ: the secret rotates on every login, so forms loaded before login fail afterwards. This is the main cause of "expired token" in a learning platform with long-lived tabs.

Sources:
- https://docs.djangoproject.com/en/stable/ref/csrf/
- https://raw.githubusercontent.com/django/django/main/django/middleware/csrf.py

## 2. Security-safe wording

- Do not show the raw `reason`, origin or referer values, host names, trusted-origin lists, header names, or the proxy header name and value in the page. Log them server-side (logging only if the spec allows it, since the project says not to add logging unless asked).
- Do not confirm whether an email address has an account. On an expired verification link, the resend flow must give the same response whether or not the email exists. That is the OWASP guidance for account-enumeration-safe messaging.
- Say what happened in user terms and what to do next: "Your session on this page timed out. Reload the page and try again." Avoid blame, jargon ("CSRF", "token") and codes in the main text. A short reference ID or a collapsed "technical details" block is acceptable only if it is generic.
- Cookie message: say the site needs cookies to keep forms safe, name common causes (browser setting, cookie or content blocker, private mode), and give steps (allow cookies for this site, turn off the blocker for this site, reload). Cookie-missing is safe to say because it reveals nothing about the server.
- Keep status 403 (Django convention). Add `Cache-Control: no-store` to avoid caching a failure page.
- For the IP failure, show users nothing about the proxy setup. A generic "we couldn't process your request" is enough for lockout paths, and the detail goes to the admin log. This matches the OWASP error-handling guidance of generic messages for users and detail in logs.

Sources:
- https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html (same-response principle)
- https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html

## 3. CSRF failures on HTMX requests

- The FLS convention is `hx-headers='{"X-CSRFToken": "{{ csrf_token }}"}'` on `<body>`. The token is baked into the page at render time, so a long-open page, a login in another tab, or a cookie rotation makes it stale. This is the same stale-token failure as in section 1.
- HTMX does not swap 4xx and 5xx responses by default. A 403 from the failure view is dropped silently, and the user sees "nothing happens". This is the central problem. Options:
  1. In the failure view, detect `request.headers.get("HX-Request") == "true"` and return a small HTML fragment. Pair it with the `htmx:beforeSwap` event (`evt.detail.shouldSwap = true; evt.detail.isError = false;` for the 403 and 422 statuses) or `htmx.config.responseHandling` (HTMX 2) so the fragment swaps. HTMX 2's `responseHandling` config maps status codes to swap behaviour, for example `{code:"403", swap:true, error:false}`.
  2. Use `HX-Retarget` and `HX-Reswap` response headers so the message lands in a dedicated error container without swapping the form. This keeps typed input visible, which matches the answers file. Example: `HX-Retarget: #form-error`, `HX-Reswap: innerHTML`.
  3. Listen for `htmx:responseError` and render a message in JS. This is a fallback for anything not covered by the server fragment.
- Non-HTMX posts: render a full error page (a template extending the base layout) with a "Go back and reload" link. Do not use `HX-Redirect` for failures, because the typed data would be lost.
- Preserving input: do not reload or redirect automatically. Offer a "Reload page" button (`onclick="location.reload()"` or a link). Some browsers keep form values on a soft reload, but not reliably, so show the message beside the still-present form.
- HTMX docs recommend the body-level `hx-headers` token for Django, with the `{{ csrf_token }}` caveat above. An alternative that avoids staleness is to read the cookie at request time via `htmx:configRequest` and set `evt.detail.headers["X-CSRFToken"]`. That tolerates token rotation within a still-loaded page, but not a missing cookie. It requires `CSRF_COOKIE_HTTPONLY = False`, which is the Django default.
- Use HTTP 403 for CSRF, not 422. The project convention of 422 is for validation errors.

Sources:
- https://htmx.org/docs/#csrf-prevention
- https://htmx.org/docs/#response-handling
- https://htmx.org/events/#htmx:beforeSwap
- https://htmx.org/headers/hx-retarget/
- https://htmx.org/headers/hx-reswap/
- https://docs.djangoproject.com/en/stable/howto/csrf/

## 4. CSRF cookie and session lifetime choices

- `CSRF_COOKIE_AGE` defaults to one year (Django docs say 31449600 seconds), so cookie expiry is rarely the cause. Setting it to `None` makes it a session cookie, which is worse: the cookie disappears when the browser closes, and the next form on a restored tab fails with "CSRF cookie not set". Keep the long default.
- `CSRF_USE_SESSIONS = True` stores the secret in the session. Pros: one lifetime to reason about, and not readable by JS. Cons: the token expires with the session, so a session timeout becomes a CSRF failure. It needs a session for anonymous users (so the login and signup pages create one), and it rules out cookie-reading for HTMX (the `{{ csrf_token }}` template approach still works). For a learning platform where learners leave tabs open for hours, the cookie-based default is more forgiving.
- Session lifetime: `SESSION_COOKIE_AGE` defaults to 2 weeks. A learner session that outlives the tab is fine. Rotation on login is the usual trigger for stale tokens, which no lifetime setting fixes. The mitigations are better messaging, or the `htmx:configRequest` cookie read from section 3.
- `CSRF_COOKIE_SAMESITE`: default `Lax`. Keep `Lax`. `Strict` can drop the cookie on cross-site navigations (a link from an email or LMS embed) and produce "cookie not set". Setting `None` is only for embedding in third-party iframes, and needs `CSRF_COOKIE_SECURE`. Cookie blockers and some embedded or iframe contexts block third-party cookies, so FLS embedded in another site (LTI-style) would show the cookie failure.
- `CSRF_COOKIE_SECURE = True` is correct on HTTPS. A mismatch behind a proxy that fails to set `SECURE_PROXY_SSL_HEADER` leads to Origin and Referer failures (`REASON_BAD_ORIGIN`). That is an admin fix.
- `CSRF_TRUSTED_ORIGINS` must list the scheme and host (Django 4+ format, `https://example.com`), or Origin checks fail behind proxies.
- Make sure pages that render forms are not served from a cache that freezes the token (full-page caching, CDN). Use `Vary: Cookie` or exclude them.

Sources:
- https://docs.djangoproject.com/en/stable/ref/settings/#csrf-cookie-age
- https://docs.djangoproject.com/en/stable/ref/settings/#csrf-use-sessions
- https://docs.djangoproject.com/en/stable/ref/settings/#csrf-cookie-samesite
- https://docs.djangoproject.com/en/stable/ref/csrf/

## 5. allauth: expired confirmation keys and resend rate limiting

- `ACCOUNT_EMAIL_CONFIRMATION_EXPIRE_DAYS` defaults to 3. `ACCOUNT_EMAIL_CONFIRMATION_HMAC` defaults to True: keys are HMAC-signed with no server-side state, so an expired key cannot be looked up to find the email or user.
- allauth's built-in behaviour for an invalid or expired key: `ConfirmEmailView` renders `account/email_confirm.html` (the page has an invalid-link state) with a link to the email management page ("issue a new email confirmation request"). Nothing is sent automatically. This matches the chosen design: show a message and a button, and send nothing until clicked.
- Because the HMAC key is dead after expiry, the page cannot know the address. Options for a resend button:
  1. Link to allauth's email management page (needs login). Fine for logged-in users, and not for people who cannot log in.
  2. Ask for the email address on the expired-link page and POST to a resend endpoint. Always respond with the same text ("If that address has a pending verification, we've sent a new link"), to avoid enumeration.
  3. Decode the expired key to recover the address: HMAC keys are signed with Django's `signing` (`TimestampSigner`-style). `EmailConfirmationHMAC.from_key()` returns None if the signature is bad or the key is expired. Subclassing the adapter or view to read the payload of an expired-but-validly-signed key is possible, but it is custom code and depends on allauth internals. Check the version before relying on it.
- Resending: `EmailAddress.send_confirmation(request)` (or `adapter.send_confirmation_mail`) is the supported API. In allauth 0.58+ the `confirm_email` rate limit protects it.
- Rate limiting: `ACCOUNT_RATE_LIMITS["confirm_email"]` defaults to `1/3m/key` for links (`1/10s/key` for codes), covering manual resends and emails triggered by logging in with an unverified account. Limits live in the Django cache, so a DummyCache breaks them. A hit renders `429.html` or calls a custom `handler429`. FLS should ship a friendly 429 template ("wait a few minutes before asking again"), so the resend button does not end in a bare error. Defaults for related actions: `login_failed` `10/m/ip,5/5m/key`, `signup` `20/m/ip`, `login` `30/m/ip`.
- UX: show a cooldown message on the button (disable it after the click). Do not send on GET. The resend must be a POST with CSRF, so an old link fetched by email scanners or link previewers does not trigger mail.
- Email scanners: some mail security tools prefetch links. With `ACCOUNT_CONFIRM_EMAIL_ON_GET = False` (default), GET only shows a confirm page, so prefetch does not consume the key.

Sources:
- https://docs.allauth.org/en/latest/account/configuration.html
- https://docs.allauth.org/en/latest/account/rate_limits.html
- https://docs.allauth.org/en/latest/common/rate_limits.html
- https://docs.allauth.org/en/latest/account/views.html
- https://github.com/pennersr/django-allauth/blob/main/allauth/account/models.py (EmailConfirmationHMAC)

## 6. Client IP behind a proxy, and consent without an IP

How allauth handles it:
- allauth cannot determine the client IP out of the box. `ALLAUTH_TRUSTED_PROXY_COUNT` (default 0) sets the number of trusted proxies, and `ALLAUTH_TRUSTED_CLIENT_IP_HEADER` names a header set by a trusted proxy (for example `CF-Connecting-IP`, `X-Real-IP`). Beyond that, override the adapter's `get_client_ip()`. `X-Forwarded-For` is trivially spoofed, which is why it is not trusted by default. In allauth's implementation, a misconfigured count raises a `PermissionDenied` (a 403) rather than guessing. That is the source of the bare 403. The allauth docs do not describe the failure behaviour, so confirm in the allauth source (`allauth/core/internal/httpkit.py`, `get_client_ip`) for the installed version.
- Rate limits keyed per IP depend on a correct IP. Refusing when it is unknown prevents an attacker from bypassing per-IP limits (and all users sharing one proxy IP).

Fail-open versus fail-closed trade-offs:
- Security controls (login lockouts, per-IP rate limits, axes): fail closed. If the IP cannot be determined, a fail-open path would let anyone evade lockout by triggering the error, or collapse all clients into one bucket, which then lets one attacker lock out everyone. This matches the decision in `answers.md`. Make the refusal message actionable for operators (log the cause) and generic for users ("Something went wrong on our side. Please try again later or contact support").
- Record-keeping (consent): fail open with a null IP. The IP is supplementary evidence, not the consent itself.
- Trade-offs of recording consent without an IP:
  - GDPR: IP is personal data, so data minimisation (Art. 5(1)(c)) favours collecting it only when needed. GDPR Art. 7(1) requires the controller to be able to demonstrate consent. That needs who, when, what text or version, and how. The IP is not mandatory. A record with user ID, timestamp, policy version, and method (form and URL) is generally accepted as proof. The IP and user agent add corroboration if a person disputes that they consented.
  - A null IP weakens non-repudiation slightly (it can't help show the consenting device or location). Mitigate with other evidence: authenticated user, timestamp, consent text version, user agent, and the email verification event.
  - Store the absence explicitly: a nullable `ip_address` field plus, ideally, no fabricated value such as `0.0.0.0` or the proxy IP. A proxy IP recorded as the client's is misleading evidence, and worse than null.
  - Make the field nullable via a migration, and have reporting and export code tolerate null.
  - Never fall back to raw `X-Forwarded-For` for consent, since it is attacker-controlled and would store forged evidence.
  - Make the fallback visible to administrators (a log line or counter) so a misconfigured proxy is still noticed even though consent keeps working.
- Design pattern: split IP retrieval into a strict function (raises, used by lockouts) and a lenient wrapper (returns `None`, used by consent). Keep one implementation of the parsing so the logic is not repeated.

Sources:
- https://docs.allauth.org/en/latest/common/rate_limits.html
- https://github.com/pennersr/django-allauth/blob/main/allauth/core/internal/httpkit.py
- https://gdpr-info.eu/art-7-gdpr/
- https://gdpr-info.eu/art-5-gdpr/
- https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/consent/how-should-we-obtain-record-and-manage-consent/
- https://django-axes.readthedocs.io/en/latest/4_configuration.html (axes uses its own client IP handling)

## Summary of recommendations

1. One custom `CSRF_FAILURE_VIEW(request, reason="")` mapping reason constants to three user-facing categories (cookie missing, stale or missing token, other), never echoing `reason`.
2. HTMX requests get an inline fragment (swapped despite 403, via `HX-Retarget`/`HX-Reswap` or `responseHandling`) that leaves the form and typed text in place. Plain posts get a full error page.
3. Keep default `CSRF_COOKIE_AGE` and cookie-based CSRF, and `SameSite=Lax`. Stale tokens come from login rotation, so message them well. Optionally read the cookie in `htmx:configRequest`.
4. Expired confirmation links: show an explanation and a POST-only resend button with an enumeration-safe response, backed by allauth's `confirm_email` rate limit and a friendly 429 page.
5. IP: strict function for axes and lockouts (refuse), lenient wrapper for consent (null IP, nullable field, never a fake or proxy value), with an admin-visible signal.

Verify before building: allauth failure behaviour of `get_client_ip` and the expired-key recovery approach (sections 5 and 6) against the installed allauth version. These rest on the library source, which this research read only through documentation summaries.

status: ok
