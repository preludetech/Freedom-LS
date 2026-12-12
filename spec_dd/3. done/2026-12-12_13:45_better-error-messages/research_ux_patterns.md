# Research: UX patterns for 403 form-failure messages

Scope: 403s on form submission in FLS (learners and educators, often non-technical). Four cases from `idea.md` and `answers.md`: expired CSRF token (HTMX inline, plain full page), blocked cookies (shown only when Django reports "CSRF cookie not set"), expired email verification link ("Send me a new link" button), generic permission denied. The IP-capture failover is not a UX-copy matter and is left out.

Written from my knowledge of the cited systems, not from fetches made in this session. Check the URLs and quotes before they go into the spec. The FLS voice comes from `.claude/skills/brand-guidelines/voice.md`.

## 1. FLS voice constraints that bind the copy

From `voice.md` ("Error messages", "Tone by context", principle 5):
- Human, brief, helpful. Name the problem, suggest the fix, leave blame out.
- Plain words for bad news. Do not soften to something that reads as "not yet".
- Explain any code you show. Routine actions end on a full stop.
- A failure that may have left work half done must say so, and say how to check, before "try again". This matters here because a 403 on a POST means nothing was saved. The copy can say so plainly: "Nothing was saved."
- The existing 404 sample ("This page doesn't exist... Head back to [your dashboard]") is the model for a full error page. It has one plain sentence and then links.

## 2. Message structure: what happened, why, what to do

The sources agree on three parts:
1. What happened, in one plain sentence.
2. Why, only if it helps the person act.
3. What to do, as a specific action.

