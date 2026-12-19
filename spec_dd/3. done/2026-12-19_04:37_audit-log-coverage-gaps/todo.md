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
- [x] (cmd) Route the report admin change page's file link through the audited download, so every admin download writes `report.exported`
- [x] (cmd) Leave the messaging flags out of the `record.created` entry a site messaging config add writes, matching changes
- [x] (cmd) Fix `record.created` descriptions: `admin_hooks._field_entry` stores an allowed value under `value`, but `actions._field_clauses` renders only `new`, so add entries never show allowed values
- [x] (cmd) Show a user's name, not their email, as the target of a Django-admin `record.*` entry on a user (matching how `role.assigned` names user targets)
- [x] (cmd) Make the `record.exported` description name the admin's filters in words, not raw lookups like `is_staff__exact=1`

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Refresh the manual flow read-the-audit-log (affected by freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_target.html)
- [x] (cmd) Refresh the manual flow read-a-learners-history (affected by freedom_ls/educator_interface/panels/audit_log/data_table_panels.py)
- [x] (cmd) Refresh the manual flow force-delete-a-user (affected by freedom_ls/site_aware_models/admin.py)
- [x] (cmd) Refresh the manual flow open-a-cohort-report (affected by freedom_ls/educator_interface/panels/cohort/report_download.py)
- [x] (cmd) Update `freedom_ls/audit_log/README.md` (from `1. spec.md`, Vocabulary and Django admin hooks): the six `record.*`/`report.*` rows in the action table, the `via` key, the `rule` key on registration entries, the `site` value of `owner` on `messaging_config.changed`, the new site-level entries, and the `site_aware_models`/`accounts` → `audit_log` edges in the dependency list
- [x] (cmd) Add the nouns `record` and `report` to `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md` ("Changes"), with the meanings in `1. spec.md`'s Terminology table, and note the narrowed `record` under the words already taken
- [x] (cmd) Update `freedom_ls/role_based_permissions/README.md` (from `1. spec.md`, Documentation and downstream): system role assign and deactivate now write audit entries
- [x] (cmd) Update `claude_plugins/fls-dev/skills/educator-interface/SKILL.md` "Audit log and History tables" (from `1. spec.md`, Site-level entries and "History starts on"): site-wide rows and their note for site-level admins, no site-level entry on History tabs, and the "History starts on" line
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Review

- [x] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [x] (user) Review the code
- [x] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes

## 6. Cleanup

- [x] (user) Approve finishing the worktree
- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
