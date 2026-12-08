# Research: best practices for showing the answered question version and its status

Method: reuse of prior research only, no new web pass. Source: `spec_dd/1. next/sacaa-compliance-content-versions-and-access/research_question_versioning_prior_art.md` (sections 1, 2, 5 and "Translation into FLS terms"). Labels as there: (a) stated in a source read, (b) vendor/forum/secondary, (c) my inference. Nothing below is new regulatory wording; the SACAA "revised question remains for audit" sentence is still unconfirmed at source.

## What established systems do (reference URLs)

- Moodle 4.x: attempts pin the exact question version served; the question bank shows a Version column, History action and a status (ready/draft/hidden); hidden old questions are shown via a toggle. (a/b) https://docs.moodle.org/405/en/Question_bank , https://moodle.org/mod/forum/discuss.php?d=453360
- Moodle "Always latest" plus regrade rewrites what past answers were marked against (MDL-75823). Lesson: an attempt review must show the pinned version, never a float-to-latest pointer. (b) https://tracker-old.moodle.org/browse/MDL-75823
- Canvas New Quizzes: once submitted, an item is edited only by copy; the original stays visible inside the quizzes already taken. (b) https://kb.wisc.edu/luwmad/page.php?id=153005
- Questionmark: retired items stay in the bank, "can still be referenced to defend past tests"; version history and audit trail of edits. (b) https://www.questionmark.com/platform/flexible-authoring/ . This is the auditor's likely mental model (SACAA reportedly runs Questionmark Perception).
- Open edX overwrites the problem in place and keeps scores, losing the text answered: the failure mode to avoid. (a) https://docs.openedx.org/en/ulmo/educators/references/course_development/modifying_released_problem.html
- No aviation-specific (ATO/EASA/FAA) guidance found on how an attempt review should display version or status (?). EASA Part-147 only requires secured, regularly reviewed banks (c: implies revision is expected). https://www.easa.europa.eu/en/faq/19074

## Practices that bear on this spec

1. Show the version answered in full, as stored, with identifiers: version number, saved date, source commit. Matches the settled design; Moodle and Questionmark show number plus date (commit is stronger than any surveyed system).
2. Status is a flag beside the as-answered content, computed at open time, never a replacement for it. Three states (current / superseded / retired) match the common staff badge set (hidden/retired/superseded). Superseded and retired stay visible, not collapsed. Matches the settled design.
3. Retired outranks superseded: the practically important audit fact is "no longer served". Matches the settled design.
4. State the version answered AND, for superseded, the latest version number ("Version 2 · Superseded (latest is 4)"). Lets an inspector see distance from today without a history browser. Matches the answers.
5. Pre-versioning attempts: an explicit "Version not recorded" badge, not a silent fallback or a guessed version. Never imply today's wording is what was sat. Consistent with audit practice that unknown provenance is labelled unknown. Keep the "predates the record" callout.
6. One reader for paper, options and correctness (the pins), so display and marking cannot disagree. Do not match answers to versions in the view.
7. Status is point-in-time: the same attempt can read current today and superseded later. Worth one line of help text or a "status as of opening" cue so a printed or screenshotted review is not mistaken for a permanent fact. Inference (c); not in the idea.
8. Reduced (no-permission) view: show no counts by status or per-question flags, since "N questions superseded" leaks question-bank detail. Matches the idea. A one-line explanation avoids looking broken (Inspera separates see-content from manage-structure permissions; https://inspera.com/why-inspera/item-banks/).
9. Regrade/"always latest" stays out: do not show any control or wording implying the attempt could be re-marked against a newer version.

## What changes the spec

- Nothing in the settled design is contradicted by established practice.
- Additions worth considering (all small): (a) a "status as of opening" cue (point 7); (b) in the reduced view, one sentence naming the missing permission (already recommended); (c) mark correct and chosen options in a way that does not rely on colour alone, because the review is an audit artefact that may be printed.
- Open questions practice cannot settle (aviation sources found nothing): badge wording and placement are a house-style choice already answered; whether a retired question with an unrecorded version shows both badges needs one line in the spec (answers say retired still shows as retired).

status: ok
reason: reused prior research; no new web sources; no aviation-specific display guidance found
