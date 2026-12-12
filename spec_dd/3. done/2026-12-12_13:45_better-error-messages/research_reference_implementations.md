# Research: reference implementations for better 403 messages

Scope: how others handle (1) a reason-aware `CSRF_FAILURE_VIEW`, (2) CSRF failures on HTMX requests, (3) expired allauth email confirmation links, (4) client IP resolution behind proxies with a fallback. Decisions already made are in `answers.md`; this note supplies code shapes only.

Honesty note: web fetches of Wagtail, Sentry, Saleor, Open edX, Canvas and Moodle source were not possible in this session (no search hit or a 404). I found no verified open-source project that branches its CSRF failure view on the reason beyond Django's own default. Zulip's `zerver/views/errors.py` has no CSRF handling. Do not cite those projects as precedent. Django's own `django/views/csrf.py` is the reference implementation, and it is what the code below copies.

## 1. Reason-aware `CSRF_FAILURE_VIEW`

### What Django gives you

- Setting: `CSRF_FAILURE_VIEW = "dotted.path.csrf_failure"`. Signature `def csrf_failure(request, reason="")`, returns an `HttpResponseForbidden`. `reason` is a developer string, not user copy. https://docs.djangoproject.com/en/5.2/ref/settings/#csrf-failure-view
- The middleware calls the view from `_reject`, which also logs to the `django.security.csrf` logger. Source: https://docs.djangoproject.com/en/5.0/_modules/django/middleware/csrf/
- Constants importable from `django.middleware.csrf` (verified in Django main source, https://raw.githubusercontent.com/django/django/main/django/middleware/csrf.py):
  - `REASON_NO_CSRF_COOKIE` = "CSRF cookie not set."  (cookies blocked, or cookie expired/cleared)
  - `REASON_CSRF_TOKEN_MISSING` = "CSRF token missing."  (form lacks the token or the HTMX header)
  - `REASON_BAD_ORIGIN`, `REASON_NO_REFERER`, `REASON_BAD_REFERER`, `REASON_MALFORMED_REFERER`, `REASON_INSECURE_REFERER`  (origin/referer problems, usually a proxy or `CSRF_TRUSTED_ORIGINS` misconfig)
  - Token-format failures: the reason is a formatted string ("CSRF token from POST has invalid characters." or "... incorrect length."). A mismatched or stale token gives "CSRF token from POST incorrect."  These are formatted strings, so compare with `reason.startswith("CSRF token")` or fall through to a default branch. Do not use `==`.
- Django's built-in `django/views/csrf.py` is the pattern to copy: it compares `reason == REASON_NO_CSRF_COOKIE` and passes `no_cookie` into the `403_csrf.html` template context, which then shows the "enable cookies" paragraph. It also accepts `template_name="403_csrf.html"`. Source copy: https://sources.debian.org/data/main/p/python-django/3:4.2.28-1/django/views/csrf.py (the fetch failed; the search result lists it).

### Code shape

```python
# freedom_ls/base/views/csrf.py
from django.http import HttpRequest, HttpResponse
from django.middleware.csrf import REASON_NO_CSRF_COOKIE
from django.shortcuts import render

def csrf_failure(request: HttpRequest, reason: str = "") -> HttpResponse:
    no_cookie = reason == REASON_NO_CSRF_COOKIE
    context = {"no_cookie": no_cookie}
    if request.headers.get("HX-Request") == "true":
        # Partial: an inline message the HTMX handler swaps in (see section 2)
        response = render(request, "base/partials/csrf_failure_inline.html", context, status=403)
        response["HX-Retarget"] = "#form-error"   # or the form's own error slot
        response["HX-Reswap"] = "innerHTML"
        return response
    return render(request, "base/403_csrf.html", context, status=403)
```

Notes:
- Branch on `no_cookie` only (matches the `answers.md` decision). Everything else is the "page expired, refresh" message.
- A normal `render(..., status=403)` is fine; the response does not need to be `HttpResponseForbidden`.
- Keep `reason` out of the user-visible copy; log it (Django already logs it).
- The cookie-blocker copy should say to allow cookies for this site (or turn off "block all cookies"), then reload. A cookie that is missing on a first-ever POST also means the CSRF cookie never reached the browser, so the same copy covers it.

## 2. CSRF failures on HTMX requests

### The core problem

htmx does not swap non-2xx responses by default. A 403 fires `htmx:responseError` and the body is discarded, so the user sees nothing. Two documented fixes, which can be combined.

Events (https://htmx.org/events/):
- `htmx:beforeSwap`: `detail.shouldSwap` defaults to false for non-200; set it true (and `detail.isError = false`) to swap the 403 body. `detail.target` can be reassigned.
- `htmx:responseError`: fires for HTTP error responses with `detail.xhr`, `detail.elt`, `detail.target`.
- `htmx:sendError`: network failure, no HTTP response at all (a different case; worth a generic "connection lost" message).

### Server-driven (preferred, fits the answered "inline message, keep typed values visible")

django-htmx: `request.htmx` plus response helpers `retarget`, `reswap`, `trigger_client_event`, `HttpResponseClientRedirect`, `push_url`. https://django-htmx.readthedocs.io/en/latest/http.html and https://django-htmx.readthedocs.io/en/latest/middleware.html (verified via raw docs). Caveat: `request.htmx` is set by `HtmxMiddleware`, and the CSRF failure view runs from `CsrfViewMiddleware.process_view`, so `request.htmx` exists only if `HtmxMiddleware` runs before it in `MIDDLEWARE`. Safer: read `request.headers.get("HX-Request")` directly in the failure view, as in the code shape above.

A server response of 403 still needs the client to swap it. Add one small global handler:

```js
// htmx 2: swap 403 CSRF bodies into the HX-Retarget target instead of dropping them
document.body.addEventListener("htmx:beforeSwap", (event) => {
  const { xhr } = event.detail;
  if (xhr.status === 403 && xhr.getResponseHeader("HX-Retarget")) {
    event.detail.shouldSwap = true;
    event.detail.isError = false;
  }
});
```

htmx 2 honours `HX-Retarget` and `HX-Reswap` response headers on the swap. Because the swap target is the error slot (not the form), the form's inputs stay in the DOM with the user's typed values, which satisfies "keep what they typed visible".

### Client-only fallback

```js
document.body.addEventListener("htmx:responseError", (event) => {
  if (event.detail.xhr.status === 403) {
    const slot = event.detail.elt.closest("form")?.querySelector("[data-form-error]");
    if (slot) slot.textContent = "Your session expired. Refresh the page to continue. Copy what you typed first.";
  }
});
```

Use this only if the server cannot send a partial (for example a 403 from a proxy, not Django). It cannot distinguish the cookie case.

### Existing convention

`CLAUDE.md` says HTMX validation errors return 422 (htmx 2 does not swap 4xx by default, so the project already needs a swap rule for 422). The 403 handler above should extend that existing global handler rather than add a second one. Check `claude_plugins/fls-dev/resources/templates_and_cotton.md` for where it lives.

### CSRF token delivery on HTMX

CSRF header is set globally via `<body hx-headers='{"X-CSRFToken": "{{ csrf_token }}"}'>` (project convention; matches https://docs.djangoproject.com/en/5.2/howto/csrf/). That `{{ csrf_token }}` is baked in at page render. A page left open past `CSRF_COOKIE_AGE` or after login/logout rotation (`rotate_token`) sends a stale header, giving "CSRF token from POST incorrect" (or a header mismatch). That is the "refresh" case in the idea.

## 3. allauth expired or invalid email confirmation key

Verified in the installed allauth: `.venv/lib/python3.13/site-packages/allauth/templates/account/email_confirm.html`.

- When `confirmation` is falsy the template shows: "This email confirmation link expired or is invalid. Please issue a new email confirmation request" linking to `{% url 'account_email' %}` (the manage-email page). There is no one-click resend and no automatic send. The user must be logged in to reach `account_email` and press "Re-send Verification". An unauthenticated learner who clicks an old link gets sent to login first. This is the gap in the idea.
- A valid link shows a confirm form when `ACCOUNT_CONFIRM_EMAIL_ON_GET = False` (POST with CSRF, which is also a CSRF-failure surface), or confirms directly on GET when `True`. Docs: https://docs.allauth.org/en/latest/account/views.html
- allauth documents `ConfirmEmailView` at `allauth.account.views.ConfirmEmailView` (same docs page). Its source could not be fetched here; read it in the installed package before subclassing.
- Real-world pattern seen in a wrapper (jwt-allauth, https://jwt-allauth.readthedocs.io/en/latest/_modules/jwt_allauth/registration/email_verification/views.html): subclass `ConfirmEmailView`, catch `Http404` / invalid key, check whether the address is already verified, and show different copy for "already verified" versus "expired".

### Code shape (matches the answered "show a Send me a new link button")

Override the template in the project (`templates/account/email_confirm.html`) rather than the view, so nothing is sent on GET:

```django
{% if confirmation %}
  ... allauth default confirm form ...
{% else %}
  <p>This confirmation link has expired or was already used.</p>
  <form method="post" action="{% url 'resend_verification' %}">
    {% csrf_token %}
    <input type="email" name="email" required>   {# the link carries no identity once the key is invalid #}
    <button type="submit">Send me a new link</button>
  </form>
{% endif %}
```

Resend view: POST only, look up `EmailAddress` by email, and if `verified` is false call `send_email_confirmation(request, user)` (`allauth.account.utils`; or `email_address.send_confirmation(request)`). Always respond with the same text ("If that address is registered and unconfirmed, we have sent a link") to avoid account enumeration, and rate-limit via allauth's `ACCOUNT_RATE_LIMITS` (`confirm_email` key) or axes. Because allauth's key is an HMAC (or DB-stored) value, an expired key does not reveal the address, so asking for the address on the page is the standard shape. If the user is authenticated, allauth's own `account_email` page already offers resend, so link there directly.

## 4. Client IP behind proxies, with a fallback

### allauth

- Since allauth 65.14.2 `X-Forwarded-For` is ignored by default. Settings, verified in the installed package (`allauth/app_settings.py`):
  - `ALLAUTH_TRUSTED_PROXY_COUNT` (default 0): number of proxies under your control; `X-Forwarded-For` is only read when above 0.
  - `ALLAUTH_TRUSTED_CLIENT_IP_HEADER` (default None): single header set by a trusted proxy, e.g. `"CF-Connecting-IP"` or `"X-Real-IP"`.
- When no trusted IP can be found, the adapter's `get_client_ip` raises `PermissionDenied`, which is a bare 403. This matches the failure in the idea. Evidence: Django forum thread https://forum.djangoproject.com/t/getting-django-allauth-and-django-axes-to-cooperate/45641 (traceback ends with "Unable to determine client IP address" from the adapter) and the upgrade guide mirror https://www.mintlify.com/pennersr/django-allauth/migration/upgrade-guide (the page returned 410 when re-fetched, so treat the details as secondary).
- Fallback precedent: a project adapter (https://sathi.readthedocs.io/en/latest/_modules/chaviprom/adapter.html) calls the parent first and falls back to `REMOTE_ADDR` only when the parent returns nothing. That fallback is unsafe for lockouts behind a proxy (`REMOTE_ADDR` becomes the proxy for everyone), which is why the answered decision keeps axes strict.

### Code shape (consent-only fallback, as answered)

```python
# in the code that records signup consent
from django.core.exceptions import PermissionDenied

def get_client_ip_or_none(request: HttpRequest) -> str | None:
    try:
        return get_client_ip(request)   # FLS's existing strict helper
    except PermissionDenied:
        return None
```

The consent model's IP field must be nullable (`GenericIPAddressField(null=True, blank=True)`). Catch only `PermissionDenied`, not a bare `Exception`, per project conventions. Leave the axes path calling the strict function so a missing header still blocks login.

### django-axes

- `AXES_CLIENT_IP_CALLABLE`, `AXES_IPWARE_PROXY_COUNT` (default None), `AXES_IPWARE_META_PRECEDENCE_ORDER`. Axes uses django-ipware only if installed (`pip install django-axes[ipware]`) and no callable is configured. https://django-axes.readthedocs.io/en/latest/4_configuration.html and https://django-axes.readthedocs.io/en/latest/2_installation.html
- Doc warning: trusting a forwarded header with no real proxy in front lets the client spoof the IP. This is the reason to fail closed for lockouts.
- Minimal custom callable shown in the docs: `def get_client_ip(request): return request.META.get("REMOTE_ADDR")`.

### django-ipware

https://github.com/un33k/django-ipware (README verified):

```python
from ipware import get_client_ip
ip, is_routable = get_client_ip(
    request,
    proxy_count=1,                         # exactly N proxies (strict) or at least N with strict=False
    proxy_trusted_ips=["10.0.0.0/8"],      # list, not str (a bare string raises ValueError)
    request_header_order=["HTTP_X_FORWARDED_FOR", "REMOTE_ADDR"],
)
# ip is None (and is_routable False) when nothing validates; it does not raise.
```

Ipware returns `None` rather than raising, and with proxy settings the first present header decides, so lower headers are not tried. That "None, not 403" return is the shape the consent path wants; the allauth adapter's raise is the shape the lockout path wants.

## Summary of fit with the answers

| Answer | Reference shape |
|---|---|
| CSRF on HTMX: inline message, keep input | Failure view returns partial with `HX-Retarget`/`HX-Reswap`; one global `htmx:beforeSwap` rule lets a 403 with `HX-Retarget` swap |
| CSRF on plain post: friendly page | Copy Django's `403_csrf.html` + `no_cookie` context |
| Cookie detection only on failure | `reason == REASON_NO_CSRF_COOKIE` |
| Expired email link: button | Override `account/email_confirm.html` invalid branch; POST-only resend view; uniform response; rate limit |
| IP fallback for consent only | Catch `PermissionDenied` at the consent call site; nullable field; axes untouched |

## Sources

- https://docs.djangoproject.com/en/5.2/ref/settings/#csrf-failure-view
- https://raw.githubusercontent.com/django/django/main/django/middleware/csrf.py
- https://docs.djangoproject.com/en/5.0/_modules/django/middleware/csrf/
- https://sources.debian.org/data/main/p/python-django/3:4.2.28-1/django/views/csrf.py
- https://htmx.org/events/
- https://django-htmx.readthedocs.io/en/latest/http.html
- https://django-htmx.readthedocs.io/en/latest/middleware.html
- https://docs.allauth.org/en/latest/account/views.html
- https://jwt-allauth.readthedocs.io/en/latest/_modules/jwt_allauth/registration/email_verification/views.html
- https://forum.djangoproject.com/t/getting-django-allauth-and-django-axes-to-cooperate/45641
- https://www.mintlify.com/pennersr/django-allauth/migration/upgrade-guide
- https://sathi.readthedocs.io/en/latest/_modules/chaviprom/adapter.html
- https://django-axes.readthedocs.io/en/latest/4_configuration.html
- https://django-axes.readthedocs.io/en/latest/2_installation.html
- https://github.com/un33k/django-ipware
- Local: `.venv/lib/python3.13/site-packages/allauth/templates/account/email_confirm.html`, `.venv/lib/python3.13/site-packages/allauth/app_settings.py`

status: ok
