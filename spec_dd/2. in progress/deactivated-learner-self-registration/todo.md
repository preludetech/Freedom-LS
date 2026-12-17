# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `commands/README.md` in this plugin.

## 1. Spec

- [x] (cmd) Run `/sdd:spec_from_idea` to research the idea and write the spec
- [x] (user) Review the spec and edit where needed; after substantial hand edits, run `/sdd:spec_review`

## 2. Plan

- [x] (cmd) Run `/sdd:plan_from_spec` to generate the implementation plan and QA plan
- [x] (user) Review both plans and edit where needed

## 3. Implementation and QA

- [x] (cmd) Run `/sdd:implement_plan` to execute the implementation plan
- [x] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [x] (user) Review the QA report and ask for any further fixes

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:document`: in `docs/user_manual/reference/about-audit-log-entries.md:83`, keep "Self-registered for" only as the label on entries written before this change (spec "Documentation and downstream"; leave line 99 alone)
- [x] (cmd) Run `/sdd:document`: in `freedom_ls/audit_log/README.md` lines 81, 87 and 162-163, say `self_register` no longer writes `learner.reactivated` (spec "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: in `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md` lines 97 and 116-120, say `ensure_learner` is get-or-create and never reactivates, and only staff reactivate a Learner. In the **paused** row, note that the refusal message "Your access through <organisation> is paused" uses "paused" for a deactivated Learner (spec "Documentation and downstream")
- [x] Refresh the manual flow deactivate-a-learner (affected by freedom_ls/educator_interface/templates/educator_interface/modal/deactivate_learner_confirmation.html)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Review

- [x] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [x] (user) Decide what to do about review finding: QA seeds that still call ensure_learner leave a learner deactivated by a QA run deactivated on re-run (freedom_ls/qa_helpers/management/commands/)
- [x] (user) Review the code
- [x] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes

## 6. Cleanup

- [ ] (user) Approve finishing the worktree
- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
