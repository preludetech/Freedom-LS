# Research: best practices for active learning time and minimum seat time

Scope: how e-learning systems measure active time, and how to enforce a minimum safely. Web sources were thin (search returned mostly unrelated idle-detection tools), so several points below are engineering judgement drawn from general practice and from the project research in `spec_dd/1. next/sacaa-compliance-assessment-controls/research_learning_time_and_inactivity.md`. Those are labelled "judgement". Project seams (`view_topic`, `_form_start_gate`, `get_content_status`) are not repeated here.

## 1. Server-side accrual from heartbeats

- Established pattern (SCORM `cmi.core.session_time`, xAPI/Moodle-style "time spent"): client-reported session time is untrusted and routinely wrong. Articulate users report that a course calling the LMS every second keeps the session alive and defeats idle time-out, which shows a naive heartbeat that fires regardless of user activity overstates time (https://community.articulate.com/discussions/articulate-storyline/storyline-360-courses-don-t-time-out-in-the-lms). Lesson: the heartbeat must fire only while the detector says the learner is active.
- Judgement, best practice: the client sends a heartbeat, not a duration. The server computes the credit itself from its own clock: `credit = min(now - last_heartbeat_at, MAX_CREDIT)`, then stores `last_heartbeat_at = now`. The client never says "I spent N seconds".
- Cap per report at the signal interval plus a small grace (for example 1.5x interval). If a gap exceeds the cap, credit only the cap. Missed beats then lose time rather than gain it. This is the same as the open item "server caps credit per report at that interval".
- Reject or ignore reports that arrive faster than the interval (rate limit by comparing to `last_heartbeat_at`), so a script sending 1 report/second cannot accrue 1 second each ten seconds of wall time. With the `now - last` formula this is automatic: credit can never exceed real elapsed server time.
- Make the update atomic (`UPDATE ... SET seconds = seconds + %s` via `F()`, or `select_for_update`) so two concurrent requests do not both credit the same elapsed window.
- Store seconds as an integer counter on the progress row, plus `last_heartbeat_at`. Keep the counter monotonic and never decrementable from the client.
- Heartbeat only on the topic page and pause when the tab is hidden or the learner is idle; resume on next interaction (the project already has a visibility precedent in `visibilityPoller`).
- Use `navigator.sendBeacon` or `fetch keepalive` on `pagehide` for a final flush; accept that the last interval may be lost. Under-crediting is the safe error for a minimum.
- The heartbeat is an authenticated, CSRF-protected POST; verify the progress row belongs to the user, the course is not paused, the topic is not complete-and-locked as needed, and the item is a topic (not a form).

## 2. Crediting caps and forged reports

- No client scheme is forgery-proof: a learner can script the endpoint. The goal is bounded gain: credit never exceeds wall-clock time since the last accepted beat, so forging gains no more than leaving a tab open. This is the practical ceiling; "seat time" regimes (accreditors) accept it because the control is evidentiary, not cryptographic.
- Layered caps (judgement):
  1. Per beat: min(elapsed, interval x grace).
  2. Per topic per session: optionally cap total credit per topic at some multiple (e.g. 3x estimate) so a stuck tab does not inflate figures. Not needed to stop forging, but helps audit credibility.
  3. Per course per wall-clock day: cap by real elapsed time (a learner cannot accrue more than 24h in 24h across all tabs).
- Include a nonce or signed token per page load that the server issues and the beat must echo. This stops beats for a page the server did not serve and ties beats to one page view, which also solves the multiple-tab case below. It does not stop a determined scripter.
- Keep an append-only event log (or at least first/last beat times and beat counts) so an auditor can compare "credited seconds" with "wall-clock span": credited <= span must always hold.

## 3. Idle detection

- Common practice: detect pointer, key, scroll and touch events with a throttle; mark the learner idle after a threshold (30 to 60 s is typical for "active" credit; 15 min for compliance recording tools, e.g. Syteca's idle-detection doc https://www.syteca.com/docs/session-monitoring/recording/idle-detection.md). Per-course idle thresholds are a requested feature in commercial LMSs (https://ideas.absorblms.com/ideas/LMS-I-4337).
- Reading a long page involves few interactions, so a strict idle threshold under-credits reading. Practice is a "grace window": a single interaction credits the following interval (for example 60 s), not just the instant. The signal in spec 4 owns the detector; this spec should state which threshold counts, and that a warning/auto exit ends credit.
- Time-tracking tools (Harvest) discard or reassign idle time rather than counting it (https://support.getharvest.com/hc/en-us/articles/360048685231). For a minimum, discard.
- Pause, tab hidden, and window blur: hidden tabs should not accrue, even though the project research suggests a hidden tab keeps the auto-exit countdown running. These are different clocks.

## 4. Multiple tabs and devices

- Problem: two tabs on two topics, or the same topic twice, each send beats, so credit could double-count wall time.
- Best practice: one active-learning slot per learner per course. Either (a) the server records the "current page token"; a beat from any other token is ignored or only the latest token is credited; or (b) credit is bounded by wall-clock (a per-course `last_credit_at`): a second beat inside an already-credited window adds nothing. Option (b) gives the invariant "course total <= wall time spent" regardless of tabs and is simplest.
- Client side, BroadcastChannel or `localStorage` leader election can make only the visible/focused tab send beats; treat as an optimisation, not a control.
- Same topic placed twice is per-placement `TopicProgress`, so per-row counters do not collide, but the course-wide wall-clock bound still applies.

## 5. Reading-time estimates

- Brysbaert (2019, Journal of Memory and Language), meta-analysis of 190 studies: average adult silent reading is 238 wpm for non-fiction and 260 wpm for fiction; the popular 300 wpm is too high; non-fiction ranges roughly 175 to 300; second-language readers and older adults are slower. Sources: https://www.bps.org.uk/research-digest/most-comprehensive-review-date-finds-average-persons-reading-speed-slower and https://www.Gwern.net/doc/psychology/linguistics/2019-brysbaert.pdf. So 200 wpm (the idea's recommendation) is a defensible conservative value below the 238 average; it also covers non-native readers and learning (not skim) reading.
- Practice in other tools: blog engines commonly use 200 to 265 wpm (judgement, not verified here), with images adding a few seconds each. This spec's rule (words plus audio duration at 1x) matches; adding image time is optional and not recommended since it is unverifiable.
- Count words after stripping tags and attribute text; ignore code blocks only if the author asks. Round up to whole minutes, and compute at content save (stored), as the idea recommends.
- An estimate is a floor on plausible attentive time, not proof of reading. As a minimum it should be the author's responsibility to override with an explicit time, which the settled design already allows.

## 6. Regulatory and audit evidence

- Seat-time regimes (education accreditors, CPE and continuing-education bodies, safety training such as OSHA outreach, which sets minimum contact hours) accept LMS records as evidence when the record shows: who, what content, start and end timestamps, credited active time, and a statement of the method (idle rule and caps). The method must be stable and documented (judgement; consistent with the SACAA research in `research_regulation_and_prior_art.md`, which should be consulted for the SA-CATS 141 reading).
- Best practice for audit: keep the credited counter plus enough raw data to recompute (first and last beat, beat count, and the settings in force: minimum, interval, cap, estimate and wpm used). Store the setting snapshot or content version at time of completion, because a later content edit changes the estimate.
- Provide educators a per-item and per-course report (already in scope) and make the numbers reproducible: show credited time and the required minimum side by side.
- State plainly in docs that the control is a bounded-credit control, not identity or attention proof. Out of scope here are identity verification and proctoring.
- Do not back-fill. Say which learners have no recorded time so reports are not misread as zero effort.

## 7. Recommendations for this spec (summary)

1. Server computes credit from its own clock: `min(now - last_beat, interval x grace)`; the client sends no durations.
2. Atomic counter update; per-row `last_heartbeat_at`.
3. Per-page-load token echoed by each beat; or a course-level `last_credit_at` bound so tabs cannot double-count. Prefer the course-level wall-clock bound.
4. Credit only while the spec 4 detector says active and the tab is visible; discard idle time.
5. 200 wpm named constant (below Brysbaert's 238 average), plus audio at 1x; computed and stored at content save; no factor (settled).
6. Keep beat count and first/last beat times for audit, and show required versus credited time in educator views.
7. Under-crediting is the acceptable failure; over-crediting beyond wall time is not.

## Sources

- https://community.articulate.com/discussions/articulate-storyline/storyline-360-courses-don-t-time-out-in-the-lms
- https://ideas.absorblms.com/ideas/LMS-I-4337
- https://support.getharvest.com/hc/en-us/articles/360048685231
- https://www.syteca.com/docs/session-monitoring/recording/idle-detection.md
- https://www.bps.org.uk/research-digest/most-comprehensive-review-date-finds-average-persons-reading-speed-slower
- https://www.Gwern.net/doc/psychology/linguistics/2019-brysbaert.pdf

status: ok
