# Research: codebase (better-error-messages)

Paths are relative to the worktree root. Read-only research; nothing changed.

## Summary

Three of the four causes are partly handled already:

- A CSRF failure page exists. `403_csrf.html` says "The form was not sent" and offers a reload and a sign-in-again action. It does not yet tell a cookie-blocking cause from an expired token, and it does nothing useful for HTMX requests.
- An expired verification link is not a 403 today. It is a 200 page from allauth that says "expired or is invalid" and links to a login-only page.
- The IP failure is a real 403 raised from `get_client_ip`.

## 1. CSRF failures

### Current behaviour

- No `CSRF_FAILURE_VIEW` is set anywhere in `config/`. Django's default `django.views.csrf.csrf_failure` runs.
- That view renders the template named `CSRF_FAILURE_TEMPLATE_NAME = "403_csrf.html"`, which FLS overrides at `freedom_ls/base/templates/403_csrf.html`.
- The default view puts `reason`, `no_referer` and `no_cookie` in the template context. `no_cookie` is `reason == REASON_NO_CSRF_COOKIE` ("CSRF cookie not set."). Source: `.venv/lib/python3.13/site-packages/django/views/csrf.py`, with the reason constants in `django/middleware/csrf.py`.
- So the answer "cookie blocking is detected only from Django's CSRF failure reason" needs no new view. `{% if no_cookie %}` in `403_csrf.html` is enough, and the template can show cookie-specific instructions.
- Other reasons: "CSRF token missing", "CSRF token from POST incorrect" (these are the expired or rotated token cases), bad origin and bad referer. Bad origin needs `CSRF_TRUSTED_ORIGINS`, which `config/settings_prod.py:18` sets.
- If the work wants control of the HTTP response for HTMX, it needs a custom `CSRF_FAILURE_VIEW`. The default view cannot branch on `HX-Request`.
- `403_csrf.html` extends `_error_base.html`, which extends `_base.html` and blanks the footer. It uses `<c-error-page status="403" status_label="Verification failed" level="warning" icon="deadline" heading="The form was not sent">`.
  - Current copy: "usually happens when a form has been open for a long time, or when your browser is blocking cookies". Both causes are named, so a cookie-specific branch would replace or split this paragraph.
  - Primary action: a "Reload the form" button, `href="{{ request.get_full_path }}"`. It is always a GET, so it only suits a form whose URL accepts a GET.
  - Secondary action: "Sign in again" via `account_logout?next=account_login`.
- The component is `freedom_ls/base/templates/cotton/error-page.html`. Its comment says retry links must be a plain `href=""` anchor. The slot paragraphs are styled by the wrapper (`[&_p]:`), not by classes on each `<p>`.

### Settings

- `CsrfViewMiddleware` sits before `AuthenticationMiddleware`, `HtmxMessagesMiddleware` and `CurrentSiteMiddleware` (`config/settings_base.py:178-197`).
- There is no `CSRF_COOKIE_AGE` override, so the default is one year. There is no `CSRF_USE_SESSIONS`.
- `config/settings_prod.py` sets:
  - `CSRF_COOKIE_SECURE`, `CSRF_COOKIE_HTTPONLY` and `CSRF_COOKIE_SAMESITE=Lax` (lines 40-42)
  - `SESSION_COOKIE_AGE = 1209600` (line 51)
- "Expired" CSRF therefore mostly means a rotated token under an open tab, or a session or cookie that changed. It does not mean a timed expiry. The copy should say "out of date", not "expired after N minutes".
- `CSRF_COOKIE_HTTPONLY=True` in prod means JS cannot read the cookie. The HTMX token comes from `hx-headers='{"X-CSRFToken": "{{ csrf_token }}"}'` on `<body>` (`freedom_ls/base/templates/_base.html:128`), which is baked in at page load. A long-open page keeps a stale header token. This is the main HTMX failure path.

### HTMX handling today

`freedom_ls/base/static/base/js/alpine-components.js:17-36` is a document-level `htmx:beforeSwap` listener:

