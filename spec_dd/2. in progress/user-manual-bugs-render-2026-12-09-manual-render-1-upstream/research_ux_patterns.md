# Research: UX patterns for the three render-run bugs

Web sources are general design-system and UX guidance. The repo's own rules come first where they exist, since the docs are the source of truth.

## Bug 1: Learners table truncates name and email with spare width

### Repo guidance
- `.claude/skills/brand-guidelines/visual.md`: "A table cell breaks only between words." A table too wide for the screen scrolls sideways inside its own container and is never squeezed. Names and emails stay whole. Visual checklist: at 375px and 768px no cell splits a word mid-word.
- The same file says a person is linked with the avatar-and-name person link (`c-panel-person-link`), never a bare name. Badges go in its `badges` slot (`Skill(fls-dev:panel-framework)`, "Table examples").
- `Skill(fls-dev:panel-framework)` also says the table shows as cards when narrow (`cards_when_narrow`), and that table course rows keep at least 8px spacing.
- Nothing in the repo endorses ellipsis truncation of the Learner cell. The "Thab…" cut at 1280px with spare row width contradicts the brand rule, so it is a layout bug (column or cell max-width, or `truncate` on the person link), not a design choice.

### Common patterns
- Identity cell: the name is the primary line, linked and medium weight. The email is a secondary muted line beneath it. This is a two-line cell, and the row height grows to fit it. Carbon: use the extra-large (64px) row only where rows hold two lines.
- Give the table the full content width. Carbon says the main content area should show data "without truncation" and warns that cramped containers force cutting.
- Wrap at word boundaries by default. Truncate only when width is genuinely short. An email cannot break at a space, so let it take the cell width, or break at `@` or `.` with `<wbr>`, rather than ellipsising at 5 characters.
- If truncation is unavoidable, use a CSS max-width relative to the column, not a fixed pixel cap. Also expose the full value: a `title` or tooltip, and a quick view. Tooltips cannot be the only route. NN/g says hover-only tooltips fail keyboard and touch users and that essential information belongs on screen.
- First column is the readable identifier, and columns are ordered by importance (NN/g). Learner is the key column, so it gets priority.
- Narrow widths: keep Learner and the key status column, then move or hide the low-priority columns. In FLS the equivalent is cards, with a label-and-value stack where the value may wrap but the label stays whole (brand rule).

### Suggestion for the fix
- Remove the width cap or `truncate` on the Learner cell. Check at 1280, 1024 and 768 that the full name and email show where the row has room.
- Add a regression check at 1280 that the cell's `scrollWidth` equals its `clientWidth`.

## Bug 2: "Not started" next to "Failed most recent quiz" / "No attempts left"

### Repo guidance
- `Skill(fls-dev:educator-interface)`, Learner Courses tab: "A failed quiz counts: the course still reads 'Not started', and the page is the only place its attempt shows." The repo already documents this behaviour as intended on the Courses tab. The mismatch is therefore a known tension, not an accident.
- The learner course page's Figures panel shows "the status and at-risk badges", and the lists show at-risk flags as badges, one per line.
- Brand: `<c-panel-status-badge tone="success|warning|error|info|muted">` is for the state of a record (Active, Stalled, Draft). A label that is not a status is a `<c-chip>`.
- Brand voice rule 5, "Plain outcomes for adults": use the word a person would say out loud, so a softer word must not mean something else. "Not started" is wrong for someone who has sat three attempts.

### Common patterns
- Status vocabulary is a small, mutually exclusive lifecycle: Not started, In progress, Completed. Optionally add Overdue or At risk. Every state must be true for the learner. Carbon pairs "gray for unstarted jobs" with the rule that colour alone is insufficient, so it needs a label or icon too.
- Status and attention signals are orthogonal. Status says where the learner is. Attention says what needs action. A row with both must not contradict itself. If any attempt or activity exists, "Not started" is false, so show "In progress" or "Attempted".
- Show "attempted but not passed" as its own state or derived label. Options:
  1. Widen the status rule. If the learner has any activity (an attempt, completed item or learning time), the status is In progress, even at 0%.
  2. Add a badge with an explicit label such as "Attempted, not passed" or "Failed most recent quiz".
  3. In a Needs attention row, drop the status badge, because the attention reason already carries the information.
  Option 1 or 3 removes the contradiction. Option 2 alone does not.
