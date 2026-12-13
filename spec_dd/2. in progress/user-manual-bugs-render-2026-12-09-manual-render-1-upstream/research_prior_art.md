# Prior art: manual-render-1 bugs

Paths are relative to the worktree root. Nothing here changes code.

Limit: this worker had no shell, so `git log -S` / `--grep` was not run. "Here" comes from reading
`spec_dd/`, `docs/`, code and the installed panel framework. No commit hashes are cited; spec
folders are named instead. Run `git log -S LearnerHistoryPanel` if hashes are needed.

## Overlap with sibling and queued ideas

- `spec_dd/1. next/user-manual-bugs-educator-messaging-settings-2026-12-12/idea.md` reports **bug 1
  again**: the Learners list cuts "Bea Le…", "Lara Le…" and emails "l1@qa.t…" at 1280x800 while
  Cohorts and Courses have room. Same cause, found from a different seed
  (`qa_create_direct_messaging_scenario`, `org.admin@qa.test`). One fix should close both ideas.
  It states the expected rule: "Truncation is for names too long to fit, not for ordinary two-word
  names."
- `spec_dd/2. in progress/...-manual-render-2-upstream/idea.md`: Staff table overflow (already
  fixed, see bug 1), no Retired badge on a learner's Courses tab, retired course report reading
  "Not started" for every learner. Its bug 3 is a second case of status computed from live item
  completion only (a retired course has 0 live items), so it relates to bug 2 here: both come from
  `progress_status(completion)` being the only status input.
- `spec_dd/3. done/2026-12-12_17:34_...-render-4-upstream/research_prior_art.md` notes bug 3 here
  shares a theme with its bug 1: a check written against the organisation instead of the learner
  or cohort. Its fix pattern (below) transfers.
- `spec_dd/1. next/roadmap.md` l.96 says this spec needs cutting: three unrelated fixes, two need
  product decisions (bugs 2 and 3).

## Bug 1: Learner column cut short

### Earlier work

- **Done spec `spec_dd/3. done/2026-12-12_21:51_user-manual-bugs-render-2026-12-09-upstream/`**
  fixed the same family on the Staff table. Its `1. spec.md` and `research_prior_art.md` give the
  diagnosis to reuse: under `table-layout: auto`, `white-space: nowrap` (Tailwind `truncate`) sets
  a cell's min-content width, and `text-overflow: ellipsis` only bites once the cell is
  width-constrained. Remedies listed there: `table-layout: fixed` with widths, `max-width` plus
  `overflow: hidden`, let text wrap, or cards. Its todo records two user decisions: which column
  gives up width, and whether the person link keeps a `max-w-56` cap (the Staff cell now carries
  `class="min-w-0 @min-[58rem]:max-w-64"` in
  `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_member.html`).
  The cause there was the Roles cell widening the table and squeezing the person column. The fix
  made the scope line `line-clamp-2` instead of `block truncate`.
- The same spec's research cites the rules a fix must meet: panel-framework
  `visual_checklist.md` ("In a table that scrolls sideways, every person's name is readable"),
  `.claude/skills/brand-guidelines/visual.md:120` (a table cell breaks only between words; no
  `break-all` / `overflow-wrap: anywhere` on table cells), and the Playwright helpers
  `QA_VIEWPORTS` / `assert_no_horizontal_overflow` in `freedom_ls/tests/playwright_helpers.py`
  (`claude_plugins/fls-dev/skills/playwright-tests/SKILL.md:17`) for a regression test.
- `spec_dd/3. done/2026-03-10_21:13_mobile-responsiveness-audit/` and
  `2026-02-27_08:53_educator-interface-cohort-course-progress/qa_report.md` recorded an earlier
  truncation complaint (course dropdown), accepted as "native control". Not the same element.
- No earlier spec touches the Learners table's Learner column itself.

### Where the truncation lives

- Learners table (`panels/learner/data_tables.py:312`) and the course learners table
  (`panels/course/data_tables.py:221`) both use `_learner_column()` in
  `panels/common/tables.py:56`, template `data-table-cells/learner.html`, which renders the
  framework's `panel-person-link` (installed package:
  `.venv/lib/python3.13/site-packages/panel_framework/templates/cotton/panel-person-link.html`).
  That passes to `panel-avatar-chip.html`, which renders the name and the email in
  `block truncate` spans (l.82-83). So truncation is by design in the package component; the
  question is why the cell is squeezed (another column's min-content width, or the cell having no
  claimed width), as with Staff.
- Fix location follows `Skill(xpkg:extracted-packages)` if it needs a change in
  `panel-person-link` / `panel-avatar-chip`; an FLS-only fix would sit in `learner.html`, the
  column definition or the sibling columns' templates (Cohorts, Courses).
