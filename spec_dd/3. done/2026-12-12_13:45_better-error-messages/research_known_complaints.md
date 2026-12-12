# Research: known complaints about bare 403s on form submission

Topic: `known_complaints`. Question: what do users and developers commonly complain about with this kind of work?

Scope: replacing bare 403 responses with clear messages for expired CSRF tokens, blocked cookies, expired email verification links and client-IP capture failing behind a proxy, in Django + HTMX + django-allauth.

Method: web search results and their summaries. Page bodies were not opened, so specific claims below are marked where they rest on search summaries only.

## 1. "CSRF verification failed" is a dead-end page

- Django's stock 403 page is the standing complaint. Ticket #26201 is titled "CSRF verification failed. Request aborted. screen is shown to end users". It proposes a user-facing message asking the user to reload the page and resubmit.
  https://groups.google.com/g/django-updates/c/r1QxM1r0JjA/m/bj6N9chkBQAJ
- The usual developer answer is a custom `CSRF_FAILURE_VIEW` with a friendlier message. One write-up also redirects back to the referring page when the failure happens on login.
  https://dev.to/tmarice/handling-csrf-login-errors-gracefully-in-django-1chn
- Django docs describe the failure reasons the failure view receives (`reason`). The cookie-specific reason is the one the answers.md decision relies on.
  https://docs.djangoproject.com/en/stable/ref/csrf/

Implication: complaints centre on the message giving no next step. Reload-and-retry guidance is the commonly requested fix.

## 2. Losing typed work after token or session expiry

- Resubmitting the POST with the browser's "reload" repeats the old token, so it fails again. The user must go back to the form and re-enter data. Per the summary of ticket #33617, going back and refilling the form works.
  https://code.djangoproject.com/ticket/33617
- Complaint pattern: the user's typed content is gone once they land on the error page. This supports the decision in answers.md to keep typed content visible on the HTMX inline error and to recommend copying it.
- Attempts to relax the check (read the token from the cookie instead of the form) were rejected as weakening CSRF protection.
  https://code.djangoproject.com/ticket/33522

## 3. Back button, login rotation and multi-tab failures

- Django rotates the CSRF token on login. A form rendered before the login, whether reached by Back or left open in another tab, carries a stale token and fails on submit.
  https://forum.djangoproject.com/t/csrf-verification-fails-in-unexpected-situations/26509
  https://forum.djangoproject.com/t/django-csrf-error-with-request-on-multiple-tabs-simultaneously/34538
  https://code.djangoproject.com/ticket/21704
- Stack Overflow: "opening a new browser tab invalidates Django's CSRF token preventing form submission" (a Django 1.10 behaviour change). Mirror link:
  https://kaweah.freedombox.rocks/kiwix/stackoverflow.com_en_all_2023-11/questions/43296162/opening-a-new-browser-tab-invalidates-django-s-csrf-token-preventing-form-subm
- Ticket #33617 reports the same form open in two tabs (including a registration form). Maintainers closed it as a support question.
  https://code.djangoproject.com/ticket/33617

Implication: this failure is by design, so the message should name the likely cause (another tab, login or logout, or an old page) and say to refresh. The bfcache angle was not specifically evidenced in the results; treat it as unconfirmed.

## 4. Cookies blocked: Safari, tracking protection, SameSite

- Safari with "Prevent cross-site tracking" withheld the CSRF cookie on cross-domain requests, and turning it off fixed the 403.
  https://forum.djangoproject.com/t/safari-not-including-csrf-cookie-in-post-request/14380
- Matomo reports the same pattern, with tracking protection followed by forbidden CSRF errors.
  https://issues.matomo.org/18530
- After Django 2.1 defaulted session and CSRF cookies to SameSite=Lax, Safari 12 users saw many 403s, notably on cookies not sent after cross-site navigations such as email links.
  https://groups.google.com/d/msg/django-developers/b_7XQYFaVeU/7M5KtGM2CAAJ
  https://code.djangoproject.com/ticket/30250
  https://groups.google.com/g/django-updates/c/cHxpFRsHPG8/m/oorCMmr_AAAJ
- Mobile Safari CSRF failures on login, with developers unsure how to debug them:
  https://groups.google.com/g/django-users/c/ScJ524bRb4w/m/UjaRwBbPBwAJ
  https://groups.google.com/g/django-users/c/rNWGZNfJMhE (CSRF verification failed on a smartphone)
- Cookies inside iframes are rejected by Safari. Not directly relevant unless FLS is embedded.
  https://community.shopify.com/t/shopify-app-having-issues-when-loaded-on-safari/149223
- Not found: evidence about Facebook or Instagram in-app browsers specifically. This is a gap.

Implication: users do not know they have a cookie problem, and developers struggle to tell "cookies blocked" apart from "token stale". The "CSRF cookie not set" reason is the one reliable signal, matching the answers.md choice. The message should not blame the user when the cause is a stale token.

## 5. Email clients and link scanners consume verification links

- Microsoft Safe Links and similar scanners open links in inbound mail, and this can burn a one-time token before the human clicks. Users then see "link expired" or "already used".
  https://learn.microsoft.com/en-us/defender-office-365/safe-links-about
  https://community.auth0.com/t/safelink-process-with-microsoft-outlook/142113.md
  https://knowledge.broadcom.com/external/article/389540/link-already-used-error-with-broadcom-st.html
  https://techcommunity.microsoft.com/discussions/admincenter/safelinks---is-there-a-way-to-mark-a-site-as-safe-to-bypass/4104120
  https://oregonstate.teamdynamix.com/TDClient/1935/Portal/KB/ArticleDet?ID=138091
  https://help.workleap.com/en/articles/10283505-verify-account-link-in-new-user-welcome-email-is-redirected-to-login-page
