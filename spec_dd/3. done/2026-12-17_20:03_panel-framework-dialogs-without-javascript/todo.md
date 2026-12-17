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
- [x] (user) Decide whether to keep or discard nine uncommitted files a formatter rewrapped in /home/sheena/workspace/software_factory/django-panel-framework.git/panel-framework-dialogs-without-javascript (`git status` there lists them: panel_framework/CUSTOMISING.md, panel_framework/forms.py and seven test files). They were rewrapped at a narrower line length than the package uses and hold no real change; to discard, run `git checkout -- .` in that directory
- [x] (user) Decide whether the JavaScript-off Search button in Add staff member should have a gap under the email field: it sits flush against the field (see spec_dd/2. in progress/panel-framework-dialogs-without-javascript/screenshots/fixed/page-2026-12-17T03-41-48-190Z.png), as it did before this run. If yes, ask for the fix
- [x] (user) Review the QA report and ask for any further fixes
- [x] (user) Decide whether deactivating a registration should show a success message: the plan expected one after a JavaScript-off deactivation, but `LearnerRegistrationDeactivation` (`freedom_ls/educator_interface/panels/common/registration_actions.py`) sets none, with or without JavaScript, so the test asserts none. If yes, `/sdd:qa_fix` adds it
- [x] (user) Decide what Enter does in the Add role email field with JavaScript off: the `<noscript>` Search submit comes before Next in `freedom_ls/educator_interface/templates/educator_interface/modal/add_staff_member.html`, so Enter runs Search and the person must press Next. If Enter should go to Next, `/sdd:qa_fix` reorders the submits (the package's form dialog uses a hidden first submit for this)
- [x] (user) Decide whether the package's `shell/navigation.html` (the include-it-yourself navigation dialog, in /home/sheena/workspace/software_factory/django-panel-framework.git/panel-framework-dialogs-without-javascript/panel_framework/templates/panel_framework/shell/navigation.html) should also take `inert` behind a server-opened dialog: only `shell/base.html` does today, as the plan listed, and the CHANGELOG tells hosts with their own shell to add it. If yes, `/sdd:qa_fix` adds it in the package worktree
- [x] (user) Decide what to do about QA bug B2 (qa_report.md): deactivating a registration that someone else deactivated meanwhile answers a bare 404 with JavaScript off. Either show a refusal in the dialog or keep the 404; if a refusal, `/sdd:qa_fix` builds it
- [x] (user) Decide what to do about QA bug B3 (qa_report.md): with JavaScript on, a table loses its sort and page when a dialog's success refreshes it by event. This is older than this branch and lives in the panel framework package. Decide whether a table keeps its own state through an event refresh; if yes, `/sdd:qa_fix` makes the change in the package worktree
- [x] (user) Decide what to do about QA bug B4 (qa_report.md): with JavaScript off, Add staff member lists the search matches as plain text that cannot be picked, so the person must type the full email. Decide how a match is picked (for example a link or a radio per match); `/sdd:qa_fix` then builds it

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:document`: in the paired package worktree, update the skills `claude_plugins/panel-framework/skills/dialogs-and-quick-view/SKILL.md` (its JavaScript-off paragraph: every single-record dialog, not only bulk; the trigger is a plain link; the `next` contract; `inert` and one `autofocus` on a server-opened dialog) and `actions-and-bulk-actions/SKILL.md` (the `next` contract, the plain-POST mapping to a 303 or a page at the response's status, the refresh submit name), plus `components-and-templates` and `host-contract` (the new public `return_url_tags` library), from the spec's "Documentation and downstream" section
- [x] (cmd) Run `/sdd:document`: in the paired package worktree, update `panel_framework/CUSTOMISING.md` and `CHANGELOG.md` with the `next` contract, the plain-POST mapping, the new `dialog_forms_that_cannot_post_plainly` rule, and the upgrade note that a hand-written dialog form needs method, action, CSRF and `next` and that a shell not extending `shell/base.html` must put `inert` on its page behind a server-opened dialog, from the spec's "Documentation and downstream" section
- [x] (cmd) Run `/sdd:document`: name `dialog_forms_that_cannot_post_plainly` among the invariants FLS runs in `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`, from the spec's "Documentation and downstream" section
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Review

- [x] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [x] (user) Decide what to do about review finding: the Messaging settings dialog cannot be saved or closed with JavaScript off, and the dialog-forms invariant does not scan messaging_policy modals (/home/sheena/workspace/lms/freedom-ls-worktrees/panel-framework-dialogs-without-javascript/freedom_ls/messaging_policy/templates/messaging_policy/modal/registration_messaging_settings.html)
- [x] (user) Decide what to do about review finding: the logo, add-learner result and conversation oversight dialogs open over an inert page with no working Close or Cancel with JavaScript off (/home/sheena/workspace/lms/freedom-ls-worktrees/panel-framework-dialogs-without-javascript/freedom_ls/educator_interface/templates/educator_interface/modal/change_organisation_logo.html)
- [x] (user) Decide what to do about review finding: with JavaScript off, ticking a cohort the chosen role cannot be given on answers a 403 dialog rather than a form error (/home/sheena/workspace/lms/freedom-ls-worktrees/panel-framework-dialogs-without-javascript/freedom_ls/educator_interface/panels/staff/actions.py)
- [x] (user) Decide whether conversation oversight should open with JavaScript off: its trigger is a plain link, but `ViewConversationAction` answers a plain GET with 404 so a prefetch cannot record a false view (/home/sheena/workspace/lms/freedom-ls-worktrees/panel-framework-dialogs-without-javascript/freedom_ls/educator_interface/panels/learner/messages.py)
- [x] (user) Review the code
- [x] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [x] (user) Decide what to do about QA bug B2 (qa_report.md): with JavaScript off, the conversation oversight trigger on a learner's Messages tab (freedom_ls/educator_interface/templates/educator_interface/panels/learner_other_conversations.html) is a button with only hx-get, so pressing it does nothing. Either make it a plain link that loads the 404 page, as the QA plan expects, or keep the dead button; if a link, `/sdd:qa_fix` changes it (TDD: failing test first, then fix). Decided: keep the button that does nothing without JavaScript; no code change. `/sdd:qa_fix` corrects Test 7 step 4 of `3. frontend_qa.md` to expect that
- [x] (user) Decide what to do about QA bug B3 (qa_report.md): with JavaScript off at phone and tablet widths, the shell navigation shows as a full-width list above every educator page's content. This predates this branch. Decide how the navigation should look without JavaScript (for example, collapsed behind a disclosure, or left as it is); `/sdd:qa_fix` then builds it (TDD: failing test first, then fix). Decided: collapse it behind a disclosure (a "Menu" toggle that works without script) so the content comes first
- [x] (cmd) Build the B3 decision with `/sdd:qa_fix`: with JavaScript off at phone and tablet widths, the shell navigation collapses behind a "Menu" disclosure that works without script, so the page content comes first. Capture the rule with `sdd:capture-feedback` first; the shell navigation may live in the panel framework package, in which case the change goes in the paired package worktree (TDD: failing test first, then fix)

## 6. Cleanup

- [x] (user) Approve finishing the worktree
- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