- NN/g, "Error-Message Guidelines" (https://www.nngroup.com/articles/error-message-guidelines/). Messages should be:
  - Visible, near the problem, and shown in a way that does not rely on colour alone.
  - Plain language with no codes. "Error 403" is noise to this audience.
  - Precise and constructive, with a suggested fix.
  - Polite and not blaming. Do not write "you entered...".
- NN/g, "Hostile Patterns in Error Messages" (https://www.nngroup.com/articles/hostile-error-messages/). Avoid blame, jargon and humour at the user's expense.
- GOV.UK Design System, "Error message" component (https://design-system.service.gov.uk/components/error-message/) and "Error summary" (https://design-system.service.gov.uk/components/error-summary/). Say what went wrong and how to fix it. Never use "Invalid" or "Error" alone. Do not blame ("you have not...").
- GOV.UK content guidance for "There is a problem" pages and service errors: "Page not found", "There is a problem with the service" (https://design-system.service.gov.uk/patterns/question-pages/ and https://design-system.service.gov.uk/patterns/problem-with-the-service-pages/). These patterns give a one-line heading, a sentence on what to do, and a way back. They also say whether the person's data was saved.
- Atlassian Design System, "Error messages" (https://atlassian.design/foundations/content/designing-messages/error-messages). Components: say what happened, say why when useful, say how to fix it, and give a way forward. Keep it short.
- Material Design 3, "Error handling" guidance (https://m3.material.io/foundations/content-design/alt-text and the text-field "error" guidance at https://m3.material.io/components/text-fields/guidelines). Errors are specific, tell the user how to fix the problem, and sit next to the field or component.
- Microsoft Writing Style Guide, "Error messages" (https://learn.microsoft.com/en-us/style-guide/developer-content/error-messages). Do not blame. Do not use "oops" or "sorry" repeatedly. Use plain action verbs.
- Google developer docs, "Error messages" pattern (https://developers.google.com/style/errors-and-warnings). Same shape: problem, cause, fix.

### Suggested shape for FLS (draft copy, to be checked against the voice)

Template: `<heading: the problem>` / `<one sentence: why>` / `<what to do next>` / `<action button>`.

| Case | Heading | Body | Action |
|---|---|---|---|
| CSRF expired, HTMX | "Your session has expired." | "Nothing was saved. Refresh the page to continue. Copy what you typed first if you want to keep it." | "Refresh page" button |
| CSRF expired, plain post | "This page has expired" | "The form was open for too long, or you signed out in another tab. Nothing was saved. Go back, refresh the page, and send it again." | "Go back", "Refresh" |
| Cookies blocked | "Your browser is blocking cookies." | "FreedomLS needs cookies to keep you signed in and to check that forms come from you. Allow cookies for this site, then reload." | Per-browser help, "Try again" |
| Verification link expired | "This link has expired." | "Verification links work for a limited time. We have not sent anything new yet." | "Send me a new link" button |
| Permission denied | "You don't have access to this." | One sentence on what role or enrolment is needed, if known. | Link to the dashboard, and to whoever to contact |

Notes:
- "Nothing was saved" meets the FLS rule about half-done work and answers the learner's first worry.
- "Session expired" is wrong for a missing-cookie case. The cause differs, so the copy must differ. This is why the answers specify using Django's failure reason to branch.
- Say "You don't have access" (plain) rather than "Forbidden" or "403". If the status code is shown at all, put it small and explained, for example "Error code 403, for support". The FLS rule is to explain any code you show.

## 3. Tone

- Calm, brief, no blame. NN/g and Microsoft both say not to tell the person they did something wrong. Here the cause is usually time or browser settings, so "this page has expired" (about the page) beats "you took too long" (about the person).
- Avoid "Oops" and exclamation marks. GOV.UK and Atlassian both ask for neutral, serious language on errors, and the FLS voice fits ("professional with dry wit"; keep the wit out of failures).
- Avoid "Sorry" as filler. A single apology is fine where the system is at fault, for example a server problem. For a timeout it isn't needed.
- Use "you" and "your", with short sentences and everyday words ("log in" or "sign in" consistent with the rest of the product).

## 4. Placement: inline vs full page vs toast

- Inline, near the thing that failed. NN/g puts messages next to the problem. GOV.UK shows an error summary at the top of the page plus a message by the field.
  - Use inline for the HTMX CSRF case. The form stays on screen with the learner's text, and the message appears directly above or below the submit button, or in the form's own message area. This follows the answers file: "inline message on the page... keeping what they typed visible."
  - A form-level (not field-level) failure belongs in a banner or alert at the top of the form, not beside one field.
- Full page: when there is no form worth preserving or the page cannot continue. This covers plain non-HTMX form posts (browser replaced the page with Django's 403), the expired email link (the whole page is the failure and there is one action), and permission denied on a view.
  - GOV.UK "problem with the service" pages and the FLS 404 sample are the models.
- Toast: avoid for this case. Toasts disappear. NN/g, "Toast notifications" (https://www.nngroup.com/articles/toast-notification/ is not confirmed; see also https://www.nngroup.com/articles/indicators-validations-notifications/ for the guidance on notifications) says transient messages should not carry content people need to act on. Atlassian (https://atlassian.design/components/flag/usage and https://atlassian.design/components/banner/usage) uses banners for persistent page-level problems and flags (toast-like) for confirmations. An error that needs a decision uses a banner or inline alert, not a toast.
- Material (https://m3.material.io/components/snackbar/guidelines) says snackbars are for brief messages about a process that the app performed, and not for critical errors needing action.

Recommendation: HTMX 403 shows an inline alert in the form's target area. Plain 403 uses a full error page extending the site base template, so navigation and "go back" links still work.

## 5. Preserving user input

- Never clear a form on error. NN/g (https://www.nngroup.com/articles/errors-forms-design-guidelines/ on form-error guidelines) and GOV.UK ("Do not clear the user's answers", in the Error message and question-page guidance) say to keep what was entered.
- HTMX case: the error must not swap out the form. Options for the spec (design choices, not sourced):
  - Return the 403 with a small fragment targeted at a message region (`hx-target-403`, or an `htmx:responseError` handler). HTMX does not swap 4xx responses by default, so the page will silently do nothing unless the app handles it. Docs: https://htmx.org/docs/#requests and https://htmx.org/events/#htmx:responseError and the `response-targets` extension https://htmx.org/extensions/response-targets/. Silent non-swap is itself the current bug that the spec fixes.
  - Leave inputs untouched so the learner can copy them.
- Because the token is stale, resubmitting fails again until the page is refreshed. A refresh loses the typed text, which is why the message says to copy it first. An improvement to consider is a "Copy my answer" button for long text, such as an assignment or a textarea. Fetching a fresh token and retrying the same request in place is a further possibility (the Django CSRF docs describe an AJAX header-based approach: https://docs.djangoproject.com/en/stable/howto/csrf/). It conflicts with the answers file, which chose "tell them to refresh", so treat it as out of scope.
- Browser-restored values after a plain refresh are unreliable (Firefox restores form values on soft reload, Chrome often does not), so do not promise they will survive.

## 6. Recovery actions and buttons

- One primary action, labelled with what it does ("Send me a new link", "Refresh page", "Try again"). GOV.UK button guidance: https://design-system.service.gov.uk/components/button/. Atlassian: https://atlassian.design/foundations/content/ for action labels.
- The FLS dialog rules apply: a button names what the person does, and two buttons in one row do not share a bare verb.
- Expired verification link:
  - Page says the link expired and that nothing has been sent. A "Send me a new link" button is a POST (not a GET link), so a refresh or old-link click cannot send repeat emails. This matches the answers file.
  - After the click, confirm: "We've sent a new link to a***@example.com. It may take a few minutes. Check spam." Mask or show the address, whichever is consistent with the security policy.
  - Consider a cooldown or rate limit, with the reason beside the disabled button (FLS rule: reason beside the control, `aria-describedby`).
  - If the account is already verified, say so and link to sign in rather than showing an error. GOV.UK has the same "tell them where they stand" principle.
  - Similar patterns: GOV.UK One Login and Auth0/Firebase email-link expiry pages offer "resend" (Auth0 docs: https://auth0.com/docs/customize/email/email-templates, and typical "link expired, request a new one" flows).
- Permission denied: give a way out, not a dead end. Dashboard link, "sign in as a different user" if they are signed out, and who to ask for access (the educator or organisation admin). Distinguish "not signed in" (offer sign in, with return URL) from "signed in but not allowed" (explain role). NN/g "404 and error pages" guidance: https://www.nngroup.com/articles/404-error-messages/ (cited by memory of title; check the URL) recommends a link back to somewhere useful.
- Do not use a bare "Try again" where the failure repeats unchanged. For the stale token, "Try again" without a refresh just fails again, so the button must refresh.

## 7. Accessibility

- WCAG 2.2 SC 3.3.1 Error Identification (https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html) and 4.1.3 Status Messages (https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): errors are described in text and announced without moving focus where appropriate. SC 3.3.3 Error Suggestion (https://www.w3.org/WAI/WCAG22/Understanding/error-suggestion.html) asks for a suggested fix. SC 1.4.1 (https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html): do not use colour alone.
- Inline HTMX message:
  - Container with `role="alert"` (implies `aria-live="assertive"`) when the person has just acted and must know now. Use `role="status"` / `aria-live="polite"` for non-urgent text. The live region must exist in the DOM before the content is injected, or some screen readers do not announce it. Do not swap in a brand-new `role="alert"` node and assume it announces on every reader. MDN: https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/alert_role and https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Guides/Live_regions.
  - Move focus to the message only if it needs interaction (for example the refresh button) or is a page-level summary. GOV.UK error summary moves focus to the summary on page load (https://design-system.service.gov.uk/components/error-summary/). For an inline fragment, either announce via the live region and leave focus on the submit button, or move focus to the alert with `tabindex="-1"`. Choose one, and test with a screen reader.
  - HTMX specifics: set `hx-swap` so the live region persists, and consider `hx-on::after-swap` to focus. HTMX accessibility notes: https://htmx.org/docs/ (see the "Accessibility" mentions in the events docs) and Adrian Roselli on live regions: https://adrianroselli.com/2020/11/more-accessible-markup-for-alerts.html (check).
- Full error page: one `<h1>` that states the problem, so the page title (`<title>`) matches. Screen readers announce the title on navigation. Use real `<button>` and `<a>`. Keep a visible focus style. Make sure the page is reachable by keyboard.
- Contrast and icon: use the alert's icon together with text ("Error:" prefix visually hidden if the colour is the only cue). Atlassian and GOV.UK both do this.
- Do not auto-dismiss errors (WCAG 2.2.1 Timing Adjustable: https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html).
- Disabled resend button: `aria-describedby` to the reason, per the FLS rule.

## 8. Explaining cookie blocking without jargon

Plain explanation:
- Avoid "CSRF", "token", "session cookie". Say what the cookie does for the person: "FreedomLS saves a small file in your browser, called a cookie, to keep you signed in and to check that a form really came from you. Your browser is not allowing it."
- Say the cause in one sentence, the fix as steps, then "Reload this page and try again."
- Reassure about scope: only for this site, and no tracking implied (only if true; the claim would have to be checked for FLS and for the deploying organisation).
- Name common causes in plain terms: a "block all cookies" setting, a private or incognito window with strict settings, a privacy extension or content blocker, an in-app browser (opened from an email or chat app), and a date or time setting that is far off (rarely relevant, so leave it out).
- Offer a check the person can do: "Try a different browser, or open this page in your normal browser instead of the app you came from."

Per-browser steps (verify against current vendor docs before shipping, since menus change; keep to links where possible so the copy does not go stale):
- Chrome: https://support.google.com/chrome/answer/95647 (Settings, Privacy and security, Third-party cookies / Site settings; add the site to "Sites that can always use cookies").
- Firefox: https://support.mozilla.org/en-US/kb/enhanced-tracking-protection-firefox-desktop and https://support.mozilla.org/en-US/kb/cookies-information-websites-store-on-your-computer
- Safari (Mac): https://support.apple.com/guide/safari/manage-cookies-sfri11471/mac. Safari on iPhone and iPad: https://support.apple.com/en-za/105082 (check the exact article).
- Edge: https://support.microsoft.com/en-us/microsoft-edge/delete-cookies-in-microsoft-edge-63947406-40ac-c3b8-57b9-2a946a29ae09

Design suggestions:
- Collapsible per-browser steps (an HTML `<details>` element works without JavaScript and is accessible), with the browser name as the summary. Do not detect the browser from the user agent to hide the others unless it is reliable. Showing all four is more robust.
- Because FLS detects cookie blocking only when Django reports "CSRF cookie not set" (per the answers file), the message should hedge slightly: "Your browser may be blocking cookies." Missing-cookie also occurs on a first visit straight to a POST, an expired or cleared cookie, and cookie-less in-app webviews. The copy should be correct whichever applies, so include "or the page was open for a long time" only if the combined message stays short. Prefer the cookie message first, with a "refresh and try again" step before the browser-settings instructions, since a refresh fixes the benign cases.
- Django failure reasons to branch on (https://docs.djangoproject.com/en/stable/ref/csrf/ and the `CSRF_FAILURE_VIEW` setting https://docs.djangoproject.com/en/stable/ref/settings/#csrf-failure-view): the view receives a `reason` string (constants in `django.middleware.csrf`: `REASON_NO_CSRF_COOKIE`, `REASON_CSRF_TOKEN_MISSING`, `REASON_BAD_ORIGIN`, `REASON_BAD_REFERER`, `REASON_INSECURE_REFERER`, `REASON_MALFORMED_REFERER`, `REASON_NO_REFERER`, `REASON_INCORRECT_LENGTH`, `REASON_INVALID_CHARACTERS`). Mapping idea (a design question for the spec, not a sourced pattern):
  - no CSRF cookie: cookies blocked message (also covers a very old page).
  - token missing or incorrect: expired page message ("refresh").
  - bad origin, referer: a different message, since it is often a proxy or HTTPS configuration fault, and the learner cannot fix it. Say "Something is wrong with how this site is set up. Tell the people who run it", and show the reason to staff only.
- Do not show Django's raw `reason` to learners (FLS rule: no unexplained codes).

## 9. Permission denied (generic 403)

- Say what is blocked, and why if that is safe. Avoid leaking whether a resource exists where that matters (a 404 can be the safer response for other organisations' data, which is an existing site-aware-model concern and outside UX copy).
- Distinguish: not signed in (redirect to sign in, return to the page after), signed in without the role ("Your account doesn't have access to this. If you think it should, ask your educator or organisation admin."), and organisation or site mismatch.
- Always give a way out: dashboard, previous page, contact. GOV.UK "service unavailable / you cannot access" pattern: https://design-system.service.gov.uk/patterns/problem-with-the-service-pages/.
- The FLS voice sample for the 404 page already gives the tone: one plain sentence, then links.

## 10. Summary of recommendations for the spec

1. Use one shared message structure (heading naming the problem, one sentence of cause, what to do, one action), with copy per case as in section 2, and keep the "Nothing was saved" line on every form failure.
2. HTMX forms: inline `role="alert"` region, form left intact, a "Refresh page" button, and a note to copy typed text first. Fix HTMX's silent drop of 4xx responses (response-targets or `htmx:responseError`).
3. Plain posts: a full 403 page via `CSRF_FAILURE_VIEW` that extends the site base template, branches on `reason` (cookies vs expired vs setup fault), and offers a way back.
4. Cookies: plain explanation, per-browser steps in `<details>` with links to vendor docs, refresh-first ordering, hedged wording ("may be blocking").
5. Expired verification link: its own page, a POST button "Send me a new link", confirmation after sending, handling of already-verified accounts, rate limit with a reason beside the control.
6. Permission denied: distinguish signed out from not allowed, always offer a link out.
7. Accessibility: persistent live region, one focus strategy tested with a screen reader, a matching `<h1>` and `<title>`, no auto-dismiss, no colour-only cues.
8. No toasts for these failures.

## Reference URLs

- NN/g Error-Message Guidelines: https://www.nngroup.com/articles/error-message-guidelines/
- NN/g Hostile Patterns in Error Messages: https://www.nngroup.com/articles/hostile-error-messages/
- NN/g form error design: https://www.nngroup.com/articles/errors-forms-design-guidelines/
- NN/g 404 pages: https://www.nngroup.com/articles/404-error-messages/
- GOV.UK Error message: https://design-system.service.gov.uk/components/error-message/
- GOV.UK Error summary: https://design-system.service.gov.uk/components/error-summary/
- GOV.UK Problem with the service pages: https://design-system.service.gov.uk/patterns/problem-with-the-service-pages/
- GOV.UK Button: https://design-system.service.gov.uk/components/button/
- Atlassian error messages: https://atlassian.design/foundations/content/designing-messages/error-messages
- Atlassian banner: https://atlassian.design/components/banner/usage
- Atlassian flag: https://atlassian.design/components/flag/usage
- Material 3 text fields: https://m3.material.io/components/text-fields/guidelines
- Material 3 snackbar: https://m3.material.io/components/snackbar/guidelines
- Microsoft style guide, error messages: https://learn.microsoft.com/en-us/style-guide/developer-content/error-messages
- Google developer style, errors: https://developers.google.com/style/errors-and-warnings
- WCAG 2.2 Error Identification: https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html
- WCAG 2.2 Status Messages: https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html
- WCAG 2.2 Error Suggestion: https://www.w3.org/WAI/WCAG22/Understanding/error-suggestion.html
- WCAG 2.2 Use of Color: https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html
- WCAG 2.2 Timing Adjustable: https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html
- MDN ARIA alert role: https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/alert_role
- MDN live regions: https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Guides/Live_regions
- Adrian Roselli, alerts markup: https://adrianroselli.com/2020/11/more-accessible-markup-for-alerts.html
- HTMX response-targets extension: https://htmx.org/extensions/response-targets/
- HTMX events (responseError): https://htmx.org/events/
- Django CSRF reference: https://docs.djangoproject.com/en/stable/ref/csrf/
- Django CSRF_FAILURE_VIEW: https://docs.djangoproject.com/en/stable/ref/settings/#csrf-failure-view
- Chrome cookies: https://support.google.com/chrome/answer/95647
- Firefox cookies: https://support.mozilla.org/en-US/kb/cookies-information-websites-store-on-your-computer
- Safari cookies: https://support.apple.com/guide/safari/manage-cookies-sfri11471/mac
- Edge cookies: https://support.microsoft.com/en-us/microsoft-edge/delete-cookies-in-microsoft-edge-63947406-40ac-c3b8-57b9-2a946a29ae09

Caveats: none of the URLs were fetched in this session. Several pages are cited from memory of their titles and may have moved (the Material and Atlassian URLs in particular). Verify them, and the exact vendor menu paths, before quoting any of them in the spec.

status: ok
