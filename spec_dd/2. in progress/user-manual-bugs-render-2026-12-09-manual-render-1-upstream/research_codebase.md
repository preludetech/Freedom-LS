# Research: codebase (render run 2026-12-09, manual-render-1, FLS side)

Paths are relative to the repo root unless they start with `.venv/`. Read from code only; no dev DB used.
The `qa_manual_quiz_attempts` and `qa_manual_audit_log_and_history` seed commands are NOT in this repo
(no file or reference outside spec_dd ideas and prior research). They live outside FLS (manual-render
tooling), so reproduction must be done by building a scenario with factories, not by those commands.

## Bug 1: Learners table truncates the Learner column

### Where it is built (FLS)
- Table: `LearnerDataTable` in `freedom_ls/educator_interface/panels/learner/data_tables.py:235`; columns in
  `get_columns()` at `:310`: `_learner_column()`, Status (`BadgeColumn`, `learner_status_badge`), Cohorts
  (`_cohort_links_column`), Courses (`learner_courses.html`), Last active. `cards_when_narrow = True` (`:236`), so
  the table shows only from container width 58rem and cards below.
- `CohortLearnerDataTable(LearnerDataTable)` at `:380` adds a Remove actions column; it is the cohort page's Learners tab.
- Learner column: `_learner_column()` at `freedom_ls/educator_interface/panels/common/tables.py:56`; no `header_class`/`cell_class` set.
- Cell template: `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learner.html`
  -> `<c-panel-person-link ... hx_nav quick_view_url>`.
- Also uses `_learner_column`: `freedom_ls/educator_interface/panels/course/data_tables.py:221`
  (`CourseLearnerRegistrationDataTable`, `_learner_column("learner")`). So three tables share it:
  Learners page, cohort Learners tab, course learner registrations tab.
- Neighbouring cells that compete for width: Courses cell `educator_interface/data-table-cells/learner_courses.html:12`
  (`<ul class="... max-w-xs">`, course titles `block truncate`), progress bars, Cohorts related list.

### Where truncation comes from (extracted package, installed read-only)
- `.venv/lib/python3.13/site-packages/panel_framework/templates/cotton/panel-avatar-chip.html:81-84`: name and email each
  `<span class="block truncate">` inside `<span class="min-w-0">` in a `grid-cols-[auto_minmax(0,1fr)]`.
- `panel-person-link.html` wraps it in `<span class="min-w-0">` inside `flex items-center justify-between gap-2`.
- `cotton/data-table.html:101,197`: plain `<table>` (no `table-layout`/width classes in the template; the only
  `panel-data-table` CSS rule found in `panel_framework.css` is the compact variant, `:87`). `<td>` gets only
  `column.cell_class`; `<th>` gets `column.header_class`.
- Mechanism (inferred, not browser-verified): `truncate` + `min-w-0` makes the cell's min-content width ~0. An
  auto-layout table distributes spare width by max-content of the other columns, so a column whose content can collapse
  to zero is squeezed first when the Courses/Cohorts cells want width. That fits "cut short although the row has spare width".
  A browser check at 1024 and 1280 is still needed to confirm.
- `Column` dataclass (`.venv/.../panel_framework/tables.py:199-228`) already has `header_class` and `cell_class`, and
  `dataclasses.replace(column, cell_class=...)` is used in FLS (`panels/audit_log/data_tables.py:284,314`).

### Is an FLS-only fix possible? Yes
- Give `_learner_column` a `header_class`/`cell_class` (e.g. a `min-w-*` such as `min-w-56`/`min-w-64`) so the column
  keeps room. Precedent: `panels/course/content_preview.py:382-404` (fixed `w-24 min-w-24 max-w-24` classes);
  `data-table-cells/staff_member.html:13` (`class="min-w-0 @min-[58rem]:max-w-64"` on the person link); the cohort report
  row header uses `min-w-64` (`templates/educator_interface/panels/cohort_report_body_region.html:80`).
- Tailwind classes must exist in the built bundle (`npm run tailwind_build`); a new class must be in a scanned template/py file.
- Alternative (a package change, follows `Skill(xpkg:extracted-packages)`): change `panel-avatar-chip`/`panel-person-link`
  or the table's layout in `django-panel-framework`. Heavier and affects every consumer; not needed.