- Where the percentage is the status source, show it as a progress figure and keep the status on separate logic. Completion is 0% because a failed attempt does not complete an item. That is a fact about progress, not about whether the learner has started.
- Keep the same word set on the dashboard, the Courses tab, the quick view and the learner course page, so one learner never reads two different ways. The Courses tab rule above would need to change at the same time.
- Severity ordering in an attention list: high (no attempts left, a blocker) first, then failed, then stalled. Carbon's high/medium/low attention levels fit this.

### Product decision (flagged in the idea, still open)
- Whether status reflects attempts is the owner's call. The pattern evidence favours not showing "Not started" beside evidence of activity. The lowest-risk change is option 3, on the dashboard only. The most consistent is option 1 across `reports/statuses.py`, with the Courses-tab wording updated to match.

## Bug 3: cohort admin sees a cohort's History tab but not a learner's

### Repo guidance
- `Skill(fls-dev:educator-interface)`, Audit log and History tables: History tabs share one filterable table (Who, What, When). A non-person Target names its person subjects, "linked to their learner page when the viewer may open it". This is the repo's existing model of scoped visibility: show what the viewer is allowed, link only when permitted.
- The skill's Course outline section has one explicit exception: a quiz's Preview becomes a disabled "Needs permission" button when the viewer lacks the role. That is an in-repo precedent for show-disabled-with-reason, though it is a button, not a tab.
- Brand: "A page a person cannot use" shows a large centred icon with explanatory text, never a callout.
- `LearnerHistoryPanel.has_permission` gates on the organisation-wide audit-log permission. The cohort History panel is scoped to the cohort. The two panels use different scopes for the same data.

### Common patterns
- Hide a feature the user can never have; disable (visible with a reason) one they might gain. Smashing Magazine, GitLab custom roles and OpenShift guidance agree. Hiding suits a permission the user will never hold. Showing a tab and answering 404 or "access denied" on click is the "bait and switch" failure.
- A tab that exists but returns a different result per viewer is common for scoped data. Show the tab when the viewer can see any of the data, filter the rows to their scope, and say so ("Showing changes for the cohorts you administer"). This avoids both hidden data and misleading emptiness.
- Consistency across surfaces: if the viewer can read a record's history on one page (the cohort), the same entries should not vanish on the page for the person they are about. The cohort page already shows Sipho's move with its reason, so hiding it on his own page protects nothing and reads as a bug.
- Do not rely on a tooltip alone to explain a restriction (keyboard users cannot reach it). Put the explanation in the page, as a muted line or the brand's icon-and-text empty state.
- Role scope must match: a cohort admin's scope is "my cohorts". The learner History tab can filter to entries from cohorts the viewer administers, or entries about that learner within that scope. It needs a visible scope note when filtered.

### Options for the product decision
- A: the tab shows for a cohort admin who administers a cohort the learner belongs to, filtered to that scope, with a note. This matches the cohort-page precedent and the usual scoped-tab pattern.
- B: keep the tab organisation-admin only (no change in code). The cohort History tab then needs checking for leaking person-level entries, or the flow map keeps running as an organisation admin, as it now does.
- Avoid: showing the tab and returning 404 or an unexplained empty state.

## References
- Repo: `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`, `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`, `.claude/skills/brand-guidelines/visual.md` and `voice.md`. There is no separate repo guidance on tooltips for truncation.
- NN/g, Data tables: https://www.nngroup.com/articles/data-tables/ (identifier first column, order by importance). Its truncation article was not fetched, so nothing here depends on it.
- NN/g, Tooltip guidelines: https://www.nngroup.com/articles/tooltip-guidelines/ (keyboard and touch access, keep essential info on screen)
- Carbon, Data table usage: https://carbondesignsystem.com/components/data-table/usage/ (give tables room, 64px rows for two lines, tooltip for truncated titles)
- Carbon, Status indicator pattern: https://carbondesignsystem.com/patterns/status-indicator-pattern/ (not colour alone, vocabulary, attention levels)
- Smashing Magazine, Hidden vs. Disabled in UX: https://smashingmagazine.com/2024/05/hidden-vs-disabled-ux/ (hide for permissions, disable and explain otherwise)
- GitLab, Handling visibility with custom roles: https://gitlab.com/gitlab-org/gitlab/-/issues/434080 (tooltips are a problem for keyboard users)
- Django forum, Disable elements based on permissions: https://forum.djangoproject.com/t/disable-elements-based-on-permissions/13436 (bait and switch)
- Limits: the hide-versus-disable sources are opinion and community discussion, not formal research. The Carbon and Smashing points came from a search summary and fetched summaries, not a full reading.

status: ok
