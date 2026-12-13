# Research: how reference implementations solve the three bugs

Provenance: items marked (searched) were confirmed by a web search this session. Items marked (recalled) come from prior knowledge of the product and were not re-verified. Check them before relying on them in a spec.

## Bug 1: person column truncated despite spare width

- TanStack Table (searched): columns default to size 150, min 20, max MAX_SAFE_INTEGER. Widths are plain numbers that the app maps to CSS. The library does not truncate. Truncation comes from the app's CSS (`overflow:hidden; text-overflow:ellipsis; white-space:nowrap`) on a constrained cell.
- AG Grid (recalled): `autoSizeColumns` / `autoSizeStrategy: fitCellContents` measures the widest cell and sets the column to that width. Ellipsis shows only when a column has a fixed width or is shrunk by `fitGridWidth`. The model is "size to content first, truncate only when the container runs out."
- Tailwind UI tables (recalled): the person cell is a flex row with an avatar and a two-line block (name, then email in muted text). The cell is not width-capped. `truncate` appears only with an explicit `max-w-*` on a narrow breakpoint, and the table sits in an `overflow-x-auto` wrapper.
- GOV.UK table (recalled): no truncation at all. Text wraps, and the table scrolls horizontally on small screens. Names are never cut.
- Common pattern: a person column holds the full name and email on two lines. It wraps or grows with `table-layout:auto`. If truncation is needed, it uses `min-w-0` with `truncate` on an inner block, and a `title` attribute or tooltip carries the full value. A fixed `max-w` on the column that is smaller than the free width is the typical cause of "cut short with room to spare".
- Takeaway for FLS: look for a `max-w-*`, a `w-*` or a `truncate` class on the Learner cell or its `th`. Removing the cap, or letting the column take the leftover width, matches every reference.

## Bug 2: "Not started" for a learner with only failed attempts

- Moodle activity completion (searched): the quiz has separate completion conditions: view, receive a grade, require passing grade. Reports distinguish "Completed (passed)" from "Completed (did not achieve pass grade)", shown as a green tick and a red cross. A user thread reports a failed quiz showing "Completed (did not achieve pass grade)", so a fail is still a recorded outcome and is not "not started". Moodle tracks completion per activity and does not roll it up into a single "not started" label for a learner.
- Moodle course progress (recalled): the activity completion report has per-activity states (incomplete, complete, complete-pass, complete-fail). "Not started" is not a distinct learner state. A learner with no completions simply shows blanks.
- Canvas (recalled): the Student Context Card, New Analytics and the gradebook show Missing, Late and Submitted. A submitted quiz that scored low is "submitted", not "missing".
- Open edX (recalled): progress is the grade percentage. The instructor dashboard and gradebook separate "attempted" from "scored", and a problem with attempts used but 0 points still counts as attempted.
- Docebo, TalentLMS, LearnDash (recalled): enrollment status moves from "Not started" / "Enrolled" to "In progress" on first launch, first access or first attempt. It does not wait for a pass. "Completed" requires the pass. LearnDash quiz statistics log failed attempts separately.
- Takeaway for FLS: the references derive "in progress" from any activity (an attempt, a view, a launch) and reserve "completed" for a pass. Deriving status only from the completion percentage is the outlier. A common fix is to add an "any attempt or any activity" check: 0% completion with at least one attempt gives IN_PROGRESS. The failed-attempt flag can stay beside it.

## Bug 3: delegated admins reading a learner's audit history

- Moodle (searched partly, rest recalled): the logs report is gated by the capability `report/log:view`. It is granted at a context (system, category, course). It does not by itself imply group scoping. In courses with separate groups, a user without `moodle/site:accessallgroups` sees only logs for their own groups' members. The permission is checked in the course context, with a group filter. Access is therefore scoped to the delegated unit, and global access is a separate, higher capability.
- Google Workspace admin (recalled): delegated admin roles carry privileges scoped to an organizational unit or group. Audit and reports privileges can be granted to a delegated role. Events about users outside the delegated OU are not shown to that role, and the full audit log needs a super admin or a role with the reports privilege on the root.
- Microsoft 365 / Entra (recalled): audit log search needs the View-Only Audit Logs or Audit Logs role. Administrative unit scoped roles limit directory actions to AU members. Unified audit log access is largely tenant-wide, so the scoped-view pattern is weaker there. Entra audit logs can be filtered per administrative unit in some roles.
- Open edX (recalled): course staff and instructor roles are scoped to a course. They can see that course's learner data and cannot see other courses'. Global staff see everything.
- Takeaway for FLS: references that support delegation use "the same tab, filtered to the viewer's scope". The scope is the cohort or group for the learner's membership. They do not hide the tab entirely. FLS already shows the cohort History to a cohort admin. The equivalent for a learner is `LearnerHistoryPanel.has_permission` returning True for staff with the cohort-level permission for any cohort the learner belongs to, with the queryset limited to events in those cohorts or about that learner. The decision still needs the product owner. Moodle's model includes the option that events outside the delegated scope (for example another cohort's moves) are not shown.

## References

- Moodle activity completion settings (searched): https://docs.moodle.org/en/activity_completion_settings
- Moodle forum, quiz marked completed after failing grade (searched): https://moodle.org/mod/forum/discuss.php?d=450643
- Moodle tracker, quiz pass grade of 0 never completes (searched): https://tracker-old.moodle.org/browse/MDL-54802
- Moodle capabilities (recalled, not fetched): https://docs.moodle.org/en/Capabilities/report/log:view
- Moodle groups, access all groups (recalled, not fetched): https://docs.moodle.org/en/Groups
- TanStack Table column sizing (searched): https://tanstack.com/table/latest/docs/guide/column-sizing
- AG Grid column sizing (recalled, not fetched): https://www.ag-grid.com/javascript-data-grid/column-sizing/
- Tailwind UI tables (recalled, not fetched): https://tailwindcss.com/plus/ui-blocks/application-ui/lists/tables
- GOV.UK Design System table (recalled, not fetched): https://design-system.service.gov.uk/components/table/
- Google Workspace delegated admin roles (recalled, not fetched): https://support.google.com/a/answer/2406043
- Microsoft Purview audit log permissions (recalled, not fetched): https://learn.microsoft.com/en-us/purview/audit-solutions-overview
- Entra administrative units (recalled, not fetched): https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/administrative-units

status: ok