- Supabase discussions say the same: scanner prefetch is the most common cause of "expired" reports in institutional environments. The recommended fix is an interstitial page needing a button press, or a typed code.
  https://github.com/orgs/supabase/discussions/41618
  https://www.guardlayer.io/blog/supabase-otp-expired-email-link
- django-allauth: a setting controls whether a GET alone confirms the address. The docs note GET is not designed to change server state. Allauth's default is a confirm-page with a POST button. With GET confirmation enabled, scanners consume the link.
  https://django-allauth.readthedocs.io/en/latest/account/configuration.html
  https://www.mintlify.com/pennersr/django-allauth/concepts/email-verification
- django-registration maintainers likewise argue against changing state on GET.
  https://www.github.com/ubernostrum/django-registration/issues/242

Implication: the "expired link" page is often reached by people who did nothing wrong. Wording should not imply they were slow. Offer a resend button (already decided). Consider that an already-confirmed address should say "already verified, log in" rather than "expired". That last point is an inference, not a cited finding.

## 6. Expired-link dead ends and resend limits

- Complaint pattern: the page says "expired" and offers no way forward, or sends the user to a login page that then fails (Workleap article above).
- Resend spam and rate limits: the searches found no sources on complaints about resend rate limits. Gap. The answers.md choice (button, nothing sent until asked) is consistent with avoiding repeated clicks sending repeated mail. Allauth has its own rate limits (`ACCOUNT_RATE_LIMITS`), so a spec should check the "too many requests" case renders a clear message, not another bare error. That is an inference to verify against allauth docs.

## 7. HTMX silently swallows 4xx responses

- htmx 2.x does not swap 4xx and 5xx responses by default. It fires `htmx:responseError` only. A 403 or 422 body therefore shows nothing, which reads as "the button does nothing".
  https://htmx.org/quirks/
  https://flaviocopes.com/courses/htmx/handle-http-errors/
  https://dev.to/yawaramin/handling-form-errors-in-htmx-3ncg
  https://htmx.org/extensions/response-targets/
- Common fixes: set `shouldSwap` in `htmx:beforeSwap` for chosen codes (422 is the usual one), use the response-targets extension, or listen for `htmx:responseError` and render a message. Warning from sources: do not swap generic proxy error pages or stack traces into a form.
- A wrong `hx-target` produces `htmx:targetError` and no visible feedback.
- htmx 4 renames the event to `htmx:response:error` and changes swap defaults. Relevant if FLS upgrades.
  https://four.htmx.org/reference/events/htmx-response-error
- This ties to the FLS convention of returning 422 for HTMX validation errors. A CSRF 403 is a different status, so a handler is needed for it explicitly (the answers.md inline message).

## 8. Client IP capture failing behind a proxy

- `REMOTE_ADDR` is the proxy's address, or absent, when there is no direct TCP connection. Developers then trust `X-Forwarded-For`, which clients can spoof unless the proxy count is configured correctly.
  https://groups.google.com/g/django-updates/c/oD6T5oXco4w (ticket #37107)
  https://forum.djangoproject.com/t/correctly-set-django-axes-for-pythonanywhere/27591
- django-axes needs `AXES_IPWARE_PROXY_COUNT`, `AXES_IPWARE_META_PRECEDENCE_ORDER` or a custom `AXES_CLIENT_IP_CALLABLE` behind proxies.
  https://django-axes.readthedocs.io/en/latest/4_configuration.html
  https://django-axes.readthedocs.io/en/latest/5_customization.html
- allauth plus axes interplay confusion, including `PermissionDenied: Unable to determine client IP address` as a 403 source:
  https://forum.djangoproject.com/t/getting-django-allauth-and-django-axes-to-cooperate/45641
- Shared-IP logging problems in axes (everyone behind one proxy IP gets locked out together):
  https://git.mpib-berlin.mpg.de/castellum/castellum/-/issues/162

Implication: the dev complaint is that a misconfigured proxy produces an opaque 403 for every user at once. Keeping axes strict (answers.md) is the safe choice, and its refusal should still give a non-technical message plus enough detail for the operator (for example a distinct error id). The operator detail is a suggestion, not a cited finding.

## Summary of top complaints to design against

1. Page says nothing actionable. Name the cause, say what to do.
2. Typed work lost. Keep content on screen.
3. Stale token from another tab or login looks like user error. Say "this page is out of date" and avoid blame.
4. Cookie guidance is useless when the real cause is a stale token. Distinguish by Django's failure reason only.
5. "Expired" link shown to people whose scanner used it. Neutral wording, a resend button, and a different message when already verified.
6. HTMX 403s do nothing visible. Handle `htmx:responseError` or swap an inline error explicitly.
7. Proxy misconfiguration gives all users the same opaque 403. Different treatment for consent versus lockout callers, with operator-facing detail.

## Gaps

- No sources found on bfcache-specific CSRF failures.
- No sources found on Facebook or Instagram in-app browser cookie behaviour.
- No sources found on resend rate-limit complaints.
- Source claims come from search-result summaries and were not verified by opening pages.

status: ok
