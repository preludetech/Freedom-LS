---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/base/templates/403_csrf.html
  - freedom_ls/accounts/templates/account/email_confirm.html
  - freedom_ls/base/templates/403_client_ip.html
  - freedom_ls/base/templates/partials/csrf_failure_callout.html
  - freedom_ls/base/templates/_base.html
requires_settings_change: true
changed_settings:
  - CSRF_FAILURE_VIEW  # optional: only for a project that keeps its own settings instead of inheriting config/settings_base.py
  - handler403  # optional: root URLconf, only for a project with its own urls.py
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: better-error-messages

## Breaking changes

- `403_csrf.html` is now rendered by `freedom_ls.base.views.csrf_failure`, not by Django's default CSRF view. Its context holds `category` (`"stale_token"`, `"cookie_missing"` or `"origin"`) and no longer holds Django's `no_cookie`, `no_referer` or `reason`. A project that overrides `403_csrf.html` and reads those old variables must switch to `category`.
- A missing trusted client IP header (`TRUSTED_PROXY_IP_HEADER` set but absent from the request) no longer blocks form declarations, referral visits or course applications: the code that records their IP now uses `freedom_ls.accounts.utils.get_client_ip_or_none` and stores a null IP. Login, signup and password reset are still refused, now by raising `freedom_ls.base.exceptions.ClientIPUnavailable`. Signup is refused in `SiteAwareSignupForm.clean`, before the account or its consents are written, whatever allauth's rate limits are; a project with its own signup form should subclass it or make the same `get_client_ip` call. `handler403` renders the exception as `403_client_ip.html` instead of the generic `403.html`. `freedom_ls.accounts.allauth_account_adapter.AccountAdapter` overrides `get_client_ip` for this, so a project with its own allauth adapter should subclass it or copy the override.

## Manual steps

- A project that inherits FLS's `config/settings_base.py` and `config/urls.py` needs nothing here. A project with its own settings adds `CSRF_FAILURE_VIEW = "freedom_ls.base.views.csrf_failure"`, and one with its own root URLconf adds `handler403 = "freedom_ls.base.views.permission_denied"`. Without them, HTMX forms keep the old behaviour and the client IP page never shows.
- If you override `403_csrf.html` or `account/email_confirm.html`, merge in the new versions. `email_confirm.html` gains the expired, already-verified and broken-link states, and the expired state posts to the new `accounts:resend_email_verification_link` URL.
- If you override `base/static/base/js/alpine-components.js`, merge in the `htmx:beforeSwap` handling for responses marked `data-htmx-csrf-failure`. It retries a refused HTMX request once with a fresh token from the new `accounts:csrf_token` URL when that is safe, and otherwise places the CSRF callout in front of the form instead of swapping it in.
- If you override `_base.html`, copy the new `data-page-user` and `data-csrf-token-url` attributes onto your `<body>`. Without them the retry never runs and every refusal shows the callout. If you override `partials/csrf_failure_callout.html`, keep its `data-csrf-retryable` attribute.
- `accounts:csrf_token` (`accounts/csrf-token/`) is new and comes with `freedom_ls.accounts.urls`, so a project that includes those URLs needs nothing more. It is exempt from the registration-completion redirect.
- Rebuild Tailwind (`npm run tailwind_build`): the new templates use classes such as `group-open:rotate-180`.
