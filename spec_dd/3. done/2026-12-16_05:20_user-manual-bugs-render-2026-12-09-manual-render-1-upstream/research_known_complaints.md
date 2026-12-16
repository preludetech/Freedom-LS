# Research: known complaints

Scope note: searches were shallow (a few queries each). Most evidence is from search-result summaries, not full reads of each thread. Nothing found speaks to FLS directly. Treat it as pattern evidence.

## Bug 1: Learners table truncates names and emails despite spare width

Recurring complaint pattern (generic CSS and table widgets, not LMS-specific; no LMS tracker issue found for this):
- `text-overflow: ellipsis` on a table cell needs a bounded cell. With `table-layout: auto` the table grows rather than clipping; with `table-layout: fixed` column widths come from the first row or explicit widths, not from content. So the ellipsis fires on a width unrelated to the spare room (MDN, CSS-Tricks).
- `max-width` on a `td` is often ignored in fixed layout. Common fixes: set the width on the column or table, or wrap the cell content in a block with `overflow:hidden; white-space:nowrap; text-overflow:ellipsis` (Rick Strahl).
- Firefox sub-pixel and pseudo-element measurement bugs cause truncation earlier than needed (Mozilla bugs).
- What did not fix it: adding ellipsis styles alone, or `max-width` on `td` with auto layout.
- Implication: check whether a `truncate` / fixed-width class sits on the Learner cell or a flex child with `min-width: 0`, and whether the table is fixed layout with equal column shares. Identity columns (name, email) should get the spare width, or wrap instead of clip.

## Bug 2: Failed-quiz-only learner shows "Not started"

Recurring complaint pattern: status derived from completion state, not from activity, misleads admins.
- Moodle MDL-72827: a quiz needing a passing grade did not record "completed failed" after a failed attempt (regression from MDL-52206).
- Moodle MDL-85245: auto-submitted (timed-out) attempts did not update the completion report.
- Moodle forum threads: with "receive a passing grade" a failed attempt leaves the activity incomplete; with "receive any grade" it reads "Completed (did not achieve pass grade)". Admins are confused when the two readings differ.
- Linux Foundation forum: platform showed only 0 and 100%, nothing between.
- Articulate and Captivate threads: a failed course shows as "in progress" or stuck; elsewhere the LMS "doesn't even register that the person started" while the quiz data is present in the background. This is the same symptom as Mohammed Essop.
- What fixed it: separating completion (pass/fail) from attempt state, and showing an explicit "Failed" or "In progress" state. Moodle's "Completed (did not achieve pass grade)" label is the usual model. What did not fix it: relying on the completion percentage alone.
- Implication: a status of "Not started" next to "Failed most recent quiz" contradicts itself. The complaint pattern supports deriving "In progress" from any attempt or view, while completion stays at 0%.

## Bug 3: Cohort admin cannot read a learner's History

Recurring pattern: group-scoped roles are expected to see activity for their own members, and not outside them.
- LearnDash: Group Leaders see activity "only from users in their group(s)"; admins see all. Group Leader reports are by design scoped to their groups, and permissions are extendable with a role-editor plugin. The LearnDash docs recommend testing with a group leader account after changes.
- Moodle: `report/log:view` is a course-level capability (default for manager, teacher, non-editing teacher). A forum thread reports the participant dropdown listing everyone while the log results are filtered to the group. That leaks names while hiding data, and confuses users.
- Other LMSs (SmarterU, Dokeos, Alison) describe group admins with reports for their own group only, sometimes with permission errors.
- Complaint themes: (a) delegated admins see the group-level view but not the per-member view (inconsistent scope); (b) UI lists everything but filters the results; (c) too-broad access, where the capability is all-or-nothing at organisation level.
- Implication: the cohort History being readable while the same event is hidden on the learner page is the inconsistent-scope pattern. Scoping the learner History tab to cohorts the viewer administers matches the LearnDash model. Beware that a learner in several cohorts could expose events from outside the viewer's cohorts; filter, or limit, the entries shown. This is a product decision, as the idea says.

## References

- https://tracker-old.moodle.org/browse/MDL-72827
- https://tracker-old.moodle.org/browse/MDL-85245
- https://moodle.org/mod/forum/discuss.php?d=450643
- https://moodle.org/mod/forum/discuss.php?d=465203
- https://moodle.org/mod/forum/discuss.php?d=317544
- https://tracker-old.moodle.org/browse/MDL-73672
- https://docs.moodle.org/38/en/Capabilities/report/log:view
- https://forum.linuxfoundation.org/discussion/comment/24337/
- https://community.articulate.com/discussions/articulate-storyline/courses-don-t-show-as-complete-based-on-quiz-result
- https://community.articulate.com/discussions/rise/rise-reporting-course-completed-attended-when-quiz-failed
- https://community.adobe.com/t5/captivate-discussions/course-stuck-in-resume-inprogress-in-lms-after-failing-course/m-p/11174192/highlight/true
- https://learndash.com/support/kb/core/uncategorized/group-leader-capabilities/
- https://learndash.com/support/kb/add-ons/groups/group-administration/
- https://support.smarteru.com/docs/group-permission-view-learner-results-vlr.md
- https://developer.mozilla.org/en/docs/Web/CSS/table-layout
- https://css-tricks.com/?p=29940
- https://weblog.west-wind.com/posts/3684945.aspx
- https://bugzilla.mozilla.org/show_bug.cgi?id=689634

status: ok
