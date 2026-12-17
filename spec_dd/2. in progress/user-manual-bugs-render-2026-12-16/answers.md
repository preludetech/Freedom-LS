# Answers: user-manual-bugs-render-2026-12-16

Asked by `/sdd:start` before the spec was written.

- Q: The idea covers product bugs (A), demo content and QA seeds (B) and the render itself (C). What should this one spec cover? → A: A and B, plus the FLS-side items in C (the dev server's password validators and the flow map entries). The re-render and any changes to the `user-docs` plugin stay out. (asked up front)
- Q: Should the educator's Paper keep showing each question's raw ID (a UUID) under the question text (A5)? → A: Remove it. (asked up front)
- Q: How should the demo courses whose content doesn't match their new titles be fixed (B1)? → A: Leave them alone. Demo courses exist only to demonstrate functionality and widgets. Their names and text don't matter, nobody learns from them, so don't rewrite their content. (asked up front)
- Q: When seeds are renamed to realistic names (B2, B3), what happens to the existing QA test plans and specs that refer to the old names? → A: The user manual needs realistic names. QA naming doesn't matter, so the rename doesn't need to keep or update old QA references. (asked up front)
