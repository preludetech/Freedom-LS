# Answers: user-manual-bugs-user-manual-bugs-render-2026-12-09-manual-render-2-upstream-2026-12-14

Asked by `/sdd:start` before the spec was written.

- Q: Bugs 2 and 3 (placeholder learner emails, and the seed's data sitting in DemoDev instead of Your Brand) are also covered by item 8 of the in-progress spec `user-manual-bugs-render-2026-12-13`. Where should the fix for this seed live? → A: This spec fixes all three bugs for `qa_create_retire_walkthrough_scenario` and `qa_create_retired_content_scenario`; the 12-13 spec drops this seed from its item 8 list. Manager note: `user-manual-bugs-render-2026-12-13` has already implemented its R9 rewrite of this seed (Your Brand, `@yourbrand.test` emails), passed QA and is being documented. Check that branch's version of the seed, build on it rather than duplicating it, and expect to rebase onto it when it lands. (asked up front)
