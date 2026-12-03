# Research: known complaints about inactivity timeouts

Question: what do users commonly complain about with inactivity auto exit, and what does that mean for this spec?

This builds on `spec_dd/1. next/sacaa-compliance-assessment-controls/research_learning_time_and_inactivity.md` (codebase seams) and `research_regulation_and_prior_art.md` (WCAG 2.2.1, regulation source). It does not repeat them. Labels: (w) web source, (c) codebase, (i) inference.

## 1. "I was watching the video and it logged me out"

The complaint that comes up most often: passive media counts as idle.

- (w) Brightspace (D2L) says outright that "passive activity, such as watching videos without interacting" and "scrolling through a page" do not extend the session. It also lists "Video playback and interaction may not extend a user's session" as a known issue under investigation, and it tells students not to rely on long videos to stay signed in. https://services.saintpaul.edu/TDClient/117/Portal/KB/PrintArticle?ID=9147
- (w) On the Oracle community, a learner reports that the system treats them as idle while they watch trainings and then times out, so they lose progress. https://community.oracle.com/customerconnect/discussion/730478/system-goes-on-sleep-mode-during-video-trainings
- (w) Browsers block activity signals from cross-origin iframes by design. A parent page gets no mousemove or keydown while the pointer or focus is inside a YouTube iframe. https://bugzilla.mozilla.org/show_bug.cgi?id=1084121 , https://www.sitepoint.com/community/t/tracking-youtube-clicks-on-embedded-video/355054
- (c) FLS content embeds cross-origin iframes. `freedom_ls/content_engine/templates/cotton/youtube.html` embeds `youtube.com/embed/...`, and `cotton/pdf-embed.html` uses an `<iframe>`. A learner who clicks into a YouTube player or scrolls inside a PDF iframe produces no events on the parent document, so the detector sees them as idle. With a 2.5-minute interval, almost any video would trip the warning.
- (i) Recommendation. The spec should state what happens on a page that holds media. Options:
  - (a) Accept it. The warning dialog appears over the video, and "I'm still here" is the interaction. This matches the regulation's "regulate interaction" literally, and it is the cheapest option.
  - (b) Treat the iframe gaining focus (`window` `blur` while `document.activeElement` is an `IFRAME`) as one interaction.
  - (c) Count playing native `<audio>` (the `audio`, `audio-clip` and `audio-reveal` components) as interaction.

  Recommend (a), with the warning dialog clearly reachable over a playing video. A fullscreen YouTube player hides a parent-page `<dialog>`, so the learner can be exited mid-video without seeing the warning. Name this as a known limitation, or exit fullscreen (`document.exitFullscreen()`) when the warning opens. Whatever is chosen, write it down. "Watching counts as idle" is the complaint learners will raise first, and support needs a stated answer.

## 2. Lost work on exit

Learners object to losing typed input far more than to the timeout itself.

- (w) Moodle's docs warn that a learner logged out during a quiz may lose answers, and that is why sites set long timeouts. Moodle now ships a keepalive plugin that checks for unsent input before the session ends. https://docs.moodle.org/en/Session_handling , https://moodle.org/plugins/local_session_keepalive
- (w) King's College: students lost time and work during exams through a 30-minute inactivity logout. Logging in again in a second window ended the first session, so unsaved answers did not submit. https://help.kings.edu/hc/en-us/articles/1500003265001-Taking-an-Online-Exam
- (w) Articulate forum: firefighter learners were dropped by the LMS after going out on a call and lost their progress. https://community.articulate.com/discussions/discuss/progress-lost/537045/replies/537046
- (w) GOV.UK / Home Office user research: users "hoped input would be saved even after a timeout" and expected to return to the page they left. https://design.homeoffice.gov.uk/design-system/patterns/help-users-to/manage-service-timing-out
- (c) Form answers are saved only when a page is submitted. `examRunnerForm` tracks unsaved edits through `runnerDirty` (`freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js:16-20`). An auto exit on a form fill page throws away answers typed on that page since the last Next. Typing counts as interaction, so this hits a learner who answered, then stopped to think or read. A long reading question with a 2.5-minute interval makes that likely.
- (i) Recommendation. The spec should say, for each enforced page type, what happens to unsaved input at exit. For form fill pages the cheapest honest options are to discard it and say so in the warning dialog ("Answers on this page that you have not saved will be lost"), or to submit the page's answers as part of the exit. Saving the answers interacts with `-5-test-disturbance`, which owns the attempt. This spec should at least make sure the exit does not hang (section 3), and leave saving to `-5` unless the user decides otherwise. Topic pages hold no input, so nothing is lost there.

## 3. The exit is blocked by the "leave site?" prompt

(c) This one is specific to the codebase. `examRunner` adds a `beforeunload` guard that calls `e.preventDefault()` whenever `runnerDirty && !runnerNavigating` (`learner_interface/static/learner_interface/js/alpine-components.js:117-124`). `runnerNavigating` is set only by a capture-phase `submit` event or a click on `a[href]` (`:131-141`). Neither `location.assign(dashboard)` nor `HTMLFormElement.submit()` (which fires no submit event, as the comment at `:136-137` notes) sets the flag. If the auto exit navigates by either path on a form page the learner has edited, the browser shows a native "Leave site?" prompt. The learner is away, so nobody answers it and the exit never happens. That is the same bypass as JS off, but created by the platform itself.

