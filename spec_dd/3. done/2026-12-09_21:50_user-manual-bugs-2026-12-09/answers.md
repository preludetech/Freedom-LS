# Answers: user-manual-bugs-2026-12-09

Asked by `/sdd:start` before the spec was written.

- Q: Bug 1: where should a learner who opens a locked item land, and where does the locked notice show? → A: Redirect to the item the learner has reached and show the notice there (asked up front)
- Q: Bug 3: should registered learners see the details page's sign-up copy ("Free · open to everyone", "One click. No credit card.")? → A: No. Hide it for registered learners; bug 3 stays in scope (asked up front)
- Q: Bug 4: is the fix in the at-risk rules or only in the earlier run's page? → A: In the at-risk rules: attempts ended by a course restart don't count as failed quizzes (asked up front)
- Q: Bug 4: if the latest sitting was ended by a restart but an earlier finished sitting in that run failed, what does the rule do? → A: Skip the restart-ended sitting and judge the latest sitting the learner actually finished (asked while the research ran)
- Q: Bug 9: should this spec also absorb `qa-declaration-scenario-first-run-error`, which fails the same way through the shared `_register`? → A: No. Fix bug 9 here (including the shared piece if that is the cause), check the sister command and record the result on its idea (asked while the research ran)
- Q: R1: which order picks the reached collection item? → A: Priority order: IN_PROGRESS, then READY, then FAILED (spec review)
- Q: R2: where does the locked notice render? → A: Every course player page, through one include in the shared player base; the HTMX middleware re-queues the tag; the course_detail fallback shows none (spec review)
- Q: R6: where do the part rows go in the Learning time panel? → A: In the same table, marked as parts; the noun, count and existing tests change (spec review)
- Q: R10: how does the spec hold bug 9? → A: Keep it as a spike: reproduce, record the cause in todo.md, re-scope if a production receiver is the cause (spec review)
- Q: Apply the remaining recommended cut-list, vocabulary and feasibility fixes? → A: Yes, all (spec review)