- It swaps 422 responses.
- It swaps 403 or 404 bodies containing `data-htmx-swap-error`.
- It swaps any 4xx or 5xx body containing `hx-swap-oob="beforeend:#toast-region-`.
- Anything else is not swapped. An unmarked 403 full page is never swapped.

The file's comment says "the panel framework's script reloads the page, and a page with a form the user may be filling in leaves it alone". I found no `responseError` or `beforeSwap` in `.venv/.../panel_framework` Python or JS (a grep of panel_framework found nothing). The reload behaviour may live in a template or in the pinned package, so check it before relying on it.

Other facts:

- Today a CSRF 403 on an HTMX POST is silent on non-panel pages, because the 403_csrf full page is not swapped.
- `freedom_ls/comms/static/comms/js/alpine-components.js:63-64` listens for `htmx:responseError` and `htmx:sendError` for its own panel (`onFailure`). It is the only existing error listener, and it is a pattern to copy.
- Toasts: `freedom_ls/base/middleware.py` `HtmxMessagesMiddleware` appends `partials/messages.html` as OOB toasts to HTML responses of HTMX requests. It skips 3xx, `HX-Redirect`, non-HTML and streaming. It does not skip 4xx.
  - `partials/messages.html` and `partials/_toast.html` define the regions `#toast-region-polite` and `#toast-region-assertive`.
  - Django `messages.error` plus the beforeSwap OOB rule already surfaces a toast on a 4xx.
  - The answers want an inline message that keeps the form, so a custom `CSRF_FAILURE_VIEW` could return a small fragment marked `data-htmx-swap-error` (the existing 403 swap hook) with `HX-Reswap`/`HX-Retarget` headers. The alternative is a toast.
  - A 403 swapped into the form target would replace the typed values unless the response retargets to a message slot.
- An htmx request is detectable server-side by `request.headers.get("HX-Request")`. `redirect_to_auth` in `freedom_ls/accounts/utils.py:162` already does this.

### Tests that pin the current CSRF page

All in `freedom_ls/base/tests/invariants/test_error_pages.py`:

- `test_csrf_failure_renders_the_error_page` (line 130) asserts "The form was not sent" and no "CSRF verification failed" in the body.
- `test_403_csrf_action_signs_out_before_reaching_login` (line 208) asserts the logout-then-login `href`.
- `test_403_csrf_reload_action_points_at_the_form_that_failed` (line 234).
- A parametrised set keyed `"403_csrf"` (around lines 351-460) covers: noindex, route-forward actions (`"Reload the form", "Sign in again"` at line 409), no leaked internal detail, no countdown figure, and the rendering helper `_render_403_csrf_page`.
- Also `freedom_ls/base/tests/components/test_footer_bar.py:27` and `test_head_metadata.py:114` list `403_csrf.html`.
- Also `freedom_ls/base/tests/invariants/test_app_templates_use_app_components.py` and `test_profile_picture_fallback.py` scan the template.
- Changing the button labels or the copy means updating these. They also set conventions the new page must meet: it must carry noindex, offer a route forward, show no countdown or rate figure, and leak no internal detail. A raw `reason` string must not be printed.
- `freedom_ls/base/tests/error_pages_urls.py` has a test URLconf that raises `PermissionDenied`, used for the 403 page.

## 2. Plain 403 page (`403.html`)

`freedom_ls/base/templates/403.html` is the generic "You do not have access to this page" page. It says the account lacks permission and offers "Browse courses" and "Sign in as a different account".

- Every `PermissionDenied` lands here, including the IP-header failure from `get_client_ip`. The page tells a learner their account lacks permission, which is wrong for an IP or proxy fault.
- A distinct message needs either a different exception (for example a custom 403 subclass the handler can distinguish) or no refusal at all, which is the answers' choice for consent records. The Django 403 handler does not pass the exception message to the template by default. `handler403` receives `exception`, so the template context only carries it if FLS passes it.
- Keep leak rules in mind: `get_client_ip` deliberately never puts the rejected header value in its message, and the invariant tests check that no page leaks internals.

