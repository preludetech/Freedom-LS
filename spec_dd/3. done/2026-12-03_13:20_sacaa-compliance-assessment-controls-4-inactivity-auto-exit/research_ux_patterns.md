# Research: UX patterns for inactivity auto exit

Topic: what an idle-timeout warning, countdown and exit usually look like, and what the codebase already has to build them from. This builds on `spec_dd/1. next/sacaa-compliance-assessment-controls/research_learning_time_and_inactivity.md` (section 5) and `research_regulation_and_prior_art.md` (WCAG 2.2.1, section 4), which it does not repeat. The settled answers in `answers.md` apply throughout: the warning is the last part of the interval, there is one rolling last-interaction record per learner, a stale return records one exit and then starts fresh, and every exit leaves an audit record.

Labels: (w) web-sourced practice, (c) codebase fact, (r) recommendation.

## 1. The common pattern, as published design systems describe it

Every public pattern found has the same shape. An idle period runs first, then a modal warning with a countdown and one primary "stay" action, then a redirect at zero to a page that explains what happened.

- (w) USWDS modal: "Your session will end soon." with "Yes, stay signed in" and "Sign out". It is a forced-action modal (`data-force-action`) with no X close button, because the user "shouldn't be able to dismiss the modal without a selection". An expiring session is the stated exception to the rule that users open modals themselves. Initial focus goes to the first footer button. https://designsystem.digital.gov/components/modal/
- (w) GOV.UK backlog research (issue 104):
  - Signed-in wording: "For your security, we will sign you out of this service in 5 minutes."
  - Avoid the words "timed out", "session" and "inactivity".
  - Users "dismiss / acknowledge the timeout quickly without reading the content" and "were often unaware of the secondary option". Commenters argued for one primary action.
  - Telling users about the timeout up front made some read a 30-minute idle timeout as a 30-minute limit on the task.
  - https://github.com/alphagov/govuk-design-system-backlog/issues/104
