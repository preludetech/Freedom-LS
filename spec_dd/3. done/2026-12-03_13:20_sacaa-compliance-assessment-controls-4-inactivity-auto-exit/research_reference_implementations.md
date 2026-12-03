# Research: reference implementations for inactivity auto exit

Question: how do reference implementations solve it? This builds on
`../../1. next/sacaa-compliance-assessment-controls/research_learning_time_and_inactivity.md` and
`research_regulation_and_prior_art.md` and does not repeat them. Paths are relative to the repo root.
Line numbers in the earlier research for `freedom_ls/learner_interface/views.py` have drifted; the
current ones are given here.

## 1. In-repo references (the closest models)

### 1.1 `examCountdown`: the timed-quiz countdown is the pattern to copy, not the toast

`freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js`, `Alpine.data("examCountdown")` (about line 461). The idea names the toast (`base/static/base/js/alpine-components.js:256`) as the timer precedent. The countdown is the better fit, because it already solves the problems this spec has:

- Elapsed time is `Math.max(performance.now() - _perfStart, Date.now() - _dateStart)`. A changed device clock or a suspended tab cannot hide lost time. This matches "a hidden tab keeps counting down".
- It ticks on a 1 s `setInterval` and also on `visibilitychange`, so a tab coming back to the front acts at once instead of on the next tick.
- On `pageshow` with `e.persisted` (page restored from the back/forward cache) it reloads, so the server's clock is read again. An inactivity page restored from bfcache would otherwise show a fresh client clock on a lapsed server record.
- The server decides; the client only posts at zero. Warnings are announced once each through `politeWarning` and `assertiveWarning` live regions, read from `x-ref` text so the copy lives in the template.

### 1.2 Server-side time-up window: `TIME_UP_LEAD` and `EXPIRY_GRACE`

`freedom_ls/form_engine/models.py:493-499` and `FormProgress.is_expired`, `in_grace`, `accepts_time_up` (`models.py:711-727`). A client "time up" post is believed from `TIME_UP_LEAD` (5 s) before the server expiry to `EXPIRY_GRACE` (10 s) after it. Any other post is believed only from the expiry on. `_save_page_and_complete` (`learner_interface/views.py:1277`) does the check on a `select_for_update` row inside `transaction.atomic()`.

Use for this spec: the client's "I reached zero" request should be checked against the server record with the same kind of lead window. The client clock and the throttled ping both lag, so the server must accept an exit a few seconds early and must refuse one that is clearly early. When it refuses, another tab or a late ping kept the learner active, and the client resets its clock.

### 1.3 `LastActiveMiddleware`: the throttled conditional write

`freedom_ls/accounts/middleware.py`, `LastActiveMiddleware` (registered at `config/settings_base.py:196`); field `User.last_active` (`accounts/models.py:129`, migration `accounts/migrations/0006_user_last_active.py`). The force-delete field the idea mentions is now built. It writes at most once per `config.LAST_ACTIVE_WRITE_SECONDS` with a guarded `QuerySet.update()`. The filter `last_active__lt=cutoff` makes concurrent requests idempotent, and `update()` skips `save()`, signals and `updated_at`.

Use for this spec: the ping's write to the rolling last-interaction row can be a single guarded `update()` (or `update_or_create` on first use) in the same style. The idea says this spec must not read or write `last_active`; only the technique carries over.

### 1.4 Sweeps for nobody-came-back cases

`freedom_ls/form_engine/sweeps.py` (`_expired_sittings`, run by `fls_run_housekeeping`) completes timed sittings whose learner never returned, using `_base_manager` because housekeeping has no site. The answers settle that a stale return records one auto exit lazily, at the next request. A sweep is not needed for that. Spec 5 (test disturbance) may want one for a learner who never comes back to a test, so the exit record should make a later sweep easy: store the time the exit took effect (last interaction + interval), not only the time it was observed.

