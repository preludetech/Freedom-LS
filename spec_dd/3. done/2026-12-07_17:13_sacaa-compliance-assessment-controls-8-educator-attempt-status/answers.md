# Answers: sacaa-compliance-assessment-controls-8-educator-attempt-status

Asked by `/sdd:start` before the spec was written.

- Q: Where should educators see a learner's used/remaining quiz attempts and next-open time? → A: In the quiz attempts table on the learner's Courses tab, plus a short status line on the attempt review page; not the cohort report (asked up front)
- Q: Should a list view flag a learner who has no attempts left on a quiz? → A: Yes, flag them in the learner and cohort lists (like at-risk) (asked up front)
- Q: For a learner with no attempts left, should the view say a course restart is the way forward? → A: No: plain status only ("No attempts left"), no hint or link to the course restart action (asked up front)
- Q: For the list-view flag, which learners count as flagged? → A: Only learners with no attempts left on some quiz; a learner in a retry wait is not flagged (asked up front)
- Q: Which list views carry the flag? → A: The learners table on a cohort's page and the educator learner list (asked up front)
- Q: Main's working tree had two unrelated uncommitted changes when the worktree was made; proceed? → A: Create the worktree anyway and leave those changes untouched (asked up front)
- Q: The learner lists show no at-risk badge today; how is the "No attempts left" flag built? → A: As a new at-risk rule in `AT_RISK_RULES`, shown in the two learner lists and, through the existing flag pipeline, everywhere at-risk flags already appear (asked while the research ran)
- Q: The quiz attempts table is on the learner course page, not the Courses tab; where do the numbers go? → A: The Quiz results table on the learner course page (asked at the end of the spec review)
- Q: The cohort report and dashboard key sittings per learner, mixing course runs; how does the flag behave there? → A: Judge the record and placement of the learner's latest sitting (asked at the end of the spec review)
- Q: Which at-risk flags show in the learner lists' Courses cell? → A: All of that course's flags, on their own line under the title (asked at the end of the spec review)
- Q: `{% local_time %}` shows the viewer's zone and the `datetime` detail kind the site zone, so the two "Next attempt opens" times cannot match; how do both render? → A: `<c-datetime>` in both, in the site zone (asked while the plan was written)
