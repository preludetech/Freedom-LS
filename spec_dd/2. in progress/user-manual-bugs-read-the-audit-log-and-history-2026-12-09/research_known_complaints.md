# Research: known complaints about audit logs that omit the affected person

Scope: web search only (standard mode). Evidence is thinner for Moodle, Canvas, Blackboard, Open edX, Google Workspace and M365 than for Atlassian, GitHub and GitLab. Nothing found was specific to LMS quiz or mark entries. I could not confirm any complaint about Canvas, Blackboard or Open edX targets missing the person. Treat those as unverified.

## Complaint patterns

1. **Entry names an object, not the person it was done to.**
   - Canvas Admin Tools grade-change search is built around grader and student, so the student is a first-class field.
   - GitHub's audit log has a dedicated `user` field, documented as "the user affected by the action". It also has `user_id`.
   - Moodle's core log has a "related user" concept, and a third-party plugin exists because core search lacks an "Affected User" filter.
   - Implication: the learner belongs on the row as a person. Our Target column should show the learner next to the object label. This matches the answers.

2. **IDs or keys shown where a name should be.**
   - Jira Data Center shows a "user key" instead of a username in the audit log.
   - Jira Cloud's AssociatedItems name field shows IDs.
   - Jira Align connector: "User ID visible in Audit Log instead of ID + user name".
   - Implication: never render a bare ID or slug. Render a name chip linked to the person.

3. **Names vanish or change when the person is deleted or renamed.**
   - Atlassian: a deleted account's audit event can lack the email (marked "expected behavior"). Confluence has a request to "retain and display deleted user names".
   - GitLab shows a generic "ghost user" for deleted users.
   - WordPress logs show "User missing" for deleted accounts.
   - Moodle: log reports have thrown errors while looking up a user's full name (MDL-71835), and deleted-user rows leave blank lines in reports (MDL-84228).
   - Implication: rendering from the entry's `subjects` fixes entries already written, and a rename shows the current name. The renderer must still handle a missing or deleted subject without error or a blank cell. Show a stable fallback such as "Deleted learner". Decide whether to also keep a name snapshot. The answers say not to write the name into `target_label`, so the fallback has to be explicit.

4. **Export differs from the screen.**
   - Atlassian users report that the CSV carries the account ID in its data column while the UI differs.
   - A Jira bug notes its fix covered neither the REST API nor the export.
   - Implication: the CSV Target must use the same text as the table, from one shared function. This matches the answers. Add a test that compares the two outputs.

5. **Cannot filter or search by the affected person.**
   - Canvas search requires picking users from a dropdown, and the assignment and course ids must be known first.
   - Moodle's "Affected User" filter is third-party only and is reported as slow.
   - GitHub supports `user:` search.
   - Implication: this is a likely follow-up request, but it is out of scope here ("don't build what is not requested"). Note it as a possible future item. Storing the learner in `subjects` keeps it feasible.

6. **Permissions and scoping surprises.**
   - Canvas sub-account admins cannot see grade changes.
   - GitHub defaults to the last 3 months.
   - Implication: minor for this fix. Do not make the learner chip a link that a viewer cannot open, or at least check the link target's permission.

## What this implies for the fix

- One rule for the Target column, applied to every entry whose subject is a learner (as answered).
- Render the learner from `subjects` as a person chip linked to their page, next to the object label.
- Handle a deleted or missing learner explicitly.
- Share one render function between the table and the CSV, with a parity test.
- Do not rewrite stored `target_label`.
- Add a test that old entries show the learner.

## Sources

- https://jira.atlassian.com/browse/ACCESS-2149
- https://jira.atlassian.com/browse/CONFCLOUD-81984
- https://community.atlassian.com/forums/Jira-questions/Jira-REST-API-Audit-Logs-AssociatedItems-Name-Field-Shows-IDs/qaq-p/2890220
- https://jira.atlassian.com/browse/JRASERVER-71189
- https://jira.atlassian.com/browse/JIRAALIGN-2363
- https://gitlab.com/gitlab-org/gitlab/-/issues/332620
- https://wordpress.org/support/topic/log-file-shows-user-missing-when-account-is-deleted/
- https://tracker-old.moodle.org/browse/MDL-71835
- https://tracker-old.moodle.org/browse/MDL-84228
- https://tracker-old.moodle.org/browse/MDL-75591
- https://moodle.org/plugins/report_extendedlog
- https://developerdocs.instructure.com/services/canvas/resources/grade_change_log
- https://community.canvaslms.com/docs/DOC-2999
- https://docs.github.com/en/enterprise-cloud@latest/admin/monitoring-activity-in-your-enterprise/reviewing-audit-logs-for-your-enterprise/searching-the-audit-log-for-your-enterprise

status: ok