### 1.5 Parent part lookup is per content, not per placement

`get_item_part(course, current_item)` (`freedom_ls/learner_interface/utils.py:439`) matches by `type(part_child) is type(current_item) and part_child.pk == current_item.pk`. For a topic placed in two parts it returns the first part, whichever placement the learner is on. The idea requires resolution per placement, so the resolver should match on the `ContentCollectionItem` pk (`part_item.pk == collection_item.pk`) instead of reusing `get_item_part` as is. It can keep the same in-memory walk over `live_collection_items`.

### 1.6 Gate placement

`_course_access_redirect` is now at `views.py:1317` and `_blocked_item_redirect` at `views.py:1440`. Player routes: `view_course_item` (1615), `form_start` (2180), `form_declaration` (2220), `form_fill_page` (2404), `course_form_complete` (2540), `course_finish` (3259), `form_submit_and_exit` (3357). `course_reference_topic` (2784) has its own `_reference_access_redirect` (2727) and stays outside the rule.

### 1.7 Exit message survives logout only through cookie storage

`MESSAGE_STORAGE` is not set in `config/`, so Django's default `FallbackStorage` is used: cookie first, session fallback. `logout()` flushes the session, so an "exited for inactivity" message added before logout survives only if it fits the cookie. A short message does. Messages render through `freedom_ls/base/templates/partials/messages.html` and the toast (`partials/_toast.html`). allauth's adapter `logout(request)` also adds its own "You have signed out." message. The spec should say whether the logout exit shows both or replaces allauth's. `ACCOUNT_ADAPTER` is `freedom_ls.accounts.allauth_account_adapter.AccountAdapter` (`settings_base.py:457`), so it can be overridden there.

## 2. External reference implementations

### 2.1 django-session-security (yourlabs): client detector plus server truth

Sources: https://github.com/yourlabs/django-session-security, `session_security/static/session_security/script.js` and `session_security/middleware.py`.