- (w) Home Office: warn with at least 2 minutes to act. Count down in minutes, then every 20 seconds in the last minute, through `aria-live="polite"`. Use a level 2 heading. Say whether progress is saved. After a timeout, send the user to a timeout page that explains what happened. A signed-in user gets "Sign back in" and, where it makes sense, a return to the page they were on. Esc or the back button closes the modal and resets the timer. Research with assistive technology users found a modal alerted them faster than a separate warning page. https://design.homeoffice.gov.uk/design-system/patterns/help-users-to/manage-service-timing-out
- (w) ONS timeout modal: the modal opens at least 60 seconds before expiry. One button ("Continue survey"), and closing the modal also counts as activity. The server holds the expiry (`expires_at`). Activity sends a `PATCH`, throttled to one a minute. The client sends a `GET` before the modal opens and every 20 seconds while it is open, and restarts against the new time if another tab moved it. A non-200 reply is treated as expired. At zero the modal shows "You are being signed out." and redirects. https://service-manual.ons.gov.uk/design-system/components/timeout-modal
- (w) Tetralogical: move focus into the dialog so assistive tech announces it. Reset the timer on mouse movement or keyboard use, not only on page loads. Keep defaults generous. https://tetralogical.com/blog/2022/03/07/session-timeouts/
- (w) Moodle 3.8+: a "No recent activity" modal with "Extend session", followed by a "Session expired" modal (MDLQA-15967, https://tracker-old.moodle.org/browse/MDLQA-15967). A tracker complaint (MDL-67569, https://tracker-old.moodle.org/browse/MDL-67569, not fetched, from the search summary only) says a learner returning after a long absence can still see "No recent activity" offering an extend when the session has already gone.
- (w) Idle-timer libraries (react-idle-timer): a default event list that includes `visibilitychange`, a 200 ms event throttle, and an optional `crossTab` sync over `BroadcastChannel` or a `localStorage` key. https://classic.yarnpkg.com/en/package/react-idle-timer

How this spec differs from those patterns: the regulation exits the learner at a fixed 2 min 30 s, and the warning is the last 60 seconds of that. That is far shorter than the 20 to 30 minutes GOV.UK suggests. The "a modal with at least 2 minutes to act" advice cannot hold, so the WCAG 2.2.1 floor is what applies: a warning, at least 20 seconds, and a simple action (section 4).

## 2. Accessible countdown inside the dialog

Sources agree on the rules below and disagree on how often to announce. (w)

- Use `role="alertdialog"` (or a native `<dialog>` opened with `showModal()`) with `aria-labelledby` set to the heading and `aria-describedby` set to the message. WebAIM thread: https://webaim.org/discussion/mail_message?id=37224
- Never announce every second. ONS hides the visible timer (`aria-hidden`) and announces a separate visually hidden `role="status"` paragraph every 15 seconds. GOV.UK used every 15 seconds. HMRC announced once a minute, every 20 seconds in the last minute, then every 10 seconds in the last 30 seconds. digitala11y suggests polite about every 10 seconds, then assertive in the last 5 to 10 seconds (https://www.digitala11y.com/?p=24869).
- MDN: `role="alert"` is assertive. Use `polite` or `status` for less urgent updates. https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/alert_role
- WCAG 2.2.6 Timeouts (AAA): "Users are warned of the duration of any user inactivity that could cause data loss". The warning goes "once at the beginning of the related task or process and not at each step". https://www.w3.org/WAI/WCAG22/Understanding/timeouts.html

(c) FLS already has an announcement policy for the quiz timer that fits the sources:
- `freedom_ls/learner_interface/templates/learner_interface/course_form_page.html:198-205` uses a visible `<span role="timer" aria-label="Time left">` with the comment "Not a live region: a ticking announcement every second would drown the page."
- Lines `236-262` hold two warning callouts and two empty `sr-only` live regions, one polite and one assertive. The `examCountdown` component writes into each once (`_warn`, `_copy`).

(r) Reuse that policy in the inactivity dialog:
- The visible `role="timer"` is not live.
- The dialog's opening is the first announcement. A native modal dialog with focus on the button reads the heading and the description, and the description states the time left.
- One more assertive announcement around 20 seconds left. No per-second speech.
- The spec should name the announcement points, so QA can check them.

## 3. Dialog behaviour

(r) For the spec's dialog section:
- Native `<dialog>` with `showModal()`. FLS precedent is `contentLightbox` (`freedom_ls/content_engine/static/content_engine/js/alpine-components.js:67-100`): `showModal()` gives the focus trap, Escape, an inert background and focus restore. It adds its own scroll lock, because `showModal()` does not stop the background scrolling, and it listens to the native `close` event, because Escape never calls `close()`.
- The older `makeConfirmDialog` (`learner_interface/static/learner_interface/js/alpine-components.js:177-250`) and `withdrawDialog` (`course_applications/static/course_applications/js/alpine-components.js:36`) are hand-built `x-show` panels with a manual focus trap. They are not the model for a dialog that opens itself.
- One primary button, "I'm still here" (fixed by the idea). Add no secondary "Sign out" or "Leave": GOV.UK research found people miss the secondary action, and the learner can leave through the normal header controls anyway.
- Escape and backdrop clicks: Home Office and ONS treat closing as activity. Pressing Escape is a key press, which already counts as an interaction under the idea's recommended set. So the simplest consistent rule is that a native `cancel` (Escape) closes the dialog and resets the clock, exactly like the button. Don't block Escape the way USWDS's forced-action modal does: blocking it adds code and gains nothing, because the key press resets the clock either way.
- Focus starts on "I'm still here", as in USWDS 3.14. After closing, focus goes back to where it was. Native `showModal()` and `close()` do this when the dialog was not opened from a trigger, but the spec should still check that focus does not land on `<body>`.
- The page behind the dialog is inert while it is open. Pointer movement over the backdrop and scrolling still reach `document`, so they still count as interaction. The spec should say whether movement over the backdrop closes the dialog. (r) It should: any interaction resets the clock and so closes the dialog, which matches the settled "any interaction resets the clock". It also means a learner who is still at the screen never has to find the button.
- At zero, follow ONS: swap the body for a one-line "Taking you to your dashboard." or "Signing you out." (`aria-live` via the dialog's described text), then navigate. This covers the gap while the request is in flight.
- Use one dialog for every placement. Render it in `_course_base.html` and in `_exam_runner_base.html`, because the runner overrides the body block wholesale (`_exam_runner_base.html:15`). Render it only when the resolved rule is on. Pass the timing as `data-*` attributes (CSP build), as `examCountdown` takes `data-remaining-seconds`.

## 4. Timing, clocks and the returning learner

- (c) `examCountdown` (`learner_interface/static/learner_interface/js/alpine-components.js:448-560`) is a better precedent than the toast cited in the idea:
  - It counts from a server-supplied `data-remaining-seconds`.
  - It takes the larger of the `performance.now()` and `Date.now()` deltas, "so neither a changed device clock nor a suspended tab hides lost time".
  - It calls `tick()` again on `visibilitychange` and on `pageshow`.
  - It reloads a page restored from the back/forward cache (`e.persisted`) so the server clock is read again.
  - (r) Copy all of these. The bfcache reload matters: a learner who presses Back onto an enforced page must be checked by the server again, not shown a stale dialog.
- (r) The server hands out time as seconds remaining, not as an absolute deadline. That keeps the countdown immune to device clock skew, which is why the quiz does it.
- (r) Waking from sleep, or returning to a hidden tab, after the deadline has passed: exit at once, without opening the dialog. Offering "I'm still here" when it is already too late is the Moodle MDL-67569 complaint, and the server would refuse the ping anyway under the "stale return records one exit" answer. If the deadline is still ahead but the warning point is past, open the dialog with the real time left, not a fresh 60 seconds.
- (r) "I'm still here" pings the server at once, never throttled. The server is the authority, so a throttled ping could leave the server record older than the client believes. The idea's throttle (at most once per quarter interval) suits passive events only. The ping reply should return the new seconds remaining, and the client re-arms from that value, as ONS restarts against `expires_at`.
- (r) Warning-time validation in front matter: WCAG 2.2.1 needs at least 20 seconds to respond (https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html). The offline validator and the pydantic schema should reject a warning under 20 seconds, and a warning that is not shorter than the interval. Otherwise there is no idle stretch before the dialog opens, and a warning of the full interval opens it on page load.

## 5. Several tabs

(c) With one rolling record per learner (answers.md), activity in tab A refreshes the record that tab B is judged by. Tab B's client timer does not know this. If B's dialog reaches zero and its exit is logout, B logs out A as well, while the learner is working in A.

(r) Follow the ONS pattern, which costs one request: before acting at zero, the client re-reads the server's seconds remaining. If the server says the learner was active elsewhere, close the dialog and re-arm. An optional addition is a `BroadcastChannel` on the client, as react-idle-timer's `crossTab` does, so tabs reset each other without a round trip. It is an optimisation only, because the server read is the correctness check. The spec should state the rule plainly: "activity in any tab of the same learner keeps every tab alive." That is what the rolling record already implies.

## 6. The exit itself and the message afterwards

- (c) Logout is allauth's POST (`freedom_ls/base/templates/partials/logout_button.html`). allauth's logout view adds its own "You have signed out." message. `MESSAGE_STORAGE` is not set (`config/settings_base.py`), so Django's default `FallbackStorage` (cookie, then session) is in use.
- (r) The client should not post to allauth's logout or navigate straight to the dashboard. It should post to one auto-exit endpoint owned by this spec. That endpoint writes the exit audit record (answers.md), applies the configured exit (calls `logout()`, or not), adds the inactivity message and redirects. The server-side stale-return path calls the same code. Then the audit row, the wording and the destination are the same whether the client or the server caught the lapse, and `-5-test-disturbance` has one place to hook.
- (c) Toasts are the wrong carrier for the inactivity message. `toast._durationFor` (`freedom_ls/base/static/base/js/alpine-components.js:344-348`) hides info and success after 5 s and warning after 7 s. The pause only happens on window `blur`. An auto exit happens when the learner is away, so the dashboard or login page loads in a focused window with nobody watching, and the toast is gone before they return. Error toasts persist, but this is not an error.
- (r) Show a persistent in-page `c-callout` (`freedom_ls/base/templates/cotton/callout.html`) at the top of the dashboard (`learner_interface/templates/learner_interface/dashboard.html`) and the login page (`freedom_ls/base/templates/account/login.html`). Set it from a one-shot session or message flag, and clear it once shown. On login, a logout flushes the session, so the flag must be written after `logout()` (into the new session or a message), or carried in a `?reason=` parameter on the redirect. Follow Home Office and GOV.UK: the message says what happened and offers the way back. Example in the house voice (`.claude/skills/brand-guidelines/voice.md`: name the problem, suggest the fix, no blame):
  - Dashboard: "You were away from *Topic title* for 2 minutes 30 seconds, so we brought you back to your dashboard. Pick up where you left off from the course." plus a link to the item. `CourseProgress.last_accessed_item` already gives resume (`learner_progress/models.py:153`).
  - Login: "You were signed out because there was no activity for 2 minutes 30 seconds. Sign in to carry on." The UI already says "Sign Out" (`logout_button.html`), so the copy should say "signed out", not "logged out".
  - Avoid "session", "timed out" and "inactivity" in learner copy, per the GOV.UK findings.
- (r) Return-to-page after sign-in: Home Office returns the user to the page they were on "where it makes sense". allauth honours `?next=`. Returning to the exited page is safe, because the server restarts the clock fresh on the next visit (answers.md), but for a test the attempt's fate belongs to `-5`. Recommend `next` points to the course detail page, not the item, so this spec does not decide test behaviour.

## 7. Telling the learner before the clock starts

- (w) WCAG 2.2.6 (AAA) wants the inactivity duration stated once at the start. GOV.UK and Home Office research found that up-front notices caused anxiety and were misread as a task time limit.
- (r) Make this an explicit spec decision. A low-key, one-time line on an enforced page, such as "This page closes if there's no activity for 2 minutes 30 seconds", meets 2.2.6 and suits a regulated course, where the learner should know the rule. Show it in muted page text or the item header, not in a callout, and don't repeat it on every form page. If the spec leaves it out, it should say so.

## 8. Interactions with existing page behaviour

- (c) The exam runner's `beforeunload` guard (`examRunner`, `learner_interface/static/learner_interface/js/alpine-components.js:112-163`) fires when `runnerDirty` is true and `runnerNavigating` is false. Both are module-local `let`s near line 20 of that file. A programmatic exit by form submit or `location.assign` on a dirty quiz page would raise "Leave site?". That blocks the exit and leaves the learner on the page past the deadline. (r) The inactivity component must set `runnerNavigating = true` before it navigates. In practice it should live in the same file, or that flag needs a shared setter. The spec should name this as a requirement.
- (c) Form pages save answers only on Next or submit. There is no autosave; the `hx-post` uses are file uploads only (`form_engine/templates/form_engine/inputs/file_upload.html:27`). An auto exit on a form page loses that page's unsaved answers. (r) The dialog copy must not promise "your progress is saved" on form pages. GOV.UK and Home Office both say to state what is and is not saved. Either use neutral copy ("Answers on this page that you have not saved will be lost"), or vary the copy by page type. What a test attempt does belongs to `-5`.
- (c) `examCountdown` and an inactivity dialog can both run on a timed quiz page. (r) They should not share a live region or step on each other's announcements. The inactivity dialog is modal, so it naturally takes over speech while it is open.
- (r) When the dialog opens, close any open sidebar or overlay `<dialog>` (`_base_interface.html:219-245`), or stack correctly on top of it. Both use the top layer, and the last `showModal()` wins. QA should cover mobile with the outline panel open.

## 9. Recommendations to carry into the spec

1. One native `<dialog>` per enforced page with a single "I'm still here" button. Escape, the button and any interaction all close it and reset the clock. Focus starts on the button.
2. A visible `role="timer"` that is not live. The dialog's opening announces the time left, plus one assertive announcement near 20 seconds.
3. Copy `examCountdown`'s clock handling: server seconds remaining, the max of `performance.now()` and `Date.now()` deltas, a re-tick on `visibilitychange`, and a reload on a bfcache `pageshow`.
4. Waking after the deadline exits at once, with no dialog.
5. "I'm still here" pings the server unthrottled. Passive events ping throttled. Every ping reply carries the new seconds remaining.
6. Re-read the server before acting at zero, so another tab's activity is honoured. `BroadcastChannel` is optional.
7. One server-side auto-exit endpoint and function, shared by the client at zero and the server's stale-return check. It writes the audit row, applies the exit and sets a one-shot message.
8. A persistent callout, not a toast, on the dashboard and login page. Plain copy that says "signed out", not "session" or "inactivity", with a resume link.
9. Validate the warning at 20 seconds or more and shorter than the interval.
10. Bypass the `beforeunload` guard on exit, and make no "saved" promise on form pages.
11. Decide explicitly whether to show a one-time "this page closes after N of no activity" line (WCAG 2.2.6).

status: ok
