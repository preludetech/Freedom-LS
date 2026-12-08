# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `claude_plugins/sdd/commands/README.md`.

## 1. Spec

- [x] (cmd) Run `/sdd:spec_from_idea` to research the idea and write the spec
- [ ] (user) Review the spec and edit where needed; after substantial hand edits, run `/sdd:spec_review`

## 2. Plan

- [x] (cmd) Run `/sdd:plan_from_spec` to generate the implementation plan and QA plan
- [ ] (user) Review both plans and edit where needed

## 3. Implementation and QA

- [x] (cmd) Run `/sdd:implement_plan` to execute the implementation plan
- [x] (user) Smoke-start: `./claude.sh` in FLS and First-Class-LMS lists `ds`, `sdd`, `plugin-base` and `writing` under `/plugin` with no "path escapes" or "dependency not installed" error; `/writing:answer`, `/writing:unslop` and `/writing:writing-for-agents` load and `/productivity:answer` is gone; in a fresh FLS worktree `/sdd:start` reaches worktree creation, `.claude/ds/scripts/run_tests.sh` runs a test file and `.claude/fls-dev/scripts/install_dev.sh` installs the pre-commit hook (spec section "Testing")
- [ ] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [ ] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Review the code and the QA report
- [x] (user) Before the First-Class-LMS smoke-start, run its setup (`install_dev.sh`, `uv sync`, `npm i`) in /home/sheena/workspace/first_class/First-Class-LMS.git/move-generic-plugins-to-control-plane, which was skipped; its `submodules/Freedom-LS` was cloned with `--reference` to the `main` worktree's objects, so run `git -C submodules/Freedom-LS repack -a -d` and delete its `objects/info/alternates` if that worktree may be pruned

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) In `docs/app_conventions.md`, rewrite "Three pre-commit and CI hooks enforce them": `lint-imports` still runs in pre-commit and CI, while `app-map-fresh` and `test-mirroring` now run only on demand through the ds plugin (`/ds:app_map`, `check_test_mirroring.py`) (spec section "Requirements › FLS")
- [x] (cmd) In `claude_plugins/fls-dev/skills/testing/SKILL.md`, update the CI paragraph: test jobs run plain `uv run pytest` with `scripts/run_record.py` writing the group reports, `test-verdict` no longer checks the partition, and `check_test_partition.py` is an on-demand tool (spec section "Requirements › FLS")
- [x] (cmd) In control_plane_plugins `README.md`, say how to run its tests (`uv sync`, `uv run pytest`, `uv run playwright install chromium` then `uv run pytest -m playwright`), and that FLS and First-Class-LMS load the checkout in place through `--plugin-dir`, so an edit needs `/reload-plugins` and no `version` bump; commit and push on control_plane_plugins `main` (spec section "Documentation and downstream")
- [x] (cmd) In `spec_dd/1. next/roadmap.md`, make the bullets for `educator-interface-helptext-and-plugin-hygene-2` and `-4` say `move-generic-plugins-to-control-plane` delivers the control-plane plugin loading and the `plugin-base` location they assume (spec section "Documentation and downstream")
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) PR 311 review: `tests/test_claude_launcher.py` sets `PANEL_FRAMEWORK_PLUGINS` to a missing path so the plugin-dir list is the same on every machine
- [x] (cmd) PR 311 review: `claude.sh` says `CONTROL_PLANE_PLUGINS` only moves the launcher, and its error says to clone the checkout at that path
- [x] (cmd) PR 311 review: the allow-list tests in `tests/test_update_concrete_projects.py` keep the FLS docs when the sdd checkout is missing
- [x] (cmd) PR 311 review: drift tests keep `scripts/run_record.py` equal to ds's `ds_run_record.py` and its `OUTCOME_SEVERITY` equal to ds's runner
- [x] (cmd) PR 311 review: `dev_db/diagnose.py` warns when the Playwright reaper fails to run
- [x] (cmd) PR 311 review: restore the `--lf` scan over the plugins left in `claude_plugins/`
- [x] (cmd) PR 311 review: cut the `test-verdict` CI job down to its `jq` check
- [x] (cmd) PR 311 review: narrow the `CLAUDE.md` home-folder rule to except the control_plane_plugins checkout
- [x] (user) Before finishing: port any FLS `main` commit that touched `claude_plugins/{django-stack,sdd,productivity,plugin-base}/` after the graft into control_plane_plugins `main` (`git format-patch --stdout --relative=claude_plugins/<dir>` piped to `git am --directory=plugins/<dir>`), keeping the directories deleted in FLS

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
- [ ] (user) First-Class-LMS: move the `submodules/Freedom-LS` pointer on its `move-generic-plugins-to-control-plane` branch to the cutover commit as it landed on FLS `main`, merge the PR, then `git worktree remove` its worktree and delete the branch locally and on the remote
