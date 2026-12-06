# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `claude_plugins/sdd/commands/README.md`.

## 1. Spec

- [x] (cmd) Run `/sdd:spec_from_idea` to research the idea and write the spec
- [ ] (user) Review the spec and edit where needed; after substantial hand edits, run `/sdd:spec_review`
- [ ] (user) Decide whether to add freedom-ls-concrete-template to the concrete-project list in .claude/fls-dev/config.md so /fls-dev:update_concrete_projects applies this spec's upgrade notes to it (spec Open questions)

## 2. Plan

- [x] (cmd) Run `/sdd:plan_from_spec` to generate the implementation plan and QA plan
- [ ] (user) Review both plans and edit where needed

## 3. Implementation and QA

- [x] (cmd) Run `/sdd:implement_plan` to execute the implementation plan
- [x] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [x] (user) Push the django-panel-framework `main` branch and tag a release (e.g. `v0.4.1`) from commit 13887b5 in the package's main worktree (QA bug B1: the attention row's quick-view icon sits level with the name on a phone; CHANGELOG `[Unreleased]` entry). Then ask Claude to bump the FLS pin to that tag, run `uv lock` and the pin check; landing stays blocked by the pin check until then
- [x] (user) Tag and push django-panel-framework v0.5.0: in the package's main worktree run `git tag v0.5.0 && git push origin main v0.5.0`. Release commit 61506ed is local only, because the permission check blocked the push. v0.5.0 holds the item above's fix (13887b5), the rebuilt stylesheet, `region_id_for` and `EditAction.success_message`, so it replaces the v0.4.1 tag
- [x] (user) After v0.5.0 is pushed, ask Claude to bump the django-panel-framework pin in pyproject.toml from @v0.4.0 to @v0.5.0, run `uv lock` and rebuild_after_rebase.sh, run the FLS suite and commit
- [x] (cmd) The three package items above need no action from you now: `/sdd:finish_worktree` runs `/xpkg:finish_packages` as a finish hook, which tests the package's `main`, tags and pushes `v0.5.0`, bumps the FLS pin and runs `uv lock`. CLAUDE.md `## Extracted packages` authorises those pushes
- [ ] (user) Review the new `xpkg` plugin (`claude_plugins/extracted-packages`), the `## Finish Hooks` list added to `sdd`, and the push authorisation in CLAUDE.md `## Extracted packages`. Restart Claude with `./claude.sh` to load the plugin
- [ ] (user) Set up the business dashboard project for the panel framework: copy `claude_plugins/extracted-packages` into it, run `/xpkg:init` there, and register `django-panel-framework` in its `.claude/xpkg/config.md`
- [x] (user) Decide: remove the "PLUGINS NOT LOADED" `SessionStart` hook from `.claude/settings.json`. It aborts any session not started with `./claude.sh`, so it has to go before `claude.sh` can be renamed or deleted. No plugin installs or needs it any more. DECISION: the hook stays in this project; the ds plugin no longer installs it
- [ ] (user) Review the code and the QA report
- [x] (user) Put `UV_NO_SYNC=1` in your shell profile and in the `env` block of `.claude/settings.local.json`, so `uv run` and the pre-commit hook keep a linked package worktree (spec Requirements §4)
- [x] (user) Decide whether migration educator_interface 0004 may stop with ProtectedError on a database where an audit_log AuditLogEntry points at the old freedom_ls_panel_framework content type (AuditLogEntry.target_content_type is PROTECT). Check production for such rows before deploying, then either keep the migration or have it handle those rows
- [x] (user) Decide how to land the new `DEVELOPING_WITH_A_HOST.md` and README link, uncommitted in the paired django-panel-framework worktree. Committing them here moves the package off the locked `v0.1.0` commit, so the FLS landing check fails until a new tag is pinned. Either commit them on the package's `main` instead, or commit, tag `v0.1.1` and bump the FLS pin
- [x] (user) Decide whether FLS needs its own scan for private panel_framework imports. The package dropped test_hosts_import_only_public_names, which scanned FLS, so no guard now stops FLS importing a private framework name. If yes, add an FLS invariant test that imports only names from the package's public lists
- [x] (user) Decide whether to keep htmx.config.defaultSettleDelay = 0 in the package's Playwright conftest (django-panel-framework tests/playwright/conftest.py). It stops test_editable_list_flow failing about 1 run in 5 on SQLite, where a click inside htmx's 20ms settle window was dropped. If not, find why htmx drops that request and fix it in the package
- [x] (user) Review the package's v0.2.0 change (default shell, committed compiled stylesheet, vendored htmx and Alpine, CUSTOMISING.md) in the paired django-panel-framework worktree, commit cd9351e
- [x] (user) Decide whether to fast-forward the package's `main` to `v0.2.0`. The tag is on the branch `extract_panels_framework-5-package-and-install`; `main` is still at the `v0.1.0` commit
- [x] (user) Decide whether FLS's educator and account shells should later be rebuilt on the package's `panel_framework/shell/base.html`. They still carry their own copy of the shell
- [x] (user) Decide how the bulk selection bar fits at 375 and 768 (QA bug B4): with four promoted actions plus More it wraps taller than the toolbar it replaces (245px vs 185px at 375, 97px vs 67px at 768). Either move actions into More below some width, or drop the "at the toolbar's height" rule for narrow widths
- [x] (user) Tag a new django-panel-framework release (e.g. v0.2.1) from the paired package worktree and bump the FLS pin: package commits dffa49e, a926524 and 94cc6a9 fix QA bugs B1–B3, but installs of the pinned v0.2.0 do not get them
- [x] (user) Decide whether a failed setup-email send should start the 15-minute resend cooldown and log "Setup email resent" (QA escalation on test 6.10; record_and_resend_setup_email, same on main)
- [x] (user) Check the cohort Report tab load time: the report body for QA Report XL Cohort (40 learners) took about 50 seconds on the dev server with the debug toolbar on, and once left the dev server unresponsive. Not measured before the QA fixes, so decide whether it needs a look.
- [x] (user) Choose a layout for the learner Courses tab (options A, B, C in `learner_courses_layout_option_*.drawio.svg`), then capture the feedback as a rule and implement it. DECISION: option c
- [x] (user) Keep or delete the three untracked `learner_courses_layout_option_*.drawio.svg` files in this spec directory. Each is over the 1 MB limit of the commit hook (they embed screenshots), so they are not committed. To keep them, shrink or remove the embedded images first
- [x] (cmd) Panel add/create actions render in the panel header (renders_in_header in the panel framework; FLS add actions moved; invariant test_panel_action_placement; skills updated)
- [x] (user) Review and commit-check the paired django-panel-framework change for `renders_in_header` (CHANGELOG `[Unreleased]` entry), then release a tag with it and bump the FLS pin
- [x] (user) Push the django-panel-framework `main` branch and the local tag `v0.4.0` (commit 7b1e97f, in the package's `main` worktree: renders_in_header, INLINE_FORM_TEMPLATE in __all__, the md–lg selection bar fold). Then ask Claude to bump the FLS pin to `@v0.4.0`, run `uv lock` and the pin check; landing stays blocked by the pin check until then
- [x] (user) Decide whether to delete the remote branch `extract_panels_framework-5-package-and-install` on github.com/preludetech/django-panel-framework (at v0.3.0's commit a751065). Package work now happens on `main`, which contains it, and the local branch and worktree are already gone
- [x] (user) Decide what to do about QA bug: B1 attention-row quick-view icon sits 12px below the learner name at 375 (fix is in the django-panel-framework package's quick_view_button.html; needs a package release and re-pin) (TDD: failing test first, then fix)
- [x] (user) Decide what to do about QA bug: B2 'Deselect all' after Select all clears the whole selection instead of returning to the page selection (package alpine-components.js; needs a package release and re-pin) (TDD: failing test first, then fix)
- [x] (user) Decide what to do about QA bug: B3 cohort report summary table's sticky Learner column takes most of a 375 phone's width, clipping the other columns and the quiz-confusion tables (an attempt was reverted; needs the package avatar chip to truncate and a decision on the pinned column's phone width) (TDD: failing test first, then fix)
- [x] (user) Decide whether a panel header action stacks under the heading on a phone (the plan says 'Register for a course' sits under 'Courses' at 375; the panel-framework rule only says it wraps on a narrow card), then change the package's cotton/panel-card.html or the plan row 5.8 (QA bug B6)
- [x] (user) Decide what to do about QA bug: B9 confirm dialog's optional Reason field sits flush with the dialog edges, outside the body padding (package reason_field.html; needs a package release and re-pin) (TDD: failing test first, then fix)
- [x] (user) Decide whether /accounts/password/set/ keeps its deliberate entrance layout or takes the panel shape QA plan row 8.5 describes, then change the template or the plan (QA bug B11)
- [x] (user) Decide whether the panel-framework reference page's Reason dialog examples should refuse an empty reason or are static renders like the Editable list, then fix the package's reference/_examples.html or the plan row 9.10 (QA bug B12)
- [x] (user) Correct the educator-interface skill's Learner Courses tab rule: a not-started registration does have a course progress record (it is created at registration); 'not started' is the record's own not-started status, which the fix in f91ac2419 now uses
- [x] (cmd) Fix the flaky create cohort dialog footer test (it passed only while the bottom sheet was sliding up)
- [x] (cmd) Fix the PR 304 plugin review findings: ds init installs no session hook; plugin-base installs wrapper scripts with a valid plugin path; fls-dev finds the xpkg scripts through `.claude/fls-dev/config.md`; xpkg checks origin when starting a package, checking a landing and syncing a pin
- [x] (user) Decide whether `claude_plugins/fls-dev/scripts/install_dev.sh` should stop reaching `django-stack/scripts/install_pre_commit_hook.sh` by relative path and read it from a key in `.claude/fls-dev/config.md` instead, as the xpkg scripts now are. DECISION: fls-dev follows the convention everywhere
- [x] (cmd) fls-dev reaches `sdd`, `ds` and `xpkg` through `sdd directory`, `ds directory` and `xpkg directory` under `## Plugins` in `.claude/fls-dev/config.md`, never by path (guard: `tests/test_fls_dev_reaches_plugins_by_key.py`)

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
- [ ] (user) Rebuild and publish the `fls-base` image from `/home/sheena/workspace/lms/freedom_ls_infra/fls-base/Dockerfile` before deploying any FLS commit that carries the `django-panel-framework` pin (spec Requirements §6). The plan checks only stage 2's dependency install; a whole `docker build` is not run because stage 1 fails on FLS's own `package.json`