- Activity events: `mousemove`, `scroll`, `keyup`, `click`, `touchstart`, `touchend`, `touchmove` on `document`. The handler is throttled to once per second (`activity()` returns early within 1000 ms of `lastActivity`).
- Settings `WARN_AFTER` and `EXPIRE_AFTER` (both since last activity; the warning sits inside the expiry window, the same shape as the answers here). The client schedules one `setTimeout` to the next threshold rather than a fixed poll. It caps the delay at 2147483647 ms.
- Ping: a GET to the ping URL with `idleFor` (seconds since this tab's last activity). The server sets `last_activity = now - idleFor`, but only moves it forward, never back, and clamps negatives to 0 (`update_last_activity`). The response is the server's idle time. The client adopts it (`pong` sets `lastActivity = now - serverIdle`), so tabs stay in step through the server, with no localStorage.
- The server checks expiry before handling the ping, so a ping cannot revive a lapsed session. On lapse it calls `logout(request)` (`do_logout`, overridable).
- The client's expire step submits a logout form if one is on the page, or else redirects to `returnToUrl`, or else reloads. The server can force it by answering `'logout'` to a ping.
- `PASSIVE_URLS` / `PASSIVE_URL_NAMES` mark requests that must not count as activity (pollers).
- Weak points to avoid: the ping is a state-changing GET, and the countdown text is approximate (`distance % (1000 * expireAfter)`).

Take: (a) a ping that carries the client's idle seconds, with a forward-only, clamped server write; (b) check lapse before recording; (c) the ping answer gives the server's view and the client adopts it; (d) a passive list for requests that must not reset the clock. Use POST with the CSRF header, not GET.

### 2.2 django-auto-logout (bugov): server-only, page-load-timed

Sources: https://github.com/bugov/django-auto-logout (`middleware.py`, `context_processors.py`), https://pypi.org/project/django-auto-logout/.

- Any authenticated request counts as activity. The time is stored in the session under `django_auto_logout_last_request` as ISO 8601. `IDLE_TIME` lapsed means logout on the next request, with an optional `MESSAGE` through `django.contrib.messages`.
- On lapse it deletes the stored key and logs out, so the next request starts fresh. This is the "exit once, then fresh" behaviour in the answers.
- The optional client script (`REDIRECT_TO_LOGIN_IMMEDIATELY`) only times from page load. It has no DOM activity detection and no warning, then reloads so the server sees the lapse. Cross-tab sync is a lazy `localStorage` key `djalLogoutAt`, which a newer tab can overwrite with an earlier deadline.

Take: the delete-then-fresh semantics and the reload-to-let-the-server-decide fallback. Do not copy the no-interaction client: the regulation is about interaction, not requests.

### 2.3 Moodle `core/network`: ask the server before acting

Source: https://github.com/moodle/moodle/blob/main/public/lib/amd/src/network.js (web services `core_session_time_remaining`, `core_session_touch`).

- The client never computes remaining time itself. It polls `core_session_time_remaining`, schedules from the server value, and warns at `sessiontimeoutwarning` (default twice the poll interval).
- "Extend session" calls `core_session_touch`.
- Before showing "session expired" it asks the server again (`displaySessionExpired`), because another tab may have extended the session.
- Keepalive mode (`keepalive(freq, ...)`) on a connection failure warns once, then forces the learner to leave after a second failure.

Take: before the client exits at zero, it confirms with the server (the time-up post in 1.2 does this in one request). This covers the multi-tab case the rolling single record creates: tab A idle, tab B active.

### 2.4 react-idle-timer: the event list and prompt model

Sources: https://idletimer.dev, `src/utils/defaults.ts` in https://github.com/SupremeTechnopriest/react-idle-timer.

- `DEFAULT_EVENTS`: `mousemove`, `keydown`, `wheel`, `DOMMouseScroll`, `mousewheel`, `mousedown`, `touchstart`, `touchmove`, `MSPointerDown`, `MSPointerMove`, `visibilitychange`, `focus`.
- It has a prompt phase before idle (`promptBeforeIdle`), an event throttle, and cross-tab leader election.

For this spec, `visibilitychange` and `focus` must not count as interaction: switching back to the tab is not reading. Focus-loss detection is out of scope too. A modern equivalent of the rest is `pointermove`, `pointerdown`, `keydown`, `wheel`, `scroll` (capture, since scroll does not bubble from inner scrollers), and `touchstart`, all with `{passive: true}`.

### 2.5 Uncanny Toolkit Pro "Simple Course Timer" for LearnDash: the LMS precedent

Source: https://www.uncannyowl.com/?p=3409 (Simple Course Timer knowledge base article).

- An idle timeout with a default of 900 s. It can be overridden per lesson, topic and quiz, the same per-item override shape as front matter on Topic, Form and CoursePart.
- An "Are you still there?" popup with editable message and button labels.
- An "Enable Logout" option that logs out and redirects to an "Inactive Redirect" page, or the home page if none is set. This is the dashboard-or-logout choice.
- No time is tracked while the prompt is open or while logged out. This bears on spec 6: time between the warning opening and "I'm still here" is not active time.
- The vendor says it cannot enforce minimum time inside a lesson, which shows why spec 6 needs this spec's server record and not a client counter.

### 2.6 WCAG technique SCR16 (warning before a script time limit)

Source: https://www.w3.org/WAI/WCAG22/Techniques/client-side-script/SCR16. The warning must come at least 20 s before the limit, and one simple action resets it.

This spec's warning time is authored and has a 1 minute default. The validator should reject a warning shorter than 20 s and a warning not shorter than the interval. A dialog that opens with the learner already past zero is impossible under the settled timing.

## 3. Synthesis: what the references agree on, mapped to the settled answers

| Concern | References | Recommendation for the spec |
|---|---|---|
| Truth lives on the server | session-security, auto-logout, Moodle | The rolling record is the truth. The client timer only shows the warning and triggers the exit. |
| Check lapse, then record | session-security (`process_request` order), auto-logout (delete key on lapse) | The gate on each player route first asks whether `now > last_interaction + interval` for the record's placement rule. If so, it writes one exit record, clears or resets the rolling record (fresh start), and returns the exit. Otherwise it records this request as an interaction. |
| Ping carries the client's idle time | session-security `idleFor` | The ping sends seconds since the last real interaction. The server stores `max(stored, now - idle_for)`, clamped to `<= now`. A throttled ping then never makes the server think the learner left earlier than they did. |
| Throttle | session-security (1 s handler), react-idle-timer `eventsThrottle` | Leading and trailing throttle on pings, at most one per a quarter of the interval (idea). Trailing matters: with a leading-only throttle the server can lag a real interaction by a full throttle window and exit a learner the client still counts as active. Also flush a pending ping when the warning opens. |
| Client confirms before exiting | Moodle `displaySessionExpired`, FLS `accepts_time_up` | At zero, POST to a single exit endpoint. The server accepts if `now >= last + interval - LEAD` and returns the exit URL (dashboard, or log out and then login). Otherwise it returns the remaining time and the client resets. This one request handles multi-tab and late pings. |
| Logout mechanics | session-security submits a logout form | Let the server endpoint log out (allauth adapter `logout`) and add the message, then redirect. That avoids a second client POST to `account_logout` and keeps the message under one owner. |
| Passive requests | session-security `PASSIVE_URLS` | Only player page loads and pings count as interactions. The notification poller (`panel_framework/static/panel_framework/js/shell-components.js`, `visibilityPoller`) and any other background request must not touch the record. Place the gate in the player views, not middleware (idea), so this falls out naturally. |
| Hidden tab, sleep, bfcache | FLS `examCountdown` | Copy its `max(performance, Date)` elapsed time, the `visibilitychange` tick and the `pageshow` reload. |
| Warning UX | SCR16, Uncanny | Use a native `<dialog>` opened with `showModal()` (focus trap and Escape for free; Escape should count as "I'm still here", not dismiss silently). Show a live countdown, announced at open through an assertive live region rather than every second. The "I'm still here" button resets the clock and sends a ping at once. |
| Exit record | Uncanny (logs), FLS `CompletionReason.TIME_EXPIRED` | One append-only row per auto exit: learner, site, course, placement, `last_interaction_at`, `exited_at` (`last + interval`), `observed_at`, exit type, and how it was observed (client at zero, or stale return). Spec 5 reads it; spec 6 can exclude warning time. |

## 4. Gaps the references do not settle (for the spec to decide)

- Moving between pages carries the clock over (answer 3). When the learner moves from an enforced page to an unenforced one, does the record stop counting? The references have one site-wide rule, so they do not say. Recommend: only enforced pages are gated, and a request on an unenforced player page still records an interaction. A learner who leaves an enforced page for the dashboard and comes back is checked against that page's interval.
- Which interval applies to a stale return: the rule of the page in the record, or the rule of the page being requested? Recommend the record's page, since that is where the learner went idle, and store the resolved interval on the record at write time so a later front matter change does not rewrite history.
- HTMX requests inside the player (answer saves, revision feedback) come from clicks, so they are interactions. Recommend that the client detector's events cover them and the server does not count HTMX requests separately.

## Sources

- https://github.com/yourlabs/django-session-security (script.js, middleware.py)
- https://github.com/bugov/django-auto-logout and https://pypi.org/project/django-auto-logout/
- https://github.com/moodle/moodle/blob/main/public/lib/amd/src/network.js
- https://idletimer.dev and https://github.com/SupremeTechnopriest/react-idle-timer (src/utils/defaults.ts)
- https://www.uncannyowl.com/?p=3409
- https://www.w3.org/WAI/WCAG22/Techniques/client-side-script/SCR16

status: ok
