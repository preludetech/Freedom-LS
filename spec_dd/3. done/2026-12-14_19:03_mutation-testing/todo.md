# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `claude_plugins/sdd/commands/README.md`.

## 1. Spec

- [x] (cmd) Run `/sdd:spec_from_idea` to research the idea and write the spec
- [x] (user) Review the spec and edit where needed; after substantial hand edits, run `/sdd:spec_review`

## 2. Plan

- [x] (cmd) Run `/sdd:plan_from_spec` to generate the implementation plan and QA plan
- [x] (user) Review both plans and edit where needed

## 3. Implementation and QA

- [x] (cmd) Run `/sdd:implement_plan` to execute the implementation plan
- [x] (user) Decide whether the go verdict in `findings.md` stands on two readings the run made: the go bar's "full run at the 8-child cap" was met by a one-child run (4:10:54), because 8 children change verdicts; and only 14 survivors existed, so 14 were triaged where the spec asks for at least 20. Accept both, or say what to measure instead, before writing the how-to note
- [x] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [x] (cmd) Test `_number_shape`: a non-number answer to a whole-number question is told to enter a whole number
- [x] (cmd) Test `_reject_bare_sections`: a bare `sections:` key is rejected with the full instruction to write `sections: []` or remove the key
- [x] (cmd) Test `_check_group`: a blank group name is rejected with the instruction to name it or remove the key
- [x] (cmd) Test `_check_group`: a group name with leading or trailing spaces is rejected naming the group
- [x] (cmd) Test `FormPage.derive_content_type`: a page entry with a `content` key is a form content item
- [x] (user) Review the QA report and ask for any further fixes
- [x] (cmd) Give a mutmut run its own test database and read the branch from the parent of mutants/ instead of copying .git
- [x] (cmd) Remove mutmut from the published [dev] extra and note the click 8.5.1 lock bump in the upgrade notes
- [x] (cmd) Add scripts/mutation_test.sh so every run uses one child
- [x] (cmd) Stop restating addopts in the mutmut pytest args
- [x] (cmd) Add -> None to the two new form_engine tests

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) On a go verdict only: write `docs/how tos/mutation-testing.md` (about a page: the commands to run one app, reading and fixing a survivor in `mutmut browse`, the child cap, and the known gotchas from `findings.md`), per the spec's Deliverables and Documentation sections; on no-go, skip it
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) Set the norm for when to run mutation tests (`docs/how tos/mutation-testing.md`, "When to run it") and add the follow-up ideas `mutation-testing-2-scoped-runs`, `mutation-testing-3-changed-files-per-spec` and `mutation-testing-4-app-sweep` to the roadmap

## 5. Review

- [x] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [x] (user) Review the code
- [x] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes

## 6. Cleanup

- [x] (user) Approve finishing the worktree
- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
