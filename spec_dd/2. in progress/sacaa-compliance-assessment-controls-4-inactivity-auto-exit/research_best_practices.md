# Research: best practices for inactivity auto exit

Builds on `spec_dd/1. next/sacaa-compliance-assessment-controls/research_learning_time_and_inactivity.md` and `research_regulation_and_prior_art.md`, and does not repeat them. Paths are relative to the repo root. Labels: (a) published standard or primary documentation, (b) established practice in shipped design systems or libraries, (c) inference for this spec.

## 1. The server holds the truth, and the client is a convenience

- (a) OWASP: "Session timeout management and expiration must be enforced server-side". Client-side countdowns and warnings "can supplement these controls but must not replace them", and an attacker who sends periodic activity can keep any idle timer alive. OWASP suggests idle timeouts of 2 to 5 minutes for high-value applications, so 2.5 minutes is within normal practice. https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- (c) This confirms the settled server gate. It also sets a limit the spec should state plainly: a learner who scripts the ping endpoint defeats the rule, and no server check can tell a scripted ping from a real one. Two cheap mitigations: count only `event.isTrusted` events on the client, and have the ping carry no client timestamp. The server stamps `timezone.now()` itself, so a client clock or forged time cannot move the record.

## 2. Prior art: two Django packages

- (b) `django-session-security` puts the last-activity time in the session. Middleware sets it on every page load, except URLs listed in `SESSION_SECURITY_PASSIVE_URLS`. The JS listens for mouse move, click, scroll and key press. It pings with "seconds since my last activity", and the server keeps that value only if it is newer than its own. Before warning or expiring, the client pings and takes the server's answer, so activity in another tab stops the exit. Settings are `WARN_AFTER` and `EXPIRE_AFTER`. https://django-session-security.readthedocs.io/en/latest/
- (b) `django-auto-logout`: by default the logout happens on the next request after the idle window. `REDIRECT_TO_LOGIN_IMMEDIATELY` adds a client script for an immediate exit. The notice goes through `django.contrib.messages`. https://github.com/bugov/django-auto-logout
- (c) Neither package fits as a dependency. Both work site-wide on the session, while FLS needs a per-page rule that front matter decides (idea: "not a middleware"). Two patterns are worth copying:
  1. Check the server before exiting, so a second tab's activity is respected.
  2. Show a flash message after the exit.

## 3. Warning dialog: patterns from UK government design systems

GOV.UK has no official timeout component yet. HMRC, DWP, ONS, MOJ and the Home Office have each shipped one, and they agree on most points.

- (b) HMRC: a 15-minute timeout, a warning with 2 minutes left, and a live countdown once under a minute. The dialog has a "Stay signed in" button and a "Sign out" link. Escape closes it and keeps the user in. After the timeout, a page says "For your security, we signed you out" and states whether answers were saved. On open, focus moves into the dialog, the text is read and focus lands on the button. It was tested with JAWS, NVDA, VoiceOver and ZoomText. Optional tab sync uses a `BroadcastChannel` named `session-activity`. https://design.tax.service.gov.uk/hmrc-design-patterns/service-timeout
- (b) ONS: the visible countdown is `aria-hidden="true"`. A separate `role="status"` / `aria-live="polite"` region announces the remaining time every 15 seconds, so a screen reader is not interrupted every second. Before opening, the component GETs the current expiry from the server, and while open it re-checks every 20 seconds. Any non-200 response counts as expired. Activity pings are throttled to once a minute. Focus goes back to the previously focused element on close. Extensions are unlimited. At zero the dialog shows "You are being signed out." and then redirects. https://service-manual.ons.gov.uk/design-system/components/timeout-modal
- (b) DWP: warn "at least 2 minutes" before the end, and show a static banner instead when JS is off. https://design-system.dwp.gov.uk/patterns/manage-a-session-timeout
- (b) Home Office: the dialog has an h2. Their research found that some screen readers read the page before the warning, so users did not realise they were timing out. https://design.homeoffice.gov.uk/design-system/patterns/help-users-to/manage-service-timing-out
- (a) WCAG 2.2.1 Timing Adjustable (Level A), already cited in prior research: the user must be warned and given at least 20 seconds to extend with a simple action. The settled default warning of 1 minute meets this. WCAG 2.2.6 Timeouts (AAA): tell users about the inactivity timeout "at the beginning of the related task or process and not at each step". https://www.w3.org/WAI/WCAG22/Understanding/timeouts.html

Recommendations for the spec (c):
- The warning time must be shorter than the interval, and the warning must give at least 20 seconds. The front matter validator should reject `warning >= interval` and `warning < 20s`. Example: 2.5 min with a 1 min warning opens the dialog at 1.5 min.
- Escape and "I'm still here" both count as interactions and close the dialog. A native `<dialog>` opened with `showModal()` fires `cancel` on Escape. The Alpine component should treat `cancel` as a reset and not let the dialog close without resetting the clock.
- Hide the visible countdown from assistive tech. Use one polite live region that announces at coarse steps (every 15 s, as ONS does) and one assertive announcement near the end. The repo already has this two-region pattern: `examCountdown` in `freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js` (`politeWarning` / `assertiveWarning`, announced once each).
- Put the dialog content in a heading (h2) plus a paragraph. Move focus to the "I'm still here" button, and return focus on close.
- Tell the learner about the rule once, on entry to an enforced item (2.2.6). A short static line on the page is enough, and it is also the no-JS fallback DWP recommends.