## 3. IP capture

### `freedom_ls/accounts/utils.py` `get_client_ip(request) -> str`

- Behaviour: when `config.TRUSTED_PROXY_IP_HEADER` is set, the header value must be a single valid IP. Otherwise `PermissionDenied` is raised with a message naming only the header. With no header configured it returns `REMOTE_ADDR`, or `""`.
- The docstring says it is "the only sanctioned way to derive a client IP for LegalConsent records, django-axes lockouts and similar evidence trails". The 403 is deliberate and documented as a security stance (fail closed so a misconfigured edge is not credited with a shared fallback address).
- Spec conflict: the new behaviour (consent records carry on) contradicts the docstring's rationale "refused rather than credited with a fallback". Per the answers, consent records store `ip_address=None`, not a fallback IP, so the principle holds. The docstring and the behaviour description need updating.

### Callers (non-test)

- `freedom_ls/accounts/forms.py:349-366` `SiteAwareSignupForm.custom_signup`: the consent path. It calls `get_client_ip(request)` before the transaction, then stores `ip_address=ip or None`. The model field is nullable (`LegalConsent.ip_address`; `claude_plugins/fls-dev/skills/registration/SKILL.md:120` says "Nullable"). So a null IP is already valid data.
  - Note the call sits at the top of `custom_signup`, after the user is created by allauth. A raise there is a 403 after the account row exists. The comment mentions a transaction for the consents only.
  - The call is made even when no consent is accepted. "Only capture IP when needed" fits: move the call inside the `accepted_legal_docs` branch, so a signup with no consents never needs the IP.
- `freedom_ls/accounts/forms.py:191-204` `_log_honeypot_trip`: also calls `get_client_ip`. It runs only when the honeypot trips. A raise here turns a bot-trap into a 403 instead of the friendly form error. This is a caller the answers do not mention. It needs a decision: probably tolerate a missing IP (log "unknown"), since it is only a log line. Flag to the spec author.
- django-axes: `config/settings_base.py:384` `AXES_CLIENT_IP_CALLABLE = "freedom_ls.accounts.utils.get_client_ip"`. Axes must keep raising per the answers.
  - So the code needs either two functions (a strict one for axes, a tolerant one for consent) or a parameter or flag. `freedom_ls/accounts/tests/test_utils.py:131` `test_axes_client_ip_callable_imports_to_get_client_ip` asserts `import_string(settings.AXES_CLIENT_IP_CALLABLE) is get_client_ip`. If the strict function is renamed or wrapped, this test and the settings string must be updated together.
  - Keeping `get_client_ip` strict and adding a new tolerant helper (for example `get_client_ip_or_none`) leaves the axes setting and these tests untouched.
- allauth's own rate limiting has a separate IP reader, configured by `ALLAUTH_TRUSTED_CLIENT_IP_HEADER`, which `config/settings_prod.py:135` sets equal to `TRUSTED_PROXY_IP_HEADER`. A missing header can also raise a 403 from inside allauth (login and signup rate limits), which `get_client_ip` changes cannot fix. I did not find `PermissionDenied` in `allauth/core/internal/httpkit.py`. I did not trace the allauth path. Check `allauth/core/ratelimit.py` before assuming consent is the only signup-time IP 403.
  - `docs/deployment-security-checklist.md:163` says naming a header the edge does not send "answers 403 to every login, and no check can detect that".
  - So a signup under a misconfigured edge may still 403 at allauth even once consent is tolerant. The spec should decide whether that is in scope. The user's answers cover only the consent path.
- `freedom_ls/deployment/settings_defaults.py`, `freedom_ls/deployment/checks.py`, and the `freedom_ls_deployment.E006` check (documented in `docs/deployment-security-checklist.md:242`) already catch some misconfiguration. `freedom_ls/accounts/checks.py` E003 (line 127) flags `HTTP_`-prefixed header names.
- Other IP users (`referral_tracking`, `course_applications`, `form_engine`) did not appear in my search for `get_client_ip` or `REMOTE_ADDR`, so they use other means or none.

