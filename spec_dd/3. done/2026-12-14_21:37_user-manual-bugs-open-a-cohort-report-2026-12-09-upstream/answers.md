# Answers

Answers from the user to the end-of-run questions of `/sdd:spec_from_idea` (2026-12-13).

1. The fix shipped in dbeb15782. Run the spec with the leftover scope (the test, the
   `mockup_shells.md` rule, the upgrade note), not close it as done.
2. The spec sets the upgrade-note flags itself: `requires_package_upgrade`,
   `requires_template_review` and `requires_tailwind_rebuild`. They are not left to the hook.
3. The new test asserts `id="scope-switcher"` once and `data-scope-initials` once. It asserts
   the logo image is present but does not count it.
4. The Decisions, Testing and "Documentation and downstream" sections stay removed.
5. `Organisation.logo_on_dark` stays out of scope: the educator interface has no dark theme.
