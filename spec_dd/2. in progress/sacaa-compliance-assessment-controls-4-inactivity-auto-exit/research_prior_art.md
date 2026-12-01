# Prior art: inactivity auto exit

Topic `prior_art`. Question: what has already been tried for this, here or elsewhere, and what happened?

This builds on `spec_dd/1. next/sacaa-compliance-assessment-controls/research_learning_time_and_inactivity.md` and `research_regulation_and_prior_art.md` and does not repeat them. Several things those files list as "in progress" or "not built" have since landed. Section 1 corrects them.

## 1. In this repo: what has changed since the effort research

### 1.1 `User.last_active` has shipped (force-delete, done 2026-11-26)

- Spec: `spec_dd/3. done/2026-11-26_10:19_sacaa-complianc-deletion-and-declaration-1-force-delete/`. The effort research calls it an idea with "no spec or code yet". That is out of date.
- Code: `LastActiveMiddleware` in `freedom_ls/accounts/middleware.py`. The field is `User.last_active` (`freedom_ls/accounts/models.py:129`, `editable=False`). The throttle setting is `LAST_ACTIVE_WRITE_SECONDS`, default 300 (`freedom_ls/accounts/config.py:14,24`).
- Pattern worth copying for the ping write. The middleware compares the value already loaded on `request.user` with a cutoff, then runs a conditional `update()`: `filter(pk=..).filter(Q(last_active__isnull=True) | Q(last_active__lt=cutoff)).update(...)`. It writes through `_base_manager`, because the request site may not be set yet. `update()` skips `save()`, so `updated_at` (the API sync cursor) and `post_save` receivers do not fire. A last-interaction write on every ping should take the same `update()` route, so it does not churn `updated_at` or set off signals.
- This confirms the idea's decision. That field moves on any signed-in request at most every 5 minutes, which is far too coarse for a 150 s rule, and any background request moves it. Keep it separate, as settled.
- Its research (`research_prior_art.md` item 10 in that folder) names `ApiKey.last_used_at` as the first throttle precedent.

### 1.2 The test time limit has shipped (spec 3, done 2026-11-27)

- Spec: `spec_dd/3. done/2026-11-27_07:24_sacaa-compliance-assessment-controls-3-test-time-limit/`. Its `research_prior_art.md` covers Moodle quiz timer history. That is not repeated here.
- **A countdown precedent now exists, and it is better than the toast pattern the idea cites.** `examCountdown` in `freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js:461-560`:
  - Elapsed time is `max(performance.now() delta, Date.now() delta)`, "so neither a changed device clock nor a suspended tab hides lost time".
  - It re-ticks on `visibilitychange` and on `pageshow`. A `pageshow` with `persisted` (a page restored from the back/forward cache) reloads the page, so the server decides.
  - The starting value comes from the server (`data-remaining-seconds`), never from a cached client value. This was the lesson of Moodle MDL-58926.
  - Warnings use live regions that exist at page load and are announced once when a threshold is crossed. A page that loads already past a threshold shows its warning silently.
  - The time-up action uses `form.submit()` and a module-level `runnerNavigating` flag that turns off the `beforeunload` guard.
  - Recommendation: build the inactivity dialog's countdown on this two-clock pattern rather than on the toast's `Date.now()`-only pattern (the idea cites the toast at `base/static/base/js/alpine-components.js:250-370`). The spec should also say how the two components behave together on a timed quiz page: both count, and whichever ends first wins.
- Server-side boundary helpers to mirror: `FormProgress.expires_at()`, `is_expired(now)`, `accepts_time_up(now)`, `TIME_UP_LEAD = 5 s`, `EXPIRY_GRACE = 10 s` (`freedom_ls/form_engine/models.py:496` onwards, about `:726`). One helper decides the boundary for every caller, so views, the client value and the sweep cannot disagree. A "has this learner's interval lapsed at `now`" helper on the new record should work the same way: strict `>`, as in `deadlines/consequences.py`.
- `CompletionReason` (`freedom_ls/form_engine/enums.py:51`) holds `LEARNER_SUBMITTED` and `TIME_EXPIRED` and is stored on `FormProgress.completion_reason`. Spec 5 adds the disturbance reason. This spec should not add a reason. It only exits.
- `complete_expired_sittings` (`freedom_ls/form_engine/sweeps.py`) is wired into `run_housekeeping_sweeps()` (`freedom_ls/deployment/housekeeping.py:26,293`). Spec 5 plans to reuse this sweep for "learners who never return". This spec does not need a sweep. A stale return is caught on the next request, per the answers. A learner who never returns gets no exit record, and that is acceptable for this spec.

