# Answers: sacaa-compliance-assessment-controls-8-educator-attempt-status

Asked by `/sdd:start` before the spec was written.

- Q: Where should educators see a learner's used/remaining quiz attempts and next-open time? → A: In the quiz attempts table on the learner's Courses tab, plus a short status line on the attempt review page; not the cohort report (asked up front)
- Q: Should a list view flag a learner who has no attempts left on a quiz? → A: Yes, flag them in the learner and cohort lists (like at-risk) (asked up front)
- Q: For a learner with no attempts left, should the view say a course restart is the way forward? → A: No: plain status only ("No attempts left"), no hint or link to the course restart action (asked up front)
- Q: For the list-view flag, which learners count as flagged? → A: Only learners with no attempts left on some quiz; a learner in a retry wait is not flagged (asked up front)
- Q: Which list views carry the flag? → A: The learners table on a cohort's page and the educator learner list (asked up front)
- Q: Main's working tree had two unrelated uncommitted changes when the worktree was made; proceed? → A: Create the worktree anyway and leave those changes untouched (asked up front)
- Q: The learner lists show no at-risk badge today; how is the "No attempts left" flag built? → A: As a new at-risk rule in `AT_RISK_RULES`, shown in the two learner lists and, through the existing flag pipeline, everywhere at-risk flags already appear (asked while the research ran)
