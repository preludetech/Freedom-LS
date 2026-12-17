# Answers: user-manual-bugs-user-manual-bugs-render-2026-12-09-manual-render-2-upstream-2026-12-14

Asked by `/sdd:start` before the spec was written.

- Q: Bugs 2 and 3 (placeholder learner emails, and the seed's data sitting in DemoDev instead of Your Brand) are also covered by item 8 of the in-progress spec `user-manual-bugs-render-2026-12-13`. Where should the fix for this seed live? → A: This spec fixes all three bugs for `qa_create_retire_walkthrough_scenario` and `qa_create_retired_content_scenario`; the 12-13 spec drops this seed from its item 8 list. Manager note: `user-manual-bugs-render-2026-12-13` has already implemented its R9 rewrite of this seed (Your Brand, `@yourbrand.test` emails), passed QA and is being documented. Check that branch's version of the seed, build on it rather than duplicating it, and expect to rebase onto it when it lands. (asked up front)
- Q: Retire content the seeds build, or the shared demo content? → A: Content the seeds build: three courses of their own, retiring a whole course, a topic and a quiz question in them. (asked after the spec)
- Q: When does implementation start, given it builds on 12-13's unlanded walkthrough seed? → A: Write the plan now against 12-13's files; `/sdd:implement_plan` waits until `user-manual-bugs-render-2026-12-13` lands on main, and its rebase brings that version in. (asked after the spec)
- Q: Keep `qa_create_retired_content_scenario` as its own command, or fold it into the walkthrough? → A: Keep it, moved to Your Brand with its own cohort and believable people; it retires the same seed-built content plus one option on a question that stays live. (asked after the spec)
- Q: Keep 12-13's cohort name "Warehouse Induction Retire Review" and its learners' names? → A: Keep them. (asked after the spec)
