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
- [x] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Review the code and the QA report

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Add rows for presence rule, interaction, `LastInteraction`, auto exit and enforced page, and "interaction" under the taken words beside **last active**, in `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md` (spec, "Documentation and downstream")
- [x] (cmd) Add `presenceClock` to the component inventory in `claude_plugins/fls-dev/skills/alpine-js/SKILL.md` (spec, "Documentation and downstream")
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) PR 302 review fix: clear the presence snapshot on sign-out
- [x] (cmd) PR 302 review fix: an idle enforced page claims an unowned clock at zero
- [x] (cmd) PR 302 review fix: a ping on a stale record exits instead of re-stamping
- [x] (cmd) PR 302 review fix: a rejected submit-and-exit re-renders with its presence clock
- [x] (cmd) PR 302 review fix: HTMX responses keep the auto-exit message queued
- [x] (cmd) PR 302 review fix: `PresenceMiddleware` resolves with `request.urlconf`
- [x] (cmd) PR 302 review fix: remove the duplicated warning default and index lookup
- [x] (cmd) PR 302 review fix: the part rule lookup costs no query per part
- [x] (user) Decide what to do about `test_player_page_query_count_is_bounded`, which fails on the branch when run alone (62 queries, budget 61) and passes in the full run

## 5. Cleanup

- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
