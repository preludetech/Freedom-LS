# Answers: sacaa-compliance-assessment-controls-1-score-moderation

Asked by `/sdd:start` before the spec was written.

- Q: Can a moderator reverse or replace an override on the same question? → A: Yes, keep history: a new override supersedes the old one, every earlier override is kept, reversing is an override back to the system mark, each change is its own audit entry, nothing is deleted. (asked up front)
- Q: Does the learner get a notification when a moderator changes their mark? → A: Notify on verdict flip only: notify when moderation changes the attempt's pass/fail verdict, not on every override. (asked up front)
- Q: Which verdict flips notify the learner? → A: Both directions: fail→pass and pass→fail. (asked up front)
- Q: How is the moderated mark stored beside the system mark on `FormProgress`? → A: A second aggregate field: a nullable moderated-scores pair on `FormProgress` next to `scores`, refreshed on each override; readers use it when present. (asked up front)
- Q: What does the new moderator role hold? → A: A minimal organisation-scoped role: the moderate permission, the question-viewing permission, and only what the attempt review page needs to open. (asked up front)
- Q: Does the learner see that a result was moderated? → A: Yes, a "Moderated" badge on the attempt (results page, attempt list); never the system mark, the reason or the moderator's name. (asked during research)
- Q: When moderation flips an attempt from pass to fail, what happens to progress it unlocked? → A: Follow the verdict, as a failed retake does today: the item is no longer complete, dependent content locks again, course completion is recalculated. (asked during research)
- Q: Does the cohort report PDF carry a moderation record section (learner, question, system mark, moderated mark, moderator, date, reason)? → A: Yes, printed only when the report has a moderated attempt. (asked during research)
- Q: Can a moderator moderate a sitting from an earlier (restarted) run? → A: Yes. Moderation never edits the sitting's answers or system score; it adds a record beside it, and that run's progress is recalculated. The course-restart spec gets a note that moderation is the one permitted change. (asked during research)
- Q: What names do the role, permission and audit code use, given "moderation" already means message moderation? → A: Role `mark_moderator` ("Mark moderator"), permission `moderate_quiz_marks`, audit noun `mark` (`mark.moderated`); "moderated mark" and "system mark" in the UI. (asked during research)
