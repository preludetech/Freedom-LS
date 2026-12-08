# Answers: sacaa-compliance-content-versions-and-access-5-answered-version-review

Asked by `/sdd:start` before the spec was written.

- Q: The only form export in the code is the course-application export, which has no served-order or seed cells, and there is no quiz attempt export. Should the form export carry version numbers? → A: Leave it out. No export change in this spec. (asked up front)
- Q: How should each question's version status look in the Paper panel? → A: A plain badge with the version number answered and the status, e.g. "Version 2 · Superseded (latest is 4)" or "Version 3 · Retired". The saved date and commit sit beside it. No link, because browsing version history is out of scope. (asked up front)
- Q: An attempt that started before question versions existed has no pinned version and shows today's wording under the existing "predates the record" callout. How do its questions show a status? → A: A "Version not recorded" badge, with the existing callout kept. A retired question still shows as retired. (asked up front)
- Q: The question-versions migration pinned every older attempt to a backfilled version 1 (`from_migration=True`, no commit), which holds the wording at migration time. How does the Paper panel show such a pin? → A: As a normal version: its number, saved date and a blank commit, with no extra caveat. "Version not recorded" is only for a question with no pin at all. (asked while research ran)
