# Answers: sacaa-complience-quiz-shuffle-unused-questions

Asked by `/sdd:start` before the spec was written.

- Q: For the least-seen-first draw on a drawing page, what counts as a learner having "seen" a question? → A: Served on a paper: any earlier sitting whose served paper included it, even if abandoned, timed out or unanswered (asked up front)
- Q: When a learner restarts a course, or an educator gives extra quiz attempts, do the "seen" counts carry over from earlier sittings? → A: Always carry over: every earlier paper the learner was served for this quiz counts, before or after a restart (asked up front)
- Q: Should least-seen-first replace the random draw everywhere, or be a per-quiz setting? → A: Replace it everywhere: every drawing page uses it, with no new field or migration (asked up front)
- Q: How is a keep-together group's "seen" count worked out when its questions' counts differ? → A: Highest count in the group: a group counts as seen as often as its most-seen question (asked up front)
- Q: Should educators see how many times a learner has been served each question? → A: No new UI: only the draw changes; a "times served" view can be a follow-up idea (asked while the research ran)
- Q: When a sitting closes before its first page was shown, `FormProgress.complete()` still writes a paper for it. Does that paper count as seen? → A: Don't count it: skip papers of sittings whose `furthest_page` is empty (asked while the research ran)
- Q: Should `FormPage.draw`'s help text, which says "drawn at random", be reworded even though that needs an AlterField migration? → A: Reword it; the migration changes help text only (asked while the research ran)