- Risk: a `min-w` also affects the Staff table? No: `StaffDataTable` uses its own `staff_member.html`. But
  `_learner_column` change hits all three tables above, and the Courses cell's `max-w-xs` can push total width past the card
  (the region wrapper is `overflow-x-auto`, so it scrolls rather than overflowing).

### Tests / precedent
- Playwright layout test pattern at 1280/1920: `freedom_ls/educator_interface/tests/playwright/test_staff_table_layout.py`
  (seeds short names, asserts no ellipsis; needs `requires_tailwind_bundle` from `freedom_ls/reports/tests/helpers.py`).
  Other layout tests: `test_dashboard_attention_layout.py`, `test_cohort_report_layout.py`, `test_learners_list_flow.py`.
- Server-side tests of the table: `freedom_ls/educator_interface/tests/panels/learner/test_data_tables.py`,
  `.../panels/common/test_tables.py` (`EDUCATOR_TABLES` parametrisation, picture surfaces).
- Evidence images named in the idea live under `docs/user_manual/images/educator-{open-a-quiz-attempt-03,follow-a-learners-progress-03,read-a-learners-history-03,read-a-learners-history-04}.png`.
  After a fix these four screenshots (and the flows) need re-rendering.

## Bug 2: "Not started" for a learner whose only activity is failed quiz attempts

### Where the status is computed
- `freedom_ls/reports/statuses.py:8-24`: `ProgressStatus` (NOT_STARTED, IN_PROGRESS, COMPLETE) and
  `progress_status(completion_percentage: int)`: `<=0` -> NOT_STARTED, `>=100` -> COMPLETE, else IN_PROGRESS.
  The docstring says "never 'not started' once they have completed anything".
- Callers:
  - `freedom_ls/reports/gather.py:1680` `progress_status=progress_status(completion)` building `LearnerCourseDetail` (field at `reports/report_data.py:283`).
  - `reports/gather.py:932-941` `cohort_figures` `not_started_count`/`complete_count` from completion percentages.
  - `freedom_ls/educator_interface/panels/common/report.py:29` `progress_status_badge(completion_percentage)` and `:41`
    `flags_beside_status(completion_percentage, flags)` (drops the `no_activity` flag badge beside "Not started").
  - Template tag `educator_interface/templatetags/educator_tags.py:40` wraps `progress_status_badge`.
- Why failed quizzes read 0%: `freedom_ls/form_engine/queries.py:84` `attempt_completes_form` (a failed quiz sitting does
  not complete its item); `freedom_ls/learner_progress/queries.py:139,199` use it for completion. Completion % comes from
  `_completion_counts`/`_completion_percentage` in `reports/gather.py` (~:860-900, :1660).

### Surfaces showing status (all go through the one badge partial, so one change point if the input changes)
- Partial `freedom_ls/educator_interface/templates/educator_interface/partials/learner_badges.html` (needs `completion_percentage`, `flags`), included by:
  - Dashboard Needs attention: `panels/dashboard_region.html:78`
  - Cohort Needs attention: `panels/cohort_needs_attention_region.html:11`; cohort report body: `panels/cohort_report_body_region.html:40` and `:83` (direct `{% progress_status_badge row.completion_percentage %}`)
  - Learner Courses tab: `panels/learner_courses.html:32,36`; learner course Progress card `panels/learner_course_figures.html:20`; quick view `quick_views/learner_course.html:10`
- NOT progress status: the Learners table "Status" column and the learner page Status are Active/Pending/Inactive
  (`learner_management/queries.py:1051-1062`, `educator_interface/panels/common/badges.py:53`). So the Learners table
  does not show "Not started"; the idea's "Learners table column" does not apply.
- Reports/exports: `reports/templates/reports/partials/learner_detail.html:88-91` already distinguishes "Started, but nothing completed yet." (`learner.has_any_progress`) from "No activity recorded."; the cohort report figure `not_started_count` counts by percentage only. The Learners table export has a Status column, but that is the Active/Pending/Inactive one (`data_tables.py:352`).

