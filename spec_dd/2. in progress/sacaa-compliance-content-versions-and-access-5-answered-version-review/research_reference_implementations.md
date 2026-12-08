# Research: how reference systems show a reviewer the answered question version and flag it as changed or removed

Topic `reference_implementations`. Scope: the review display only. Schema and pinning are in `spec_dd/3. done/2026-12-01_14:00_sacaa-compliance-content-versions-and-access-3-question-versions/research_reference_implementations.md` and `spec_dd/1. next/sacaa-compliance-content-versions-and-access/research_question_versioning_prior_art.md`; not repeated.

Confidence labels: (a) read in a fetched source or search result this session; (b) secondary or snippet only; (c) background knowledge, unverified. The Moodle tracker host did not fetch (old host not resolvable, new host redirect not followed), so Moodle labels come from search-result summaries.

## Findings per system

### Moodle (the only one with a true per-question version label in review)
- (b) The review attempt page shows the version the student answered in the question info box, as a version label. Tracker QA scripts: a teacher reviews an attempt, switches the quiz slot to "Always latest", and the reviewed attempt must still show the version the student saw (MDL-77745). A second QA script expects attempt 1 to show version 1 and attempt 2 to show version 2 (MDLQA-17301).
- (b) Label wording: the bug report MDL-80682 gives the expected form as "v1 (latest)" or "v1 (of 12)", so the badge is `v<number>` plus either "(latest)" or "(of <latest number>)". Same idea as the answer in `answers.md`: version answered, plus latest number as text when not latest. Treat the exact strings as unconfirmed.
- (c) Other metadata in the info box: question status, marks, attempt state. No saved date or commit for the version.
- (c) Nothing marks "removed": a question deleted from the bank is soft-hidden (`hidden`), and the old version still renders in review because the attempt points at the version row. No "retired" badge on the attempt review.
- (c) No link from the badge to version history in review; version history is a question-bank concern.
- Sources: https://tracker.moodle.org/browse/MDL-77745 (redirects to https://moodle.atlassian.net/browse/MDL-77745), https://tracker-old.moodle.org/browse/MDLQA-17301, https://tracker-old.moodle.org/browse/MDL-80682.

### Canvas
- (a) Classic Quizzes: the quiz questions API takes `quiz_submission_id` and `quiz_submission_attempt` and returns the questions "presented for that submission instead of the quiz's current questions" (https://developerdocs.instructure.com/services/canvas/resources/quiz_questions). Review shows the served paper; no per-question "changed" badge found.
- (a) New Quizzes: editing after submissions forks a copy of the item; the new version applies only to students who have not taken the quiz or have extra attempts. The Moderate tab lists each completed attempt ("Attempt 1", "Attempt 2") and a UF FAQ says it shows which students got which version of the quiz, at quiz level not item level. Sources: https://community.canvaslms.com/t5/Canvas-Question-Forum/Moderation-of-New-Quizzes/m-p/474653 , https://elearning.ufl.edu/instructor-help/new-quizzes/new-quizzes-faqs , https://blogs.flinders.edu.au/fit/2023/08/22/canvas-faqs-quiz-edits-after-submission/.
- (b) No item-level "superseded" or "removed" badge found in either flavour. Not confirmed absent.

### Open edX, TAO, Questionmark, Inspera
- Open edX (a, from prior art note): learner state has no version pointer; review shows the current definition. No label. https://docs.openedx.org/en/ulmo/educators/references/course_development/modifying_released_problem.html
- TAO (a): item history keeps versions with time, user and message, in the authoring tool (https://userguide.taotesting.com/user-documentation/latest/public/managing-different-versions-of-an-item). Results review of a delivery shows the compiled copy; no per-item "changed since" flag found (c).
- Questionmark and Inspera: not researched beyond the prior art note this session; no public documentation of an answered-version badge was found, so none is claimed. Do not cite either as precedent.

## What this means for the spec

1. Precedent exists only for "version number answered, plus latest as text when not latest" (Moodle). That matches the settled badge, "Version 2 · Superseded (latest is 4)". The spec can say it follows Moodle's `v1 (of 12)` idea without needing to copy strings.
2. No surveyed system shows the version's saved date or git commit, or a "retired" status, on an attempt review. Those are FLS additions justified by the SACAA audit need, not by convention; the spec should say so and keep their wording plain.
3. Every system that does it right reads the question from the pinned version, never today's row (Moodle, Canvas Classic submission questions). The "never today's wording" rule is the common denominator.
4. Moodle's status is derived at open time (latest vs not), not stored. FLS's "status is read when the review is opened" matches.
5. Moodle and Canvas show the label per question inside the review, not as a page summary. Counts of superseded or retired questions on the page header would be novel and, per the idea, must stay inside the gated region.
6. No system links the badge to history in review; "no link" is the norm.
7. Removed or hidden questions in Moodle remain fully rendered in review without a flag; FLS's retired badge is stricter than the reference. Keep it unobtrusive but present.

## Gaps
- Exact Moodle label strings and its `question info` box layout not read from source.
- No primary source for Questionmark, Inspera, or TAO result-review display.

## URLs
- https://tracker.moodle.org/browse/MDL-77745
- https://tracker-old.moodle.org/browse/MDLQA-17301
- https://tracker-old.moodle.org/browse/MDL-80682
- https://developerdocs.instructure.com/services/canvas/resources/quiz_questions
- https://community.canvaslms.com/t5/Canvas-Question-Forum/Moderation-of-New-Quizzes/m-p/474653
- https://elearning.ufl.edu/instructor-help/new-quizzes/new-quizzes-faqs
- https://blogs.flinders.edu.au/fit/2023/08/22/canvas-faqs-quiz-edits-after-submission/
- https://docs.openedx.org/en/ulmo/educators/references/course_development/modifying_released_problem.html
- https://userguide.taotesting.com/user-documentation/latest/public/managing-different-versions-of-an-item

status: ok
reason: Moodle label from tracker summaries (unconfirmed strings); Canvas, Open edX, TAO covered; Questionmark and Inspera found no public answered-version display