- Panel framework changelog: none shipped in site-packages (no CHANGELOG or METADATA file under
  `panel_framework*`). The package repo is named in `.claude/xpkg/config.md`
  (`/home/sheena/workspace/software_factory/django-panel-framework.git`); not read.

### Elsewhere

Not searched: a CSS table sizing problem, covered by the CSS behaviour already cited in the Staff
research.

## Bug 2: "Not started" with failed quiz attempts

### Earlier work and decisions

- **`spec_dd/3. done/2026-10-24_08:10_educator-interface-10-reporting-dashboards/1. spec.md`
  (l.138-152)** created `reports/statuses.py`: "one definition of a learner's progress status,
  shared by every surface". `progress_status(completion_percentage)` maps 0 to not started, 100 to
  complete, else in progress; glossary row l.22 says "derived from recomputed completion" and
  rejects `CourseProgressStatusFilter` and the player's item status as reuse candidates. The
  spec says "Wherever a learner shows, the progress status badge shows. Each at-risk flag adds a
  badge ... and its `reason` is visible". Nothing in it considers attempts. The function's
  docstring promises "a learner is never 'not started' once they have completed anything"; the
  word is *completed*, so failed attempts were not weighed.
- **The at-risk layer already defines "started" differently.**
  `freedom_ls/reports/at_risk.py` `NoRecordedActivityRule` flags "Has not started any course
  item." from `has_any_progress` (`gather.py:899`, `progress.learner_ids_with_any_progress`).
  `FailedLatestQuizAttemptRule` ("Failed most recent quiz") and `NoAttemptsLeftRule` read
  `quiz_results`. So the Dashboard row can show Not started beside two flags that prove a sitting
  happened. The existing `learner_ids_with_any_progress` is the likely seam for a rule such as
  "0% but has any progress means In progress"; its exact meaning (does it count a failed sitting?)
  was not read. Check it before choosing.
- `gather.py:935,940` uses `progress_status` to count not-started and complete learners in cohort
  statistics, and `gather.py:1680` stores it on `LearnerCourseDetail`. Tabs and badges consume it
  via `educator_interface/panels/common/report.py:29-49` and
  `educator_tags.progress_status_badge`. A change of rule changes counts everywhere. `report.py:49`
  also gates something on `is not NOT_STARTED`.
- `attempt_completes_form` (`form_engine/queries.py:84`) is the reason a failed sitting leaves 0%
  (see `learner_progress/queries.py:139,180,199`). Why a failed attempt does not complete its item
  was decided earlier (per `queries.py` comments at l.79); not re-read here.
- No done spec, QA report or answers.md mentions a user complaint of "Not started" for a learner
  who has attempted a quiz. Related finding in the retired-course case:
  `...manual-render-2-upstream/idea.md` bug 3.
- Course-card precedent: `spec_dd/3. done/2026-05-30_15:26_course-card-upgrades/` keys the learner
  interface's "not started" card on `progress_percentage == 0`, again without attempts.

### Elsewhere (web)

- No LMS bug report matches exactly. Closest are SCORM/xAPI threads where a course sits at "In
  Progress" or "Not attempted" after failed quiz attempts, mostly authoring-tool tracking issues:
  https://community.articulate.com/discussions/articulate-quizmaker/lms-healthstream-shows-course-in-progress-when-quiz-failed ,
  https://community.articulate.com/discussions/discuss/course-not-completing-with-unlimited-quiz-attempts/917441 .
  The pattern: LMSs separate "has started" (any attempt or launch) from "completed" (pass).
