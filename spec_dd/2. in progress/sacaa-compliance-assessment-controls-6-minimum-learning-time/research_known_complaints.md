# Known complaints: minimum seat time / time-on-page requirements

Topic: what learners, educators and course authors complain about with minimum learning time. Web-sourced, mostly vendor help pages and community forums, so this is anecdotal rather than systematic. Several themes below are inference from thin evidence and flagged as such.

## 1. Evidence found, by theme

### Lost time on tab switch, minimise or window blur
- Authors using Articulate Storyline report timelines and timers that pause when the tab loses focus or the window is minimised. A server-based timer library that kept running was one workaround. Threads:
  - https://community.articulate.com/discussions/articulate-storyline/timeline-pauses-when-the-course-tab-in-browser-loses-focus
  - https://community.articulate.com/discussions/discuss/timer-pauses-when-on-different-tab/762633
  - https://community.articulate.com/discussions/discuss/course-pauses-when-user-minimizes-window/821403
- BlueVolt states its seat timer pauses on tab switch or minimise and that it cannot change regulator-set requirements: https://support.bluevolt.com/hc/en-us/articles/4764059624987
- Implication: a learner who looks something up in another tab (or a second window with offline material) loses credit, and gets no clear reason why.

### The opposite: time inflated by background tabs and long sessions
- Docebo community: a 5-minute SCORM module logged about 260 hours; one admin reported hundreds of inflated hours across learners and concluded time figures "can't be relied on". Cause per Docebo support: the player keeps extending its session every 5 minutes for up to 8 hours, a background tab keeps counting, and each login starts a new session. The LMS session-lifetime setting does not apply because content runs in an iframe and the LMS cannot see activity. Users asked for shorter timeouts and warnings before logout. Accreditation-dependent organisations called this a serious concern.
  - https://community.docebo.com/product-tips-tricks-3/time-tracking-inconsistencies-in-docebo-267
- Implication: counting elapsed wall time is both gameable and unreliable as an audit record; regulators and auditors then distrust the numbers.

### Idle timeouts
- easyllama pauses the timer after 2 minutes of inactivity and on logout: https://help.easyllama.com/how-to-enable-course-timers-for-mandatory-training
- The Institutes (CE seat timer) counts only while "actively engaged" but does not publish the idle threshold, and offers no itemised time record, which matters when an employer wants documentation: https://theinstitutes.freshdesk.com/support/solutions/articles/158000440764-ce-seat-timer-explained
- Inference: short undocumented idle windows penalise slow readers, learners taking notes, and learners using assistive tech, since none of these generate pointer or key events regularly.

### Offline or off-page material
- Evidence is indirect: all timers above measure presence on the page. Material read on paper, in a separate PDF or in another app earns nothing. Inference, not directly sourced complaint.

### Fast readers held back, and seat time as a poor proxy
- General critique that seat time is a weak proxy for learning and that mastery-based progress serves self-paced learners better:
  - https://www.brookings.edu/articles/needed-a-better-measure-of-college-learning-than-seat-time/
  - https://campustechnology.com/Articles/2012/09/20/Time-To-Dump-Seat-Time-Based-Credit-Hour-Says-Research-Report.aspx?p=1
  - https://www.edweek.org/policy-politics/states-loosening-seat-time-requirements/2012/03
- Authors do ask for minimum times to stop learners clicking through screens (Articulate and Captivate forums: https://community.articulate.com/discussions/articulate-presenter/minimum-time-spent-in-a-course, https://community.adobe.com/t5/captivate-discussions/course-minimum-time-requirement/m-p/9852313; the Articulate page returned 403 to fetch, so only the search snippet was read).
- Implication: the complaint from fast or experienced learners is being forced to wait; the counter-pressure is regulators and authors wanting proof of engagement.

### Inaccurate estimates
- atingi guidance: estimates are planning figures, built from per-element timings (about 5 min per 1,000 words of simple text, video at running time, 3-5 min for a 5-item quiz), vary with learner profile, and are not validated; they suggest sizing for the least experienced learner. https://support.atingi.org/help/en-gb/41/329
- Implication: a word-count estimate at one reading speed will be too long for some learners and too short for others; dense or technical text, tables, code and images are mis-estimated. Learners who cannot reach the number feel penalised; authors discover wrong numbers only after complaints.

### Unclear messages
- Better practice seen: easyllama blocks early completion and shows the time remaining, progress saved, learner can return: https://help.easyllama.com/how-to-enable-course-timers-for-mandatory-training
- Worse practice: Docebo and BlueVolt style pages leave learners unsure why time stopped (tab, idle, logout). Docebo users specifically asked for warnings before logout.

### Multiple tabs
- Docebo shows duplicated or runaway sessions. Sources did not describe two simultaneously active tabs on the same item; inference that without server-side capping, two tabs could double-count, and with focus-only counting, the unfocused one correctly earns nothing.

### Accessibility and slow connections
- No direct sources found for either. Reasoned risks (inference):
  - Screen reader, switch and keyboard-only users and slower readers: idle detection based on pointer movement fails them; a timed idle warning needs adequate time to respond (WCAG 2.2.1 Timing Adjustable is the relevant criterion, not fetched here).
  - Slow or flaky connections: heartbeats that fail to arrive lose time if the client does not retry or batch; reports sent only on page unload are lost.
  - Reading in a second language or with dyslexia takes longer; a minimum estimated from average speed does not cause harm (it is a floor), but a timed-module cap would.

## 2. Complaint checklist for the spec to answer
1. Does time keep counting while the tab is hidden but the learner is plainly engaged (reading in another window)? State the rule and show it to the learner.
2. Is the idle threshold published to the learner, with a warning before it bites (dependency on spec 4's signal)?
3. Is the credited time capped per report on the server so background tabs, multiple tabs and forged reports cannot inflate it (the idea already recommends this)?
4. Does the learner see time left, and why the counter has stopped (idle, hidden tab, paused course)?
5. Can an educator see per-item and per-course time to answer "my time is wrong" disputes (already in scope), and is an itemised record available?
6. Is the estimate transparent to authors (shows computed minutes at save) and editable by an explicit time, since word count is only a guess?
7. Failed or late reports: does the client retry or flush, so a flaky connection does not lose credit?
8. Fast readers: the gate is a floor set by the author; the spec should state it is deliberate and that waivers exist only via test-out (already decided).
9. Offline material: no mechanism to credit it; the author should use an explicit time on a topic that points to it, or accept it is not credited.

## Gaps
No source found on accessibility or slow-connection complaints specifically, nor on educator complaints. Vendor pages for Moodle, Canvas and Cornerstone were not checked.

status: ok
