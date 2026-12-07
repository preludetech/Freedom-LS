# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `claude_plugins/sdd/commands/README.md`.

## 1. Spec

- [x] (cmd) Run `/sdd:spec_from_idea` to research the idea and write the spec
- [x] (user) Decide what to change after reading upstream_change_review.md, then edit the idea, spec or plan it names
- [x] (user) Keep or discard the uncommitted `author.name` change ("Prelude Technologies" → "Sheena O'Connell") in the package worktree's `claude_plugins/panel-framework/.claude-plugin/plugin.json`: commit it there and run `/xpkg:sync_pin`, or revert it. Until then `check_package_pins.py` reports the package as dirty
- [ ] (user) Review the spec and edit where needed; after substantial hand edits, run `/sdd:spec_review`

## 2. Plan

- [x] (cmd) Run `/sdd:plan_from_spec` to generate the implementation plan and QA plan
- [ ] (user) Review both plans and edit where needed

## 3. Implementation and QA

- [x] (cmd) Run `/sdd:implement_plan` to execute the implementation plan
- [ ] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [ ] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Review the code and the QA report

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) In `claude_plugins/fls-dev/README.md`, keep the skill count and reword the `panel-framework` skill's entry to "FLS delta over the `panel-framework` plugin" (spec: Documentation and downstream)
- [ ] (user) Start one session with the `--plugin-dir "$PANEL_FRAMEWORK_PLUGINS/panel-framework"` line, run `/panel-framework:init`, add the `## Rule Files` section to `.claude/sdd/config.local.md` (spec: FLS, Rule Files), then run the checks under "Manual, in an FLS session" in the spec's Testing section
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) When `/sdd:finish_worktree` runs `/xpkg:finish_packages`, release `django-panel-framework` as `v0.6.0`: its `CHANGELOG.md` entry has every flag `false`, and `version` in `claude_plugins/panel-framework/.claude-plugin/plugin.json` is `0.6.0` (spec: Package: release check and `RELEASING.md`)
- [x] (cmd) After `/xpkg:finish_packages` releases v0.6.0, confirm that package `main` holds `claude_plugins/` and `docs/reference.md`, so `claude.sh` loads the panel-framework plugin and the reference link in `docs/product/educator-interface.md:8` resolves
- [x] (cmd) After `/xpkg:finish_packages`, confirm that `pyproject.toml` and `uv.lock` pin the `v0.6.0` tag, not a branch commit
- [x] (user) Commit or revert the uncommitted `resources/visual_checklist.md` and `skills/panel-framework/SKILL.md` changes in the package worktree (made by another process), then run `/xpkg:sync_pin`

## 5. Cleanup

- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
