# Answers

Answers the user gave to `/sdd:spec_from_idea`'s questions, 2026-12-12.

1. A role whose cohort list fits on one line keeps a blank line, so every role's buttons stay level with it: Roles and Role actions share one minimum height.
2. The shared height is `min-h-15`, not the line-height-relative `min-h-[3lh]`.
3. The layout test runs at 1280x800 and 1920x1080.
4. The test does not cover a viewer who may see names only; the bug is in the admin view.