### How to detect "any recorded activity" (already exists)
- `ProgressIndex.learner_ids_with_any_progress = topics.learner_ids_seen | forms.learner_ids_seen`
  (`freedom_ls/reports/indexes.py:181,494-504,551-599,617`). Topic rows count even with no `complete_time`; form rows are
  any sitting of the cohort's forms (`load_form_progress_rows`, `:510`).
- Consumed at `reports/gather.py:899` (cohort learner rows: `has_any_progress=learner_id in progress.learner_ids_with_any_progress`)
  and `:1654` (`has_any_progress = record_id in progress.learner_ids_with_any_progress`, per course record; `False` when no record, `:1631`);
  passed into `CourseRiskInput` (`:1661`) and the `LearnerDetailLike` protocol (`reports/at_risk.py:51-68`, `has_any_progress` at `:58`).
- `NoRecordedActivityRule` (`at_risk.py:90-102`): flag only when `total_item_count > 0` and not `has_any_progress`.
  So for the failed-quiz learner `has_any_progress` is True, the flag is correctly absent, and the badge is wrong only
  because the status ignores it.
- `reports/report_data.py:326,342` documents `has_any_progress` as "true the moment a progress record exists", noting a narrower neighbour.
- Learner-level model records: `learner_progress/models` topic/course/form progress; `learner_progress/queries.py` has the completion helpers.

### What a fix would touch
- `progress_status` takes only a percentage; callers `educator_tags`/`report.py` pass only a percentage. A fix means
  adding a `has_any_progress` (or similar) parameter and threading it through: `LearnerDetail`/`LearnerCourseDetail`
  already carry it (dashboard, cohort rows via `FlaggedLearnerLike`, learner course), the badge partial and
  `flags_beside_status` need it as context (`learner_badges.html` includes would each pass `has_any_progress`), and the
  direct use at `cohort_report_body_region.html:83` and `cohort_figures` (`gather.py:923-942`, whose `FlaggedLearnerLike`
  rows would need the field).
- `flags_beside_status` hides the `no_activity` flag when status is NOT_STARTED; keep consistent: if "In progress"
  now follows any attempt, the `no_activity` flag is already absent for those learners.
- Docs to update: `docs/user_manual/reference/about-learner-progress-and-at-risk-flags.md:69-73` (Not started = "Progress is 0%"), `docs/user_manual/educator/follow-a-learners-progress.md:65,96`, `open-a-quiz-attempt.md` (step 2 and Dashboard screenshot `docs/user_manual/full_page/educator-open-a-quiz-attempt-step-02-full-page.png`). Both docs cite `freedom_ls/reports/statuses.py` as a source file (watched by `tests/test_user_docs_fls_wiring.py`).
- Learner-facing views use their own statuses (`learner_interface` course listing/detail) and are not part of this; check `freedom_ls/learner_interface/tests/views/test_course_listing.py` (7 hits for the status strings) before touching any shared helper.
- Product decision noted in the idea ("whether status should reflect attempts") is open; that is for the spec, not code.

### Existing tests touching this
- `freedom_ls/reports/tests/test_statuses.py` (unit, percentage -> status); `reports/tests/test_gather.py` (5 hits);
  `educator_interface/tests/panels/common/test_report.py`, `panels/cohort/test_report_panels.py` (flags and "Failed most recent quiz" at `:1913,:1928`),
  `panels/dashboard/test_panels.py:832` (Failed most recent quiz), `panels/learner/test_panels.py:800-815`, `panels/learner/test_learner_course.py:218,313`,
  `playwright/test_cohort_report_layout.py` (3).
- Helper for failed-attempt scenarios: `educator_interface/tests/helpers.py:269` (spends attempts, raises "No attempts left");
  `reports/tests/gather_input_builders.py:261` (builds `finished` via `attempt_completes_form`);
  `form_engine/tests/test_queries.py:90-151` for `attempt_completes_form`.
- QA data builders: `freedom_ls/qa_helpers/management/commands/qa_create_report_cohort.py:189,527` already seed "one item opened but nothing completed: has_any_progress True, 0% complete", i.e. the exact state that currently reads "Not started".