## 4. Countdown timing and hidden tabs

- (a) Chrome throttles timers in hidden tabs to one check per second. After 5 minutes hidden with chained timers, it throttles them to one check per minute. A `setInterval` countdown in a background tab can therefore fire up to 60 s late. https://developer.chrome.com/blog/timer-throttling-in-chrome-88
- (c) The settled design keeps counting while the tab is hidden, which is correct, but a throttled tick means the client exit can lag. Three measures:
  1. Compute the remaining time from clock deltas on every tick, never by decrementing a counter.
  2. Re-run the tick on `visibilitychange` and `pageshow`.
  3. Rely on the server gate as the backstop.

  `examCountdown` (same file) already does all of this. It takes `max(performance.now() delta, Date.now() delta)`, "so neither a changed device clock nor a suspended tab hides lost time". This is a closer precedent than the toast cited in the idea, and the new component should copy it.
- (a) Back/forward cache: a page restored from bfcache does not re-run scripts' `init`. web.dev recommends checking `event.persisted` on `pageshow` and reloading when session state may be stale. https://web.dev/articles/bfcache. `examCountdown` already reloads on `e.persisted`. (c) An enforced page should do the same, so a back button after an auto exit hits the server gate and does not show a live page with a stale clock. Avoid `Cache-Control: no-store` just to get this behaviour, because it blocks bfcache site-wide for those pages, and the reload achieves the same.

## 5. Detecting interactions

- (b) The common event set is pointer move, pointer down, key down, wheel/scroll and touch start (django-session-security, ONS). (c) Use passive, capture-phase listeners on `document`. `scroll` does not bubble, so `{capture: true}` is needed to catch scroll inside inner containers such as the player's content pane. Ignore `!event.isTrusted`. Do not count HTMX lifecycle events, as settled.
- (c) Embedded iframes are a gap. `youtube.html` and `pdf-embed.html` in `freedom_ls/content_engine/templates/cotton/` render iframes, and events inside a cross-origin iframe never reach the parent document. A learner scrolling a PDF or watching a video produces no interactions and will get the warning. Options for the spec:
  1. Accept it: the regulation wants an interaction every 2.5 min, and the "I'm still here" button is that interaction.
  2. Count the click into an iframe, detected as `window` `blur` with `document.activeElement` being an `IFRAME`.

  Recommend 1 plus 2. Do not try to read playback state from YouTube, which needs the IFrame API and `enablejsapi`. Audio widgets (`audio.html`, `audio-clip.html`, `audio-reveal.html`) are native `<audio>` elements. Their `play` and `pause` events do not bubble, but they are reachable with capture listeners. The spec should say whether a playing audio element counts as presence. Recommend no, for the same reason as option 1.
- (a) The Idle Detection API is not an option. It is Chromium-only, needs a permission prompt from a user gesture, and has a 60 s minimum threshold. https://developer.mozilla.org/en-US/docs/Web/API/Idle_Detection_API

## 6. The ping: throttling, tolerance and transport

- (b) Throttle rates in shipped components: ONS caps activity pings at once a minute and clears queued extras. django-session-security pings only near warning or expiry. The idea recommends at most once per quarter of the interval (37.5 s at 2.5 min).
- (c) **A throttled ping and a strict server check produce false exits unless the spec handles the lag.** With a leading-edge throttle of window W:
  - Ping at t=0, scroll at t=30 s (suppressed), idle, click Next at t=155 s.
  - Client: last interaction at 30 s, so the deadline is 180 s and the learner is fine.
  - Server: last record at 0 s, so at 155 s it sees more than 150 s and exits.

  Two fixes, and the spec should take both:
  1. Use a throttle with a trailing edge. When interactions were suppressed during the window, send one more ping at the end of it.
  2. Give the server gate a tolerance: lapsed means `now > last_interaction + interval + W + small grace` (a few seconds for latency).

  The client stays the precise exit and the server is the backstop for a closed tab or JS off. This matches OWASP's framing in section 1.