### 1.3 Other in-repo facts

- An append-only audit log exists: `AuditLogEntry` in `freedom_ls/audit_log/models.py:73`. It is site-aware, `update()` and `delete()` raise `AppendOnlyError`, the only delete path is `prune_before`, and it has a `details` JSON field, `actor`, a generic `target` and `action`. It records changes made by people on educator screens. Weigh it against a dedicated exit model when deciding where the auto exit record goes (answers.md Q4):
  - For the audit log: it is already append-only and already retained.
  - Against: its actions are educator-facing changes, so it would fill the educator log with learner events. Spec 5 and spec 6 will want to query exits by learner and placement, and a typed model with an FK to `ContentCollectionItem` does that more cheaply than a generic target plus JSON.
  - Recommendation: use a dedicated site-aware model, made append-only the way `AuditLogEntry` is (no update path). Read `fls-dev:domain-glossary` before naming it.
- The relevant gates still exist, at shifted line numbers: `_course_access_redirect` at `freedom_ls/learner_interface/views.py:1317`, `_blocked_item_redirect` at `:1440` and `_form_start_gate` at `:2102`. The line numbers in the idea (`1203`, `1326`) are stale.
- `retire-removed-content-2` is now done (`spec_dd/3. done/2026-11-26_09:02_...`). The parallel-migration worry in the idea is gone. Its columns on `Topic`, `CoursePart` and `Form` are on `main`, so new migrations simply follow them.
- Nothing in `freedom_ls/` implements a heartbeat, an idle detector, a ping endpoint or `sendBeacon`. Grep for `idle|heartbeat|last_interaction|sendBeacon` over the Python, JS and HTML files: the only hits are worker liveness in `deployment/` and the `last_active` work above.

### 1.4 What the sibling specs expect from this signal (a tension to resolve in the spec)

- Spec 5 (`spec_dd/1. next/sacaa-compliance-assessment-controls-5-test-disturbance/idea.md:35-38`): "an open attempt with no recorded interaction for longer than a threshold has been disturbed". It also says leave-and-return is detected from this signal.
- Spec 6 (`.../-6-minimum-learning-time/idea.md:22,44`): it accumulates active seconds into a counter on each `TopicProgress`, capped per report at the signal's interval.
- The answers chose **one rolling record per learner** (page, placement and time; the clock carries over between pages). That record cannot answer either question after the fact. Once the learner moves to page B, the record no longer says when they left test page A, or how long they spent on A. Two shapes keep the answer and still serve both specs:
  1. The ping handler, when the placement changes, emits a hook or event that carries the previous placement and its last interaction time. Spec 6 credits seconds there and spec 5 checks for "left an open attempt" there.
  2. Spec 6 accumulates on every ping, crediting the delta since the record's previous time when the placement is unchanged.
- Recommendation: the spec should name the write function (one function, with the record locked or updated conditionally) as the single place later specs hook into. It should also state that the record holds only the latest state. Copy the `_base_manager` conditional-`update()` pattern from 1.1.

## 2. Elsewhere

### 2.1 Django packages

