# Research: known complaints when reviewing past attempts after questions changed

Topic `known_complaints`. Builds on `spec_dd/3. done/2026-12-01_14:00_sacaa-compliance-content-versions-and-access-3-question-versions/research_known_complaints.md` (not repeated). Sources are search-result summaries, not opened tickets, so fixed-in versions are unverified. Inferences are marked.

## Complaints that bear on the review display

| # | Complaint | Seen in | What it changes in this spec |
|---|-----------|---------|------------------------------|
| 1 | Reviewer sees wording that differs from what the learner sat, or cannot tell which wording they are looking at. Moodle's behaviour is mixed: the attempt keeps its version, but the newer version shows only in the question bank, so teacher and learner views disagree | Moodle forum d=438090, d=434465 | Supports the settled "answered version, never today's wording". Label every question with its version number so the reviewer never has to guess which wording is on screen. |
| 2 | "I fixed the question but the review still shows the old one" | Moodle d=438090, d=453360 | The Superseded badge must say a newer version exists and give its number ("latest is 4"), and the page should make clear the review shows what the learner saw. Without this the educator reads the review as the fix failing. No link and no regrade, as settled. |
| 3 | Regrade after an option was added or removed made review label every choice "deleted" | Moodle MDL-74752, forum d=333717 ("Quiz ReGrade Causes Deleted Choices") | Regrade is out of scope here, and the reader takes options from the pin. Test: an attempt whose version has different options from the live question must show the pinned options, none marked deleted, and the chosen option must be one of the pinned options. |
| 4 | Version labels are bare numbers and mean nothing to a reviewer; "latest" versus "always latest" settings confuse teachers | Moodle docs and forum threads on "Always latest" (d=453360) (inference on the labels) | The agreed badge pairs the number with a word status ("Version 2 · Superseded (latest is 4)"), and shows the saved date and commit beside it. Do not show a bare "v2". |
| 5 | Retired and deleted questions: review breaks or the question vanishes, so the paper looks shorter than the one sat | Canvas and Moodle advice not to delete questions after attempts; Google Forms leaves orphan columns (see prior file row 7). Moodle's old tracker has "missing question" review errors (inference from MDL-15847 title only, unopened) | Retired questions must render in full, in served position, with the Retired badge, never hidden or collapsed (already settled). Test the case where the question has been retired and also has newer versions: retired wins. |
| 6 | Status goes stale or changes under the reviewer: the same attempt reads "current" one day and "superseded" the next | Inferred; no source found | Already settled (status read when opened). Show the status as of the page open, and the educator should not be told it is a property of the attempt. A short note on the page ("status is as of now") is worth considering. |
| 7 | Pre-versioning attempts show current wording with no warning, so old data looks authoritative | Inferred from the migration complaints in the prior file (rows 10, 11) | Answers already cover this ("Version not recorded" badge plus the existing callout). Keep the retired mark for these. Avoid any wording that implies the shown text is what the learner saw. |
| 8 | Reduced-access viewers see an apparently empty page | Inferred | Open item in the idea. Recommendation holds: one line saying question detail needs the question-viewing permission. |
| 9 | Per-question version lookups make the review slow on long papers | Moodle MDL-85637, MDL-78622 (prior file row 9) | Read all pinned versions for the attempt in one query through `sitting_path()`. Compute "latest version number" and "retired" in one aggregate query, not per question. |

## What this means for the spec

- Badge text is the main defence against complaints 1, 2 and 4: version number, word status, latest number for superseded, saved date, commit. Already in answers.md; do not shorten it.
- Add a short line on the page that the review shows the questions as the learner saw them, so a superseded mark is not read as an error. This is a wording choice only.
- Tests worth writing: pinned options differ from live options; question retired with newer versions; question with a nullable pin; reduced-view viewer sees no badge or count; query count does not grow with the number of questions.
- Not to build, however often asked: regrade, push a fix into a past attempt, version history browsing.

## References

- Moodle forum, "Problem with version question": https://moodle.org/mod/forum/discuss.php?d=438090
- Moodle forum, "M401 - Update question after quiz probs": https://moodle.org/mod/forum/discuss.php?d=434465
- Moodle forum, "Update quiz question version in active attempt": https://moodle.org/mod/forum/discuss.php?d=453360
- Moodle forum, "Quiz ReGrade Causes Deleted Choices": https://moodle.org/mod/forum/discuss.php?d=333717
- MDL-74752 (regrade, option changes, review labels choices deleted): https://tracker-old.moodle.org/browse/MDL-74752
- MDL-75797 (edits from preview not visible): https://tracker-old.moodle.org/browse/MDL-75797
- MDL-15847 (unopened, title only): https://tracker-old.moodle.org/browse/MDL-15847
- Moodle Quiz FAQ: https://docs.moodle.org/38/en/Quiz_FAQ

status: ok