## Bug 3: LearnerHistoryPanel permission

### The two panels
- `HistoryPanel` base: `freedom_ls/educator_interface/panels/audit_log/data_table_panels.py:23`; `capability = "freedom_ls_audit_log.view_auditlogentry"` (`:29`);
  `get_queryset` filters `subjects__contains=[subject_key(self.instance)]` (`:44-49`); export reuses it (`:51`).
- `CohortHistoryPanel` (`panels/cohort/data_table_panels.py:123`): `model = Cohort`, no `has_permission` override, so it
  uses the framework default (`.venv/.../panel_framework/panels.py:178-193`): `config.has_capability(request, capability, ctx.scope_object())`, where the scope is the cohort instance.
  A cohort admin passes because `cohort_admin` carries `freedom_ls_audit_log.view_auditlogentry` (`freedom_ls/role_based_permissions/roles.py:67-72`, comment at `:70-71`: "On a cohort this opens its History tab").
  `cohort_viewer` does not (`roles.py:94-103`). Registered at `panels/cohort/instance_view.py:75`.
- `LearnerHistoryPanel` (`panels/learner/data_table_panels.py:229-247`): `has_permission` is overridden to
  `self.ctx.config.has_capability(request, self.capability, learner.organisation)`: the capability must hold on the
  Learner's organisation. Docstring: history "spans every cohort they belong to", so it opens only for org-wide audit-log readers. Registered at `panels/learner/instance_view.py:104`.
- Permission helper: `OrganisationSectionConfig.has_capability` (`panels/common/request.py:70-85`), a per-request cache over
  `can(user, capability, scope)` (role_based_permissions). Cohort scoping helper: `cohorts_visible_to(user, organisation, capability=...)`
  (`freedom_ls/learner_management/queries.py:685-715`): returns all cohorts for an org/site grant of `capability`, otherwise the cohorts
  with a cohort-level grant of it. `learners_visible_to`/`visible_learners_expression` (`:1034`, `:1075`) give the learner-side analogue.
- Roles holding `view_auditlogentry`: `site_admin`, `cohort_admin`, `organisation_admin` only (`roles.py:27,72,114`).
  `test_permission_matrix.py` records it: the learner page History "asks for the organisation instead, so a cohort admin opens cohort History only" (`tests/invariants/test_permission_matrix.py:271-274`; `cohort_admin: {("cohort", OWN), ("learner", OWN)}`). That matrix row says `can(view_auditlogentry)` on a learner is true for a cohort admin, so the learner-scope capability resolves through cohort membership; the panel just does not ask at learner scope.

### How audit entries link to learners and cohorts
- Model `freedom_ls/audit_log/models.py:74-` `AuditLogEntry`: `organisation` FK (null), `actor`, `action`, generic `target` (content type + `target_object_id`),
  `target_label`, `subjects = ArrayField(CharField(300))` (`:103`), `reason`, `details` (JSON), `run_id`. Indexes on organisation/created_at; check Meta
  for a GIN index on `subjects` before adding more per-cohort `overlap` filters.
- `subjects[0]` is the target; the rest come from `record_entry(... subjects=...)` (`freedom_ls/audit_log/writer.py:62-100`); key format
  `subject_key()` = `"<app_label>.<model_name>:<pk>"` (`:34`); `subject_keys_for(subjects, models)` (`:38`) pulls keys of given models.
- Entries about a learner and a cohort at once: add/move/remove membership (`learner_management/learner_actions.py:218,251,303` `subjects=[cohort]` / `[source, destination]`;
  `:717-748` cohort_subjects when a cohort is joined), role assignment on the learner (`role_assignment.py:238,308`).
  Entries naming only the learner (extra attempts `learner_progress/extra_attempts.py:105`, mark moderation `mark_moderation.py:184`, messages `educator_interface/panels/learner/messages.py:237`,
  quiz attempt `panels/learner/quiz_attempt.py:615`, force delete `force_delete.py:313`) carry no cohort key.
- Cohort History scoping: just `subjects__contains=[cohort_key]`. Nothing filters by who the viewer is.