- `runnerNavigating` and `runnerDirty` are closure variables inside one `alpine:init` callback, so a new component in another file cannot reach them.
- Recommendation. The spec should require that the auto exit bypasses the unload guard. Do it with `form.requestSubmit()` for the logout POST (it fires a submit event, which the capture handler sees), or expose a shared "deliberate navigation" hook that both components use. Either way, add a browser test: a dirty form page reaches its exit with no dialog. The server gate (next request after the interval) is still the backstop, but only if some request arrives.

## 4. Several tabs open

- (w) Out of the box, idle timeouts are per tab. Activity in one tab does not reset another, so a learner active in tab A is warned or logged out by idle tab B. The usual fix is to broadcast activity and exit across tabs with `BroadcastChannel` or `localStorage` `storage` events. https://abp.io/support/questions/10079/Handle-Idle-Session-Timeout-in-multiple-Tabs , https://dev.to/highflyer910/the-multi-tab-logout-problem-nobody-warned-you-about-2jil
- (w) An OpenShift bug shows the reverse failure: an idle tab expired the session for active tabs. https://issues.redhat.com/browse/OCPBUGS-34387
- (w) The GOV.UK pattern says its guidance "does not cover multiple open tabs". The topic is under-specified in most guidance. https://design.homeoffice.gov.uk/design-system/patterns/help-users-to/manage-service-timing-out
- (i) The user's answer picks one rolling record per learner holding page, placement and time. Two tabs therefore fight over one row. Tab A's ping sets the page to A, tab B's ping sets it to B. If the server checks the interval against "the page on the record", an idle tab can exit a learner who is active elsewhere, or an active tab can keep an idle enforced page alive. The spec must state the rule. Recommendation: the server clock is learner-wide (any ping from any enforced page resets it), which matches "moving between pages carries the clock over". The client exit should be local to the tab, but a logout ends the session for every tab, so the other tabs' next request sends them to login. Say this plainly rather than build cross-tab sync, which is not requested. Also say which exit wins when two tabs carry different exits (dashboard versus logout). The record holds one page, so it is the rule of the last page pinged.

## 5. Background tabs, sleep and mobile

- (w) Chrome throttles timers in hidden tabs: to at most once per second straight away, and to once per minute under intensive throttling after the tab has been hidden for some minutes. Chained timers in a background page can fire up to a minute late. https://developer.chrome.com/blog/timer-throttling-in-chrome-88
- (i) A hidden tab "keeps counting down" (settled), but its `setTimeout` may fire up to about 60 seconds late, and on mobile it may not fire at all (iOS freezes background pages). The `Date.now()` delta pattern stops drift in the displayed number, but it cannot force the exit to run on time. Recommendation:
  - On `visibilitychange` to visible, and on `pageshow`, recompute the remaining time from the last interaction timestamp, and exit at once if it is past zero.
  - Treat the server gate as the guarantee, and accept that the client exit can be late while hidden.
  - Do not let the visibility change itself count as an interaction. Otherwise switching back to a stale tab would reset the clock before the exit runs.
- (c) bfcache. `examRunnerForm` already handles `pageshow` for bfcache restores (`alpine-components.js:330-339`), so the precedent is in the codebase. After a dashboard exit, the back button can restore the enforced page from bfcache with its Alpine state frozen and no server request. Recommendation: the new component listens for `pageshow` with `event.persisted` and re-checks the remaining time (exit at once if lapsed), or the enforced pages send `Cache-Control: no-store`, which keeps them out of bfcache in most browsers. Only `freedom_ls/api/viewsets.py:42` and `api_admin/admin.py:197` set `no_store` today.

## 6. The warning goes unseen or unheard

- (w) A countdown outside a live region never reaches screen reader users. The `timer` role defaults to `aria-live="off"`. Per-second updates flood the screen reader. https://tetralogical.com/blog/2022/03/07/session-timeouts/ , https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Roles/Timer_Role , https://docs.deque.com/issue-help/1.0.0/en/timeout-not-announced/
- (w) GOV.UK pattern, tested with users: show the warning when there are at least 2 minutes left. Count down in minutes, then in 20-second steps in the last minute, for both the visible text and the `aria-live="polite"` announcement. Esc and the primary button both extend. Return focus to where it was on close. Do not limit how many times the learner can extend. Users often dismiss the dialog without reading it. Warning about the timeout in advance "caused confusion and anxiety", because users read it as a time limit on the task. https://design.homeoffice.gov.uk/design-system/patterns/help-users-to/manage-service-timing-out
- (w) WCAG 2.2.1 needs at least 20 seconds to extend. The settled default is 60 seconds, which meets it, but an author can set any warning time, so the schema should reject a warning shorter than 20 seconds. WCAG 2.2.6 (AAA) wants users told up front how long inactivity can last before data is lost. https://www.w3.org/WAI/WCAG21/Understanding/timeouts.html
- (i) Recommendations for the spec:
  - The visible countdown can tick every second, but the live region should announce on a coarser schedule: on open, then every 20 seconds, then at 10 seconds.
  - Escape on the native `<dialog>` fires `cancel`. Treat it as "I'm still here", not as a dismissal that leaves the clock running.
  - Validate that the warning time is at least 20 seconds and shorter than the interval.
  - Show a short inline note on an enforced page ("this page signs you out after 2 min 30 s without activity"). Word it so it does not read as a time limit on the task.
