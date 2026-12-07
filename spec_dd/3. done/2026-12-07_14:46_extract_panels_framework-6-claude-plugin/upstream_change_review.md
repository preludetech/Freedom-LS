# Upstream-change review: extract_panels_framework-6-claude-plugin

direction: changed

## What main gained
The course-restart spec (sacaa-compliance-assessment-controls-7-course-restart) added runs, restart registrations and a Restart course action on the educator Courses tab. It touched no app boundary in `docs/app_structure.md` that this spec builds on. Its migrations, audit-log row and glossary and educator-interface skill edits are FLS-only and stay in `fls-dev`.

One of its documentation edits (fbed6a441) widened the confirm tone rule in the panel-framework skill. A confirm that is irreversible without deleting a row (Restart course) now takes `error`, as Delete and Remove do. Deactivate and Reactivate stay `primary`. This is a generic rule about confirm tone. Restart course is only the example.

The hotfix removing the turn-progress plugin from `claude.sh` and the hotfix copying local Claude config into new worktrees are tooling changes. The rebase already merged the second with the branch's `copy_local_config.sh`. Neither affects the spec's decisions.

## Why it matters for this spec
The spec's `dialogs-and-quick-view` row and plan Slice 6 define confirm tone as "a confirm that deletes is `error`; one that flips a state is `primary`". Main's change shows that definition is too narrow. The package's `claude_plugins/panel-framework/skills/dialogs-and-quick-view/SKILL.md`, section "Confirm tone and verbs", still says a confirm that deletes a row is `error` and one that flips a state is `primary`. It says nothing about an irreversible non-deleting confirm. After the rebase the rule is stated only as an FLS example in fls-dev's "Dialog and sheet examples", which points to the generic skill as the rule's home. The generic skill therefore contradicts what the delta implies. A package consumer who is not FLS would get the wrong tone for an irreversible state change.

## What to change
- Package worktree paired with this branch, `claude_plugins/panel-framework/skills/dialogs-and-quick-view/SKILL.md`, "Confirm tone and verbs" (line 58): generalise the rule. A confirm that deletes a row, or makes a change that cannot be undone without deleting a row or restoring data, is `error`. One that flips a reversible state (Deactivate, Reactivate, `is_active`) is `primary`. Keep the `confirm_variant` and `DeleteAction` sentence. Do not name Restart course or any FLS term in the generic text.
- `spec_dd/2. in progress/extract_panels_framework-6-claude-plugin/1. spec.md` (the `dialogs-and-quick-view` row, line 67) and `2. plan.md` (Slice 6, lines 267-269): reword the tone as "a confirm that deletes, or is irreversible without deleting, is `error`; one that flips a reversible state is `primary`".
- `claude_plugins/fls-dev/skills/panel-framework/SKILL.md` line 116: keep it as the FLS example of the generic rule. Optionally trim "as Delete and Remove do", so the generic skill states the rule and the FLS bullet only names Restart course.
- If the package has a test or checklist that pins the skill's wording, update it. Then repin the package in FLS (`/xpkg:sync_pin`) once the package commit is pushed.

status: ok