### Tests to extend

- `freedom_ls/accounts/tests/test_utils.py` lines 30-114: the `get_client_ip` cases, including the three that expect `PermissionDenied` and the one asserting the message does not disclose the value.
- `freedom_ls/accounts/tests/test_forms.py:180` and `:327`: they exercise consent recording with `TRUSTED_PROXY_IP_HEADER = None` and `REMOTE_ADDR`. There is no test of consent recording under a missing header, so add one.
- `freedom_ls/accounts/tests/test_views.py:415-472`: the axes lockout tests. They should stay green.

### Docs that state the old behaviour

- `claude_plugins/fls-dev/skills/registration/SKILL.md:50`, `:120` and `:215` ("use `get_client_ip(request)` ... so trusted-proxy logic is exercised consistently").
- `docs/product/signup-attribution.md:56`, `docs/product/security-and-data-handling.md:70`, `docs/product/configuration-and-extension.md:161`.
- `docs/deployment-security-checklist.md:163`.

## 4. Email verification token

### Config

- `config/settings_base.py:457` `ACCOUNT_EMAIL_VERIFICATION = "mandatory"`, `:458` `ACCOUNT_LOGIN_ON_EMAIL_CONFIRMATION = True`, `:461` `ACCOUNT_ADAPTER = "freedom_ls.accounts.allauth_account_adapter.AccountAdapter"`.
- There is no `ACCOUNT_EMAIL_CONFIRMATION_HMAC` override, so allauth's HMAC default holds (a signed, time-limited key; allauth's default expiry is 3 days) and there is no `CONFIRM_EMAIL_ON_GET` override. The confirm page asks for a POST confirm button.
- `freedom_ls/accounts/allauth_account_adapter.py` `AccountAdapter` overrides `send_mail`, `format_email_subject`, `save_user`, `send_notification_mail` and `is_open_for_signup`. It has no hook for confirmation views.

### What happens today on an expired or invalid key

- `allauth.account.views.ConfirmEmailView` (`.venv/lib/python3.13/site-packages/allauth/account/views.py:201`):
  - `get_object()` uses `model.from_key(key)`. If the key is not valid or is expired, it raises `Http404`.
  - `get()` catches that, sets `self.object = None`, and renders `account/email_confirm.html` with `confirmation=None`. This is a 200 response (or 400 for ajax).
- The allauth template `.venv/lib/python3.13/site-packages/allauth/templates/account/email_confirm.html`, rendered with `confirmation=None`, shows:
  - "This email confirmation link expired or is invalid. Please issue a new email confirmation request" linking to `account_email` (the email management page).
- FLS has no override of `account/email_confirm.html` (a glob under `freedom_ls/**/templates` found none). FLS overrides only `account/verified_email_required.html` and `account/logout.html` in `freedom_ls/accounts/templates/account/`, plus the email message templates.
- Finding: an expired link is not a 403 in this flow. The 403 the user reports for expired tokens may come from somewhere else, so the spec should find that path before building the page:
  - The confirm page's POST (`post()` calls `get_object()`, which raises `Http404`, not 403) is also not a 403.
  - A candidate is the confirm form's own CSRF failure when the person opens the link in a different browser or profile. Another is `LogoutFunctionalityMixin`, which logs out another signed-in user.
  - The idea text may simply describe the allauth page loosely. Treat it as the wording to improve, not proof of a 403.
- The current invalid-key page links to `account_email`, which is `login_required` and rate-limited (`manage_email`). A person who is signed out gets a login redirect, not a resend. And `RegistrationCompletionMiddleware` has `account_email`, `account_confirm_email` and `account_email_verification_sent` on its allow list (`freedom_ls/accounts/middleware.py:42-44`).
- There is no public resend view. A resend exists only for a signed-in user, through:
  - the `resend_email_verification` row action in `freedom_ls/accounts/panels/personal_details/actions.py` and `panels.py`, rendered by `freedom_ls/accounts/templates/accounts/panels/email_addresses.html:28` (hx-post), tested in `freedom_ls/accounts/tests/panels/personal_details/test_actions.py`
  - allauth's own `EmailView` "send verification" action