- **django-session-security** (yourlabs; the maintained fork is `django-session-security-continued`). Docs: https://django-session-security.readthedocs.io/en/latest/. PyPI: https://pypi.org/project/django-session-security-continued/.
  - Middleware stores the last activity in `request.session['_session_security']`. Every page load sets it to now, except URLs in `SESSION_SECURITY_PASSIVE_URLS`.
  - JS listens to mouse move, click, scroll and key press. It pings a `PingView` with `idleFor` (seconds since the last local activity). The server keeps whichever is more recent, the stored value or the reported one, and returns the server-wide idle time.
  - **Before showing the warning and before expiring, the client pings again**, so activity in another tab cancels the warning. `WARN_AFTER` and `EXPIRE_AFTER` are the two settings.
  - The ping itself is deliberately passive: an automated request must not count as activity.
  - Lessons for this spec:
    - (a) The ping must report client-observed interaction. A request arriving is not an interaction. This matches the idea's rule that "HTMX requests count only if they come from one of these".
    - (b) With one rolling record per learner (answers.md Q3), a second tab sends pings too. Before opening the dialog and before exiting, the client should re-read the server's last-interaction time and reset itself if it is newer. Otherwise a background tab logs the learner out of the tab they are using.
    - (c) Accepting a client-reported "idle for N seconds" lets a forged ping claim activity. The server can only bound this, by capping credit at the interval (spec 6 already plans this). It cannot prove presence.