- Moodle tracks "started" apart from completion: its tracker has a completion option for "number
  of attempts" (https://tracker-old.moodle.org/browse/MDL-45002) and the course completion FAQ
  describes "Completion mark as started" (https://docs.moodle.org/28/en/Course_completion_FAQ).
  Search summaries only, not read in full.

## Bug 3: LearnerHistoryPanel hidden from cohort admins

### Decision history (this is the key finding)

1. **`spec_dd/3. done/2026-10-29_08:48_educator-interface-11-audit-log/`** created the audit log
   and gave `view_auditlogentry` to site and organisation admins only. Its `1. spec.md` l.387
   and `2. plan.md` l.128, 429 say "a cohort admin sees no History tab and gets a 404 on its URL".
   `research_codebase.md` l.440-445 records the reason: a cohort-scoped grant could leak "a
   learner's entire history" across cohorts, so the tab is hidden (not disabled), per the
   roadmap's denied-experience rule (`spec_dd/1. next/roadmap.md` ~l.90). `research_best_practices.md`
   l.78: "Access to the log is itself sensitive: limit to site admins and organisation admins
   (settled)". Cohort History was the "cohort/learner" tab pair; both were admin-only.
2. `spec_dd/3. done/2026-11-08_09:13_design_educator_interface_audit_log/` (plan l.813, 884) and
   `2026-11-01_12:45_user-communication-ux-improve/` (todo l.22: "cohort admins have no History
   tab") restated it and tests assert 404.
3. **`spec_dd/3. done/2026-11-13_08:06_educator-interface-13-staff-roles/todo.md` l.24** is the
   decision to read first: QA found "a cohort admin cannot open the cohort's History tab, so
   cannot see the role changes they made". Resolved: "cohort admins get History on cohorts they
   administer; **a learner's History and the Audit log stay with organisation and site admins**".
   That is the user's recorded call, made on the grounds that a learner's history spans every
   cohort they belong to. The code comment in `LearnerHistoryPanel.has_permission`
   (`panels/learner/data_table_panels.py:238-243`) restates it: "A learner's history spans every
   cohort they belong to, so it opens only for someone who may read the whole organisation's
   audit log."
4. `docs/product/educator-interface.md` l.18 says a cohort admin sees History "on the cohorts they
   administer" and l.181 lists History on "a learner's page and on a cohort's page", without
   saying cohort admins are excluded from the learner tab. The user manual
   `docs/user_manual/educator/read-the-audit-log.md` l.50 says a cohort admin reads History on the
   cohort. The product doc is ambiguous, not contradictory.

### What the code and tests already say

- `freedom_ls/educator_interface/tests/invariants/test_permission_matrix.py:271-274`:
  `cohort_admin` is listed as holding `view_auditlogentry` at `("cohort", OWN)` and
  `("learner", OWN)`, with the comment "A cohort grant covers the cohort and, as every cohort
  grant does, the learners in it. The learner page's History panel asks for the organisation
  instead, so a cohort admin opens cohort History only." So the capability model already permits a
  learner-scope read, and only the panel's organisation-scope check withholds it. `CAPABILITY_SCOPE_KINDS`
  (l.634) lists `("organisation", "cohort", "learner")` for it.
- The `has_permission` override is therefore the whole difference. Cohort `HistoryPanel` uses the
  default (`self.ctx.config.has_capability(request, capability, instance)`); the learner version
  swaps in `Learner.organisation`.
- Precedent for the fix pattern, from `...render-4-upstream/research_prior_art.md` (its bug 1,
  extra attempts): `ExtraAttemptsActionMixin.permission_object` returned the learner's
  organisation by default; `common/course_page.py:58-69` shows the working pattern (call
  `can(user, capability, subject)` against the named learner or cohort, and
  `learner_management/capabilities.py:175` `can()` resolves learner scope through a
  `CohortMembership`). That spec was fixed by checking the learner, not the organisation.
- Leak the original decision feared: a cohort admin of cohort A opening a learner who is also in
  cohort B reads B's moves and reasons. The learner History tab shows entries recorded against the
  learner (cohort moves, registrations, deactivations, message opens, question bank viewer reviews,
  per `docs/product/educator-interface.md` l.181), including the audit entry for "admin opened one
  of the learner's conversations", which `docs/product/educator-interface.md` l.77 says "No other
  role has" the Messages-tab read for. Whether that sits behind the same capability needs checking
  in the spec.
- Seeds and QA already encode the current rule: `qa_manual_audit_log_and_history` (the idea's
  repro) and the earlier audit-log `3. frontend_qa.md` use `cohort.admin@qa.test` (Cole) and
  expect a 404 on the learner History. A change must update `test_permission_matrix.py` expectations
  and the 404 tests in `educator_interface/tests/panels/`.
- The flow map now runs read-a-learners-history as Riaan (idea l.55-56), so the manual has no
  blocker either way.

### Elsewhere (web)

- Moodle scopes teacher-visible learner data by group, not by learner history: separate-groups
  mode plus withholding `moodle/site:accessallgroups` limits a non-editing teacher to the learners
  in their own groups, including quiz results
  (https://moodle.org/mod/forum/discuss.php?d=460686 ,
  https://tracker-old.moodle.org/browse/MDL-73760 ,
  https://docs.moodle.org/dev/Groups_access_control). The shape matches a cohort-scoped grant
  that covers the learners in it. Moodle's group access also has long-running quiz-report quirks
  (https://moodle.org/mod/forum/discuss.php?d=467901), which argues for a test on the edge case:
  a learner in two cohorts. Search summaries only; not read in full.

## Conclusions for the spec

- Bug 1: the Staff fix is the template; read it first. Merge in the educator-messaging-settings
  idea so the same fix closes both. Use `assert_no_horizontal_overflow` and a "no `span.truncate`
  is ellipsised" check at 1280x800 with ordinary two-word names.
- Bug 2: one status definition is shared by every surface; the product call is whether
  `has_any_progress` (or attempts) moves a 0% learner to In progress. Decide whether the course
  card and learner-interface "not started" follow.
- Bug 3: the 2026-11-13 todo is the user's earlier decision (learner History stays organisation
  and site admin); the matrix test and comment show the capability model already allows learner
  scope. Reversing is a product call; a learner in two cohorts is the one case to decide.

status: ok
