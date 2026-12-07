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
- [x] (user + cmd) Pilot, in a new `./claude.sh` session so the `user-docs` plugin is loaded: run `/user-docs:document_flow continue-a-course` (spec "Scope", the pilot)
- [x] (user + cmd) Pilot, same session: run `/user-docs:document_flow message-a-learner`, then confirm `claude_plugins/user-docs/scripts/check_manual.sh docs/user_manual` prints nothing and both messaging pages say "Part N of 2" (spec "Success criteria")
- [x] (cmd) Page standard explains choices, adds concept pages and multi-task pages, and puts a blank line between an image and its caption; `check_manual` enforces the caption layout
- [x] (cmd) Re-run `/user-docs:document_flow continue-a-course`: step 1 selects the course card, and names what Details does
- [x] (cmd) Re-run `/user-docs:document_flow configure-messaging`: the admin page explains each setting, Inherit and the offered educator roles, and `admin/about-educator-roles.md` exists
- [x] (cmd) Run `/user-docs:document_flow message-a-learner`: `educator/message-a-learner.md` covers starting a conversation and replying, and replaces `educator/reply-to-a-learner.md`
- [x] (cmd) Run `/user-docs:document_flow read-a-learners-conversations`: `educator/read-a-learners-conversations.md` shows how organisation and site admins read a learner's conversations
- [x] (cmd) Confirm `claude_plugins/user-docs/scripts/check_manual.sh docs/user_manual` prints nothing
- [x] (cmd) Concept pages live once in `reference/`, each listed under `## Reference` in the index of every audience its front matter names; `check_manual` enforces it, and the two About pages moved there
- [x] (user) Delete the stale untracked `freedom_ls/panel_framework/` (an old built `reference.css`; main moved the panel framework into the `django-panel-framework` package). The remote full test run refuses to start while it is there
- [x] (cmd) Bring the educator and admin task pages in line with the first-step rule in `claude_plugins/user-docs/resources/page_standard.md`: `message-a-learner` and `read-a-learners-conversations` open with how to reach the educator interface, `choose-who-learners-can-message` with how to reach the admin. Re-run `/user-docs:document_flow` for each flow
- [x] (cmd) user-docs: support actors that work outside the browser (persona email/password `none`, code-block steps, `url_paths: []`), and add the `author` audience
- [x] (cmd) Write user-manual pages for the SACAA compliance specs in `spec_dd/3. done/`: run `/user-docs:document_flow` for shuffle-a-quiz, draw-quiz-questions, quiz-declaration, quiz-time-limit, quiz-attempt-limits, inactivity-auto-exit, review-a-quiz-attempt, question-bank-access, force-delete-a-user, publish-course-content, retire-content
- [x] (cmd) PR review: `update_concrete_projects` Step 5 stages only `spec_dd/fls_integration`, so the report is committed when `spec_dd/1. next` is gone
- [x] (cmd) PR review: `/fls-dev:init` fills the `author` audience
- [x] (cmd) PR review: bug ideas carry the run date in their name, and a same-day re-run adds to the idea
- [x] (cmd) PR review: `collect_images.sh --set-aside` clears earlier captures before a flow, and a flow-stopping bug's captures go to `bugs-<flow id>`
- [x] (cmd) PR review: `update_user_manual` skips a seed of `none`
- [x] (cmd) PR review: `check_manual` falls back to `config.md` when the local image limit is blank
- [x] (cmd) PR review: `check_manual` reports a missing index and an index `index.md` does not link
- [x] (cmd) PR review: `check_manual` ignores links and images inside code fences
- [x] (cmd) PR review: `update_user_manual` adds todo lines through the `Todo helper` config key
- [x] (cmd) PR review: move the DemoDev no-users bootstrap out of agent memory into `qa_data_helper.md`
- [x] (cmd) user-docs for concrete projects: layered flow map (inherit by default; Override, Replaces, Omit, project flows), `Upstream flow map` and `Upstream manual` keys, inherited flows start from the upstream page and treat customised screens as a hint, new `/user-docs:render_manual` (resumable re-render, every screenshot retaken), `update_user_manual` expands a moved upstream pointer, `check_manual` reports links leaving the manual, fls-dev wiring
- [ ] (user) Pilot `/user-docs:render_manual` in First-Class-LMS once this branch is in its submodule: `/fls-dev:init` fills the two Upstream keys, then render `continue-a-course`
- [ ] (user) Install the drawio plugin from the control-plane marketplace (`/plugin install drawio@control-plane-plugins`) so user-docs runs can call `drawio:drawio-diagrams`
- [ ] (cmd) Capture educator screenshots for the author settings pages' "What educators see" sections (the course-outline quiz preview: attempts allowed, time limit, draw lines) on the next render of those flows
- [x] (cmd) Fix the landing-run failures: the bug-classification table test after its new not-a-bug row, and the flaky personal-details focus test (django-panel-framework appModal refocuses the trigger on closeModal)


## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