- **django-auto-logout** (https://github.com/bugov/django-auto-logout). It has `IDLE_TIME`, `SESSION_TIME`, `MESSAGE` (shown through `django.contrib.messages` after the logout) and `REDIRECT_TO_LOGIN_IMMEDIATELY` (a client redirect fed by `seconds_until_idle_end`). By default the idle check runs only on the next request. This is the "server check on next request plus message on landing" shape the idea recommends, and it shows `django.contrib.messages` is the usual carrier for "you were exited for inactivity". One caveat: after a real logout, a message stored in the session is lost when `logout()` flushes the session. Set the message after logout (allauth's logout view adds its own "signed out" message the same way) or pass a query flag to the login page.
- **Devise timeoutable** (Rails), https://github.com/heartcombo/devise/blob/main/lib/devise/hooks/timeoutable.rb. It stores `last_request_at` in the warden session and checks `timedout?` before it updates the value. If the check fails, it signs out and throws `:warden, message: :timeout`, which becomes a flash message on the sign-in page. Requests flagged `devise.skip_trackable` do not refresh the timestamp. That is the same rule as passive URLs: check first, then refresh, and only real activity refreshes. Lesson: the gate must **check before it writes**. If a page load moves the record first, a stale return never exits. This is the "exit once, then fresh" rule in answers.md Q2.

### 2.2 Government design system timeout patterns (the warning dialog)

- MoJ "Timeout warning" component, experimental, https://design-patterns.service.justice.gov.uk/components/timeout-warning/. It is used by MOJ Forms: a 30-minute session per page, with the warning modal at 25 minutes and a 5-minute countdown.
  - Activity events: mouse move, mouse and touch press, click, keydown, keyup and page load. **Interaction is ignored while the dialog is open.** Only the button (or closing the dialog) extends the session. The server extend call is debounced by 3 s after the last interaction.
  - At zero, the learner is redirected after about 1 s to a timeout page that explains the session ended. Screen reader users hear a "redirecting" message first.
  - The time left is announced every 15 s, and the live region becomes assertive in the last 20 s.
  - Audit by User Vision (2023): extra text after the countdown was hidden from screen readers, which was rated a WCAG fail. Un-hiding it made the text repeat on every timer update. Recommended fix: keep the modal copy short enough that no extra text is needed.
  - Lesson for this spec: the idea says "any interaction resets the clock, including the button". The MoJ component does the opposite once the dialog is open: only the button counts. Ignoring interaction while the dialog is open is the more common and more accessible choice, because a stray mouse move then cannot silently dismiss a dialog a screen reader just announced. The spec should decide this explicitly.
- Home Office "Manage a service timing out", https://design.homeoffice.gov.uk/design-system/patterns/help-users-to/manage-service-timing-out. They A/B tested a modal against a warning page with 8 assistive technology users. With the modal, users noticed the timeout sooner. With the warning page, some screen readers read the page chrome first.
- DWP "Manage a session timeout", https://design-system.dwp.gov.uk/patterns/manage-a-session-timeout/design-notes. It is based on the HMRC Frontend timeout dialog. GOV.UK has the pattern only as an unpublished backlog item. Without JS, DWP shows a static banner instead of the modal. That suits this spec's server enforcement: without JS, the page could say "you will be exited if you are inactive for N minutes".
- The ONS timeout modal (https://service-manual.ons.gov.uk/design-system/components/timeout-modal) is based on the GDS prototype research.
- Recommendation for countdown announcements: announce at the dialog opening and at a coarse cadence, as the MoJ component does. Do not announce every second, which floods screen reader output. This fits the `examCountdown` live-region approach in 1.2.

### 2.3 Client idle libraries

- react-idle-timer (https://unpkg.com/react-idle-timer@4.5.0/README.md and the cross-tab docs at https://react-idle-timer-git-master-technopriest.vercel.app/docs/features/cross-tab):
  - `eventsThrottle` defaults to 200 ms, to keep `mousemove` cheap.
  - `promptBeforeIdle` sets the warning. While the prompt is open, all other events are ignored, which matches the MoJ behaviour.
  - Cross-tab sync uses BroadcastChannel with optional leader election.
  - v4 emitted events only on the leader tab by default. v5 changed to emitting on all tabs, a hint that leader-only behaviour surprised users.
  - Lesson: the reset should be cheap and throttled (a flag and a timestamp, no DOM work per `mousemove`). Same-browser tab sync can use `BroadcastChannel` with no dependency, but server re-read (2.1) also covers other devices and is enough on its own.

### 2.4 Browser timer throttling (why the server must hold the truth)

- Chrome 88 intensive throttling (https://developer.chrome.com/blog/timer-throttling-in-chrome-88). Once a page has been hidden for more than 5 minutes and has been silent for at least 30 s, chained timers (which includes `setInterval`) run once per minute. Since Chrome 57, a background page also gets a time budget after 10 s in the background. Pages playing audible audio are exempt.
- Consequences:
  - A hidden tab's client exit can fire up to about 60 s late, so the client is not the source of truth for the exit time. Recompute on `visibilitychange`, as `examCountdown` does.
  - Record the exit time as the **lapse instant** (last interaction plus interval), not the time the request arrived. This is the same lesson as Moodle MDL-54907 in the spec 3 research. Store both if the audit needs them.
  - When a hidden tab reaches zero, a `fetch` POST to logout may be delayed. The server gate covers that.

### 2.5 Known complaints: passive content counts as inactivity

- Absorb LMS documentation (https://support.absorblms.com/hc/en-us/articles/360022838433-Information-About-Automatic-Timeout-Logout-Settings-in-the-LMS): activity inside a lesson, such as watching a long video, does not refresh the LMS session, so learners see the timeout modal mid-video. Absorb's fix is to raise the timeout to as much as 240 minutes.
- Oracle community (https://community.oracle.com/customerconnect/discussion/730478/system-goes-on-sleep-mode-during-video-trainings): learners watching training videos were timed out and lost progress.
- A WordPress support thread (https://wordpress.org/support/?p=15361021) reports that fullscreen video viewers never saw the warning but were still logged out.
- Articulate threads (https://community.articulate.com/discussions/articulate-storyline/lms-timing-out-test-results-failed, https://community.articulate.com/discussions/articulate-storyline/best-way-to-keep-the-course-from-timing-out): a learner logged out mid-course lost the score and the completion. Authors worked around it with keep-alive pings or by splitting videos.
- Relevance: FLS topics hold `youtube`, `audio`, `audio-clip`, `audio-reveal` and `pdf-embed` cotton widgets (`content_engine/templates/cotton/`). A YouTube iframe swallows pointer and key events, so the parent page sees no interaction while the learner watches. Under a 150 s rule, any video longer than the interval will exit a learner who is watching. The spec must decide, in one of two ways:
  - (a) Media playback counts as interaction. Detecting it needs `play`/`timeupdate` on `<audio>`, and the YouTube IFrame API for YouTube.
  - (b) It does not, and authors must not combine the rule with long media. The authoring docs would then say so. This matches the regulation's literal "regulate interaction" reading.
  - In either case, a dialog that opens over fullscreen video is invisible (the WordPress report), so the spec should say what happens there.
- `pdf-embed` has the same problem: scrolling inside the PDF viewer iframe does not reach the parent page.

### 2.6 Moodle

- Moodle added its "extend session" warning in 3.8 (MDL-34498; UX review in MDL-65856, https://tracker-old.moodle.org/browse/MDL-65856). The warning opens at `sessiontimeout - sessiontimeoutwarning`, and an "session expired" dialog follows (MDLQA-17814, https://tracker-old.moodle.org/browse/MDLQA-17814).
  - Moodle's keepalive is the `core/network` AMD module, which polls the server on a timer.
  - MDL-74369 (https://tracker-old.moodle.org/browse/MDL-74369): the keepalive call was overloaded, both refreshing the session and checking connectivity. A slow or queued touch request then showed a false "network dropped" modal.
  - MDL-83243 (https://tracker-old.moodle.org/browse/MDL-83243): SCORM keepalive had to be aligned with the session timeout.
  - The `local_session_keepalive` plugin (https://github.com/moodle-an-hochschulen/moodle-local_session_keepalive) exists because timeouts lost learners' unsaved input.
  - Not opened in full; the summaries come from search results.
- Lessons:
  - Keep the ping's job single: record interaction, nothing else.
  - A failed or late ping must not be read as inactivity on the client. Only the server's record decides.
  - An auto exit throws away an unsaved runner page. On a form, spec 5 owns what happens to the attempt. This spec should still say whether the exit posts the open page, as spec 3's time-up does, or drops it.

### 2.7 WordPress Heartbeat (cost of pings)

- WordPress sends a heartbeat every 15 s on edit screens and every 60 s on the dashboard. On shared hosting this produced well-known `admin-ajax.php` load, and the standard advice is to raise the interval to 60 s (https://deliciousbrains.com/taming-the-heartbeat-api/).
- Trac #50305 (https://core.trac.wordpress.org/ticket/50305): the auth-check interval filter did nothing on the server side. Trac #44795: the interval stayed stuck at 15 s on some installs.
- Lessons:
  - Ping on interaction, throttled, as the idea recommends. Do not ping on a fixed timer: a fixed timer reports presence that did not happen, and it costs a request per tab per period even when idle.
  - Be deliberate about the throttle period. With a 150 s interval, a quarter-interval throttle (about 37 s) means at most about 4 writes per active learner per interval. Spec 6's credit cap needs to know this number.
  - The throttle must be leading-edge, so the first interaction after a quiet spell pings at once. A trailing-only throttle can leave the server record up to one throttle period behind the client at the moment of exit, and the server would exit a learner the client considers active. Add a small server tolerance (compare spec 3's `EXPIRY_GRACE`), or ping immediately when the "I'm still here" button is pressed.

## 3. Recommendations for the spec

1. Gate order is **check, then write**, as in Devise. The server reads the record, decides whether it is stale, records the exit and returns the configured exit, and only then refreshes the record. A page load that writes first would make a stale return impossible to see.
2. Only client-observed interaction moves the record, through the ping. The ping is not itself activity, and neither are polls or background HTMX (django-session-security's passive URLs, Devise's `skip_trackable`). Whether a full page load counts as an interaction needs an explicit decision. MoJ counts it. Counting it is simple and safe, as long as the gate checks before it writes.
3. Before opening the dialog and before exiting, the client re-reads the server time, so another tab's activity resets it. This follows from one rolling record per learner.
4. While the dialog is open, only "I'm still here" resets the clock (MoJ, react-idle-timer). This departs from the idea's "any interaction resets, including the button", so the spec should decide it explicitly.
5. Reuse `examCountdown`'s two-clock elapsed time, its `visibilitychange`/`pageshow` handling and its server-seeded remaining seconds. Announce the countdown in a live region at a coarse cadence.
6. Store the lapse instant (last interaction plus interval) on the exit record, beside the time the exit was detected.
7. Decide media (YouTube, audio, PDF iframes) explicitly. It is the most common complaint about idle timeouts in other LMSs.
8. Use a dedicated, append-only, site-aware exit model, not `AuditLogEntry`.
9. Write the rolling record with a conditional `update()` through the base manager (as `LastActiveMiddleware` does). Name its write function as the hook that specs 5 and 6 extend, and make sure a placement change hands them the previous placement's last time.
10. After a logout exit, add the "exited for inactivity" message after `logout()` has flushed the session, or carry it as a query flag.
11. Correct the stale line references and the "in progress" mentions in the idea: `views.py:1317` and `:1440`, `User.last_active` shipped, retire-removed-content shipped.

status: ok