- allauth sends a fresh confirmation on a login attempt by an unverified user under "mandatory" (the `verified_email_required` flow), so an unverified person who signs in is already offered the "we have sent an email" page.
- Constraint for the answers' "Send me a new link" button: the expired key identifies nobody in a usable way.
  - Check whether `EmailConfirmationHMAC.from_key` can still recover the email address from an expired signature (it unsigns with a max age and returns None on `SignatureExpired`). The spec may need to unsign without `max_age` itself to find the `EmailAddress`.
  - The alternative is a form that asks for the email address, which must not reveal whether an account exists. That is an enumeration concern.
  - Whichever is chosen, the resend must be a POST (the answers say nothing is sent until the person asks), rate-limited, and must carry its own CSRF token. A rate limit through allauth's `ACCOUNT_RATE_LIMITS` would also hit the IP reader noted above.
- Reuse candidates: allauth's `flows.email_verification.send_verification_email_to_address` / `EmailAddress.send_confirmation`, and `AccountAdapter.send_mail`, which already adds site branding. Existing resend precedent: `freedom_ls/accounts/account_setup.py:122` `resend_account_setup_email` (resend window pattern, which blocks repeat sends) and `freedom_ls/educator_interface/panels/learner/actions.py` (educator "resend setup email").
- Related: `freedom_ls/course_applications/` has "claim link" pages (`templates/course_applications/claim.html`, `partials/claim_link_notice.html`, and `claims.py`) that handle expired claim links. Check them for a copyable pattern.
- Page styling: an override of `account/email_confirm.html` would extend allauth's `base_entrance.html`. FLS provides no override of `base_entrance`/`base_manage` in app templates (the glob found none), so check where those come from. `verified_email_required.html` wraps text in `<c-panel-card>`, an existing pattern.
- `freedom_ls/accounts/tests/test_allauth_pages.py` covers FLS's allauth page renders and is the place to add the new page's tests.

## 5. What the work touches, reuses, conflicts with

Touches:

- `freedom_ls/base/templates/403_csrf.html` (copy, `no_cookie` branch)
- a possible new `CSRF_FAILURE_VIEW` in `config/settings_base.py`
- `freedom_ls/base/static/base/js/alpine-components.js` (beforeSwap) or a new `htmx:responseError` listener
- `freedom_ls/accounts/utils.py`, `freedom_ls/accounts/forms.py`
- a new or overridden `account/email_confirm.html` plus a resend view and URL (`freedom_ls/accounts/urls.py`, which needs `app_name`)

Reuses:

- `c-error-page`, `c-button`, `c-panel-card`
- the HTMX swap marker `data-htmx-swap-error`
- `HtmxMessagesMiddleware` toasts
- the `HX-Request` check pattern
- allauth's confirmation send flow
- Django's `no_cookie` and `reason` context

Conflicts and risks:

1. The invariant tests listed in section 1 pin the 403_csrf labels, route-forward actions and no-leak rules.
2. `get_client_ip`'s strict-by-design docstring and test, plus the axes setting that points at it by dotted path (`test_axes_client_ip_callable_imports_to_get_client_ip`).
3. `_log_honeypot_trip` also calls `get_client_ip`. This is not covered by the answers.
4. allauth's own client-IP reader may still 403 on signup and login rate limits, outside FLS's control (unverified, see section 3).
5. The expired-verification case is a 200 page today, not a 403.
6. `403_csrf.html`'s reload button is a GET to the failing URL. It is wrong for POST-only endpoints (the `error-page.html` comment warns about this) and loses typed input. HTMX failures need the inline message, since the page is kept.
7. No i18n or logging conventions were checked. Project rules say not to add logging unless asked, so a missing-IP condition should not log.

status: ok