- (c) A page load on an enforced item is itself an interaction. The server should stamp the record when it serves the page. Without this, a learner with JS off has no record at all. With it, the server exits them on the next request after the interval, which is the same "exit on next request" behaviour as `django-auto-logout` by default.
- (a) Transport: `navigator.sendBeacon` cannot set headers, so it cannot carry the `X-CSRFToken` header that `freedom_ls/base/templates/_base.html:123` puts on `<body hx-headers>`. Use `fetch(url, {method: "POST", keepalive: true, headers: {"X-CSRFToken": ...}})` instead. The Beacon spec and MDN recommend `visibilitychange` to `hidden` over `unload`, `beforeunload` or `pagehide`, which are unreliable on mobile and break bfcache. https://developer.mozilla.org/en-US/docs/Web/API/Navigator/sendBeacon. Do not ping on unload, which matches the `examRunner` note ("never call Django endpoints from beforeunload").
- (c) The ping response should return the seconds left by the server's reckoning. The client then resyncs its clock from it, as django-session-security and ONS do. This is what makes the single rolling record (answers.md) work across tabs: activity in tab B moves the record, and tab A learns of it at its next ping or pre-exit check, so it does not exit. A `BroadcastChannel` (Baseline since March 2022, same origin only, as HMRC uses it; https://developer.mozilla.org/en-US/docs/Web/API/BroadcastChannel) can make tabs agree faster. It is optional, because the server check already covers correctness.

## 7. Performing the exit

- (c) Use one server endpoint for the exit. At zero, the client POSTs to it and does not navigate directly. The endpoint:
  1. Re-checks the rolling record, with the tolerance from section 6. If another tab moved the record, it answers "not lapsed" and the client resets. This is the django-session-security pre-expiry check.
  2. Writes the auto-exit audit row.
  3. Logs out server-side for a logout exit, using `get_adapter(request).logout(request)`. That is the allauth adapter the repo already uses at `freedom_ls/course_applications/views.py:1122`, and it sends allauth's and Django's logout signals.
  4. Returns the redirect target.

  This avoids a separate client POST to `account_logout`, and with it a second request that could fail between recording and logging out. It also gives the same code path as the server gate's stale-return exit, so both write the same audit row. The difference is a `trigger` value: client countdown or server stale check.
- (c) The endpoint is reached by `fetch`, not HTMX swap, so return JSON (or 204) with the target and let the component set `window.location`. A server gate hit by an HTMX request on an enforced page (form pages may use HTMX) must not answer with a plain 302, because htmx follows it inside the XHR and swaps the login page into a fragment. `freedom_ls/accounts/utils.py:140-166` (`redirect_to_auth`) already returns a 204 with `HX-Redirect` for htmx requests, and the gate should reuse that shape.
- (a) The message after logout: `logout()` flushes the session. Django's default `MESSAGE_STORAGE` is `FallbackStorage`, which tries the cookie first, and `config/` does not override it. Add the message after the logout call, so it lands in the cookie and survives to the login page. `freedom_ls/base/templates/_base.html:130` already renders messages. https://docs.djangoproject.com/en/stable/ref/contrib/messages/#storage-backends

## 8. The rolling record and the audit record

- (c) Rolling record (answers.md: one per learner, holding page, placement and time):
  - Make it a `OneToOne` to the user (site-aware, see the `fls-dev:multi-tenant` skill), updated with a single `update_or_create` or a filtered `.update()`. This avoids a read-modify-write race between two tabs pinging at once. The last writer wins, which is the intended "carry the clock over" behaviour.
  - Snapshot the resolved rule (interval, warning, exit) onto the record when it is stamped. The server check then judges lapse by the rule of the page where the inactivity happened, not the page being requested. It also need not re-walk the `ContentCollectionItem` cascade, and a content re-import mid-session cannot change the verdict.
  - Pages without an enforced rule should either not write the record or write it with no rule. Pick one explicitly, because `-6-minimum-learning-time` will read the same record. Recommend: pages that are not enforced write nothing in this spec.
- (c) Audit record (answers.md: kept per exit):
  - Append-only, never updated.
  - Fields: learner, site, placement (`ContentCollectionItem`), course, the last recorded interaction time, the exit time, the rule snapshot (interval, warning), exit type (dashboard or logout), and trigger (client countdown or server stale check).
  - The trigger and last-interaction fields are what a moderator needs to review a disputed exit, the same reasoning as "record every event with timestamp" in `research_regulation_and_prior_art.md` section 2. They are also what `-5-test-disturbance` will key on.
  - Retention: the 5-year record-keeping row in the risk matrix applies.
  - The in-progress force-delete spec (`sacaa-complianc-deletion-and-declaration-1-force-delete`) lists the models a delete removes. Both new models need a line there, or a note in this spec that the force delete must cascade to them.
- (c) Stale return (answers.md: exit once, then fresh): after writing the audit row, clear or reset the rolling record in the same transaction. A double-submitted request or two tabs reloading then cannot write two exits for one lapse. Guard with a conditional delete/update on the old timestamp, and write the audit row only if that update matched a row.

## 9. What the spec should state that these sources leave open

- The server tolerance formula (interval + throttle window + grace) and its grace value.
- Whether clicking into an iframe counts, and whether playing media counts.
- Escape on the dialog counts as "still here".
- The minimum warning time (20 s, WCAG 2.2.1) and the `warning < interval` validation.
- That page load counts as an interaction (the JS-off path).
- The exit endpoint as the single path, with HTMX-safe redirects.
- The known limit: a scripted ping cannot be told apart from a real one (OWASP).

status: ok