### What a learner History scoped to the viewer's cohorts would take
- Change `LearnerHistoryPanel.has_permission` to also allow a viewer holding `view_auditlogentry` on at least one cohort the learner belongs to
  (e.g. `cohorts_visible_to(user, org, capability=VIEW_AUDITLOGENTRY)` intersect the learner's memberships, or `can(user, cap, learner)`
  per the matrix), keeping org-wide readers unchanged.
- Change `get_queryset` for those partial viewers: `subjects__contains=[learner_key]` AND `subjects__overlap=[subject_key(c) for c in viewer_cohorts_containing_learner]`.
  Entries naming only the learner (extra attempts, moderation, messages, personal details) would be hidden from them; cohort-tagged entries (moves, adds) shown. This is the
  product decision flagged in the idea; the cohort History tab for the same cohort already shows the same move with its reason.
- `get_export_queryset` and `before_export` build on `get_queryset` (`data_table_panels.py:51-65`), so the export scopes the same way automatically; the export entry's scope label is the learner name.
- Also check: `scope_label`, the learner instance view's tab list (does an unpermitted panel hide its tab? yes, `is_shown`), the per-learner `get_tab_count`
  if any, and that the History export capability check (`educator_interface/panels/audit_log/config.py:35`) is not org-gated.
- Alternative the idea names: leave code, change the flow map (`.claude/user-docs/flows.md:570-582`, `read-a-learners-history`) to org admin. The idea says the flow map was already switched to Riaan Botha (org admin) and the page `docs/user_manual/educator/read-a-learners-history.md` written.

### Existing tests
- `freedom_ls/educator_interface/tests/panels/learner/test_data_table_panels.py:381-403` `test_a_cohort_admin_gets_no_history_tab_and_a_404_on_its_url` (asserts the CURRENT behaviour: no tab, 404). It must change if the decision flips. Neighbour `:406` other-organisation admin gets 404.
- Cohort side: `tests/panels/cohort/test_data_table_panels.py:269-320,645-661` (cohort admin sees the tab; cohort viewer gets 404; other cohort gets none).
- Learner History content: `learner/test_data_table_panels.py:212-380`; `audit_log/test_data_tables.py:808,1023`; `audit_log/test_config.py:321,461` (query counts, export);
  `learner/test_actions.py:2418` move shows on both cohorts and learner History; `tests/invariants/test_permission_matrix.py:271-274`; `panels/common/test_tables.py:76`.
- Helper `educator_interface/tests/helpers.py:523` (learner history URL) and `_learner_page(client, learner, "history")`.

## Conflicts and risks
- Bug 1: `_learner_column` is shared by three tables (Learners, cohort Learners tab, course registrations); the Courses cell `max-w-xs` and cards threshold (58rem container) interact, so test 1024 and 1280 viewports plus the quick-view-open case. Four manual screenshots + flows need re-rendering.
- Bug 2: `progress_status` signature is used across educator and report code and a docs page cites `reports/statuses.py`; changing it requires touching every `learner_badges.html` include and `cohort_figures`. `flags_beside_status` deliberately suppresses the `no_activity` flag beside "Not started", so the two must be changed together. Dashboard ordering (`_build_attention_list` sorts by `completion_percentage`) is a separate concern. Also, status semantic change alters `not_started_count` in cohort figures and manual copy ("Progress is 0%"). A learner who has only opened a topic (no completion) would also flip to "In progress" if "any activity" is used; the QA cohort seed `qa_create_report_cohort.py:527` and existing tests assert Not started for that case, so they need to be re-checked.
- Bug 3: scoping a learner's History by the viewer's cohorts hides learner-only entries (extra attempts, moderation, messaging) from cohort admins; the existing 404 test and permission matrix comment encode the current rule; `subjects__overlap` filtering must remain index-friendly. The audit log is a privacy-sensitive surface, so the scoped rule needs an explicit decision (see idea).
- All three are FLS-side fixes on this branch; none requires a change in `django-panel-framework`.
- The seed commands named in the idea are not in this repo; reproduction needs factories or the external manual-render tooling.

status: ok
