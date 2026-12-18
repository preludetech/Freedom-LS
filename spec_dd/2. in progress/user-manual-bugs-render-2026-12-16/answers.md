# Answers: user-manual-bugs-render-2026-12-16

Asked by `/sdd:start` before the spec was written.

- Q: The idea covers product bugs (A), demo content and QA seeds (B) and the render itself (C). What should this one spec cover? → A: A and B, plus the FLS-side items in C (the dev server's password validators and the flow map entries). The re-render and any changes to the `user-docs` plugin stay out. (asked up front)
- Q: Should the educator's Paper keep showing each question's raw ID (a UUID) under the question text (A5)? → A: Remove it. (asked up front)
- Q: How should the demo courses whose content doesn't match their new titles be fixed (B1)? → A: Leave them alone. Demo courses exist only to demonstrate functionality and widgets. Their names and text don't matter, nobody learns from them, so don't rewrite their content. (asked up front)
- Q: When seeds are renamed to realistic names (B2, B3), what happens to the existing QA test plans and specs that refer to the old names? → A: The user manual needs realistic names. QA naming doesn't matter, so the rename doesn't need to keep or update old QA references. (asked up front)
- Q: Which time zone do both quiz attempt pages use (A1)? → A: The viewer's browser zone on both pages. (asked at the end of the spec review)
- Q: Should DemoDev get a logo in the seeds (A7)? → A: No, it keeps its initials tile. (asked at the end of the spec review)
- Q: Demo courses keep their names, so what does the manual do about them? → A: Manual flows show only courses the seeds create, never demo courses. Demo content is exempt from being realistic. (asked at the end of the spec review)
- Q: Section D roughly doubles this spec. Keep it here or split it into its own spec? → A: Keep it in this spec. (asked after the spec review)
- Q: What should the pictures in the seeded "add media to a topic" course be, with no workplace photographs in the repo? → A: Drawn images made with code (a labelled delivery note and a damaged-carton diagram), committed under `freedom_ls/qa_helpers/fixtures/seeded_courses/`. (asked at the end of the plan)