- (c) The countdown pattern to copy is the toast's `_remainingMs` with `Date.now()` deltas (`freedom_ls/base/static/base/js/alpine-components.js:250-370`). It already has the timing logic. Its announcement cadence needs designing separately.

## 7. "Why was I logged out?" with no explanation

- (w) Adobe and Articulate threads: learners did not know the LMS had logged them out. The course kept running and later saves failed silently. https://community.adobe.com/questions-567/captivate-course-timing-out-of-lms-243894 , https://community.articulate.com/discussions/articulate-storyline/lms-timeout-with-storyline
- (w) GOV.UK: send the learner to a timeout page that says what happened and offers "Sign back in", and return them to where they were after sign-in.
- (i) The idea already recommends a message on the dashboard or login page. Two further points:
  - On the logout exit, carry `?next=` to the page they were on (the 403 template already does this with logout, `base/templates/403.html:17-18`). Otherwise they must find their place again.
  - The message has to survive the logout. Django's `logout()` flushes the session, so a `messages` entry added before logout is lost. Add the message after the logout (an allauth `user_logged_out` signal, or a query flag on the redirect target).

## 8. Background traffic counted as activity, or a heartbeat that never stops

- (w) Some LMSs count any page request as activity and others only count "real" actions. Brightspace counts a save and a page move but not repeated clicks. Learners cannot tell which is which, and that inconsistency is a complaint of its own. Over-broad counting is how timers get defeated. A public Firefox add-on, "360Training.com - Next Enable + No Timeout", exists to disable a mandated-training timer, and browser mouse-jiggler extensions advertise defeating idle detection. https://addons.mozilla.org/addon/browser-mouse-jiggler/ , https://addons.mozilla.org/mn/firefox/addon/360training-com-timer-disable/ , https://www.timedoctor.com/blog/how-to-detect-mouse-jiggler/
- (c) Learner pages run background requests that are not interactions. The notification bell badge polls through `visibilityPoller` (`freedom_ls/comms/static/comms/js/alpine-components.js:97-102`, loaded by `base/templates/_base.html:75`). If the server treated "any authenticated request" as activity, that poll would keep an idle learner alive whenever the tab is visible. Recommendation: the server record moves only on the explicit ping endpoint, never on page GETs, polls or HTMX partials. The spec should state this rule. The settled decision not to reuse the `User` last-active field already points this way.
- (i) A jiggler or auto-clicker extension will defeat any client detector. No LMS prevents this. The spec should say it is out of scope rather than imply the rule proves attention.

## 9. Server-side edge cases learners hit

- (i) Clock skew. The client cannot be trusted to report "when I last interacted". The server should stamp the ping with its own `timezone.now()`, so a skewed device clock neither extends nor shortens the interval.
- (i) Network lag at the boundary. A learner clicks "I'm still here" at 1 second left, the ping arrives late, and the next page load is refused. Recommendation: allow a small grace margin on the server check (for example a few seconds, or one throttle period), and say so. Otherwise a slow mobile connection gets a learner exited who did respond.
- (i) Throttled pings and the server check. If pings are throttled to a quarter of the interval, the server's last-interaction time can lag the real one by up to that much. A learner who interacted at the last moment, inside the throttle window, would fail the server check. Recommendation: send a ping whenever the clock resets after the warning dialog has opened, and on the "I'm still here" click, regardless of throttle. The server check should allow for the throttle period.
- (i) Write volume. One rolling row per learner, updated at most once per throttle period, is cheap. Every ping also writes the page and placement, so a careless implementation that uses `save()` rather than `update()` will race with a second tab. A single `update_or_create` keyed on the learner is enough.

## Summary for the spec

Write each of these down as a decision:

1. Media and iframes count as idle (or name the exception). Handle fullscreen video hiding the dialog.
2. What happens to unsaved form answers at exit, and the warning text that says so.
3. The auto exit bypasses the `examRunner` `beforeunload` guard. Add a browser test for it.
4. The multi-tab rule: a learner-wide server clock, a per-tab client exit, and which exit wins.
5. On `visibilitychange` and bfcache `pageshow`, re-check and exit at once if lapsed. A visibility change is not an interaction.
6. Live-region cadence, Escape counts as "I'm still here", and validation that 20 s ≤ warning < interval.
7. The exit message survives logout, and the logout carries `?next=`.
8. Only the ping endpoint moves the record, never polls or page loads. Jigglers are out of scope.
9. The server stamps its own time, and the check allows a grace margin for network lag and the throttle period.

status: ok
