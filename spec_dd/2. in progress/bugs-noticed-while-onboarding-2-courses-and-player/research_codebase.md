# Research: codebase (bugs-noticed-while-onboarding-2-courses-and-player)

All paths relative to the repo root. Findings are from reading code on this branch; nothing was run
(no shell available, so no timings and no test runs).

## 1. Educator Courses page

### What renders it
- Section config: `freedom_ls/educator_interface/panels/course/config.py:27-34` (`CourseConfig`,
  `list_view = CourseDataTable`, `table_key = "courses"`, URL `/educator/organisations/<org>/courses`).
- Table: `freedom_ls/educator_interface/panels/course/data_tables.py:51-168` (`CourseDataTable`).
  - `get_queryset` `:55-99`: starts from `courses_visible_to(user, organisation)`
    (`learner_management/queries.py`), annotates `cohort_count`, `direct_learner_count`,
    `interest_count`, prefetches orgs/cohort/learner registrations, `order_by("title")`.
  - No `search_fields`, no `get_filters`, no `default_sort` today (compare `CourseLearnerRegistrationDataTable`
    `:203`).
  - `get_rows` `:125-134` post-processes the page (`_annotate_total_learner_count` `:101-123`).
  - `get_columns` `:137-168`: title column `_course_title_column("Title","title","courses/{pk}")`
    (`panels/common/tables.py`), then `BadgeColumn(header="Status", ... badge=lambda row:
    retired_badge(row.retired_at))` at `:140-144`.
- Copy: `empty_message` `:52`, `empty_no_results = "No courses match these filters."` `:53` (already
  exists, so the "filters hide everything" path is half-wired).

### Retired
- Field: `retired_at` (nullable DateTimeField) on the retirable base `freedom_ls/content_base/models.py:64`;
  `is_retired` property `:77-78`; manager/queryset `not_retired()` `:17-19, :28`. Course uses it
  (`Course.objects.not_retired()` used at `registration_actions.py:359`, `learner_interface/utils.py:429`).
- Badge: `panels/common/badges.py:39-43` `retired_badge(retired_at)` returns `StatusBadge("muted","Retired")`
  or None. The same badge is on the course page header (`course/instance_view.py:51`), learner Courses
  tab (`educator_tags.py:106-109`, `learner_courses.html:21`) and Registrations panel
  (`learner/data_table_panels.py:193-194`).
- The Courses list shows retired courses today with the Status column badge (test below).

### Pattern to copy: Learners Status filter
- `freedom_ls/educator_interface/panels/learner/filters.py:33-52` `LearnerStatusFilter(ChoiceFilter)`:
  `super().__init__("status","Status", choices=LearnerStatus.choices, default=(ACTIVE, PENDING),
  always_shown=True)`; `apply(request, queryset, values)` ORs `learner_status_q(...)` per value.
- Base classes: `.venv/.../panel_framework/filters.py`: `TableFilter` `:34-132` (docstring `:38-44`:
  `always_shown` renders the pill with no value set; `default` is used whenever the request's selection
  is empty, absent, or invalid, so the chip has no remove control and "Clear all" returns to the default);
  `ChoiceFilter` `:135-168` (`choices`, `lookup`, `default`, `always_shown`; default `apply` is
  `lookup__in` via `_lookup_field`/`_field_value`, so a custom `apply` is needed for a null check).
  `filter_queryset` only calls `apply` with at least one value.
- Declared on the table: `learner/data_tables.py:336-342`
  `@staticmethod get_filters() -> list[TableFilter]: return [LearnerStatusFilter(), ...]`.
- Search is declared with a class attribute `search_fields` list: `learner/data_tables.py:239-244`
  (`user__first_name`, `user__last_name`, `user__email`, `FULL_NAME_SEARCH_FIELD`), `cohort/data_tables.py:37`
  (`search_fields = ["name"]`, the one-field precedent), `staff/data_tables.py:57`. Framework reads it at
  `.venv/.../panel_framework/tables.py:309` (decl), `:515-525` (`filter_queryset` OR-ing `icontains` per
  field when `query.search`), `:680` (`"searchable": bool(cls.search_fields)`). So a Courses search
  matching the title is `search_fields = ["title"]` on `CourseDataTable`.
- "Show all" empty-state link when the default hides everything: framework `tables.py:133`
  `show_all_changes`, `:692`, `:371`; Learners test `tests/panels/learner/test_data_tables.py:222-245`
  asserts a "Show all learners" link. The Courses copy "No courses match these filters." already exists.
- Query keys are prefixed by `table_key`: `learners-status=inactive`, `learners-status=` (empty returns to
  default) in the Learners tests; Courses would be `courses-status=...`.
- Retired courses are still a choice in other filters, labelled (`panels/common/filters.py:38`
  `course.label_for(organisation, mark_retired=True)`, `VisibleCourseFilter`). Not affected.

### Existing tests for these
- Courses table: `freedom_ls/educator_interface/tests/panels/course/test_data_tables.py`:
  `:312-323 test_course_table_lists_a_retired_course_with_a_retired_badge` and `:341-363
  test_course_cards_leave_out_the_status_label_for_a_live_course` (creates a retired course and expects
  it listed by default; both will break when the default hides retired). `:183 TestCourseTableTotalLearnerCountQueryCost`,
  `:269` empty state, `:284` shared-owner line, `:133` visibility/interest columns. Helper `_badge_labels`
  `:305-308` reads the "Status" column; `_organisation_request`, `retire` helpers in the same file.
- Learners filter tests to mirror: `tests/panels/learner/test_data_tables.py:163-300` (hidden by default,
  shown when filtered, empty param returns to default, show-all link, no remove control at default,
  Clear all / Reset).
- Other places that may assume retired courses show on the list: `tests/invariants/test_organisation_isolation.py`,
  `tests/panels/course/test_actions.py` and Playwright seed `qa_create_retired_content_scenario` /
  `qa_create_retire_walkthrough_scenario` and `docs/user_manual/educator/spot-retired-content.md`
  (not read in full; grep when planning).

## 2. Learner Registrations panel vs Courses tab

### Where it lives
- Learner page: `freedom_ls/educator_interface/panels/learner/instance_view.py:48-57`
  `LearnerOverviewStack.children = {"details": LearnerDetailsPanel, "cohorts": LearnerCohortsPanel,
  "registrations": LearnerRegistrationsPanel}`; `:60-63 LearnerCoursesStack.children = {"courses":
  LearnerCoursesPanel}`; tab set `:97-105` (overview, courses, messages, settings, history).
- Registrations panel: `learner/data_table_panels.py:201-320` `LearnerRegistrationsPanel(Panel)`, template
  `educator_interface/templates/educator_interface/panels/learner_registrations.html`, row dataclass
  `RegistrationRow` `:119-198`.
  - Rows (`get_context_data` `:244-320`): all `LearnerCourseRegistration` for the learner INCLUDING
    inactive and superseded (`:248-252`) plus active-cohort `CohortCourseRegistration`s the viewer can
    see (`:255-263`, active cohorts only). Sorted by course title.
  - Badge `:187-190`: "Earlier run" for superseded/closed, else active/inactive status badge. Retired badge
    `:193-194`. Detail line "Individual" / "via <cohort>" + "Started: ..." + "Shared by ..." `:141-151`.
- Template quirks: `learner_registrations.html:7` `data-testid="registration-row"`, actions in
  `<c-slot name="footer"><c-data-table-actions>` with `<c-panel-button-table-cell>` per action `:11-17`.

### Every action it offers (all `renders_in_footer=False` row actions; row param `registration`)
`LearnerRegistrationsPanel.get_actions` `data_table_panels.py:207-214`:
| Action | Class | Offered when (RegistrationRow) | Permission |
|---|---|---|---|
| Deactivate | `DeactivateRegistrationAction` `learner/actions.py:348-360` over `LearnerRegistrationDeactivation` `common/registration_actions.py:176-249` (`action_name="deactivate_registration"`, `capability=CHANGE_LEARNER_REGISTRATION` `:185`, plus `EducatorReasonMixin`) | `can_deactivate` `data_table_panels.py:153-155` = individual AND active AND not earlier run | `CHANGE_LEARNER_REGISTRATION`; row scope `LearnerCourseRegistration` of the learner, `NOT_SUPERSEDED` (`:195-202`); refuses if already inactive |
| Reactivate | `ReactivateRegistrationAction` `learner/actions.py:363-372` over `LearnerRegistrationReactivation` `registration_actions.py:252-324` (`reactivate_registration`, same capability `:260`) | `can_be_reactivated` `:157-159` = individual AND inactive AND `can_reactivate`, which is `registration.course_id in available_course_ids and not is_earlier_run` (`:264-272, :307`: course must be available to learner's organisation) | `CHANGE_LEARNER_REGISTRATION`; calls `register_for_course`; 422 with `COURSE_NOT_OPEN_MESSAGE` if course closed |
| Extend deadline | `RegistrationExtendDeadline` `learner/deadline_actions.py:822-840` (`registration_extend_deadline`; whole course or time limit only, removes `requested_date`) | `can_extend` `data_table_panels.py:170-180` = has a current unfinished record (`course_progress_id`) AND course not retired AND registration active AND learner active | `CHANGE_DEADLINES` `deadline_actions.py:150`; `is_offered` `:193-201` (not completed, not earlier run, not retired unless `offered_on_retired_course`, not the viewer's own learner page); `permission_object` is the learner so cohort grants pass `:762-764` |
| Pause course | `RegistrationPauseCourse` `:843-845` (`registration_pause_course`; `offered_when_inactive=False` `:293`; also requires no open pause `:298-299`) | `can_pause` `:182-184` = `can_extend and not is_paused` | `CHANGE_DEADLINES` |
| Resume course | `RegistrationResumeCourse` `:848-850` (`registration_resume_course`, `offered_on_retired_course=True` `:328`) | `row.is_paused` (template `:15`), also on a retired course | `CHANGE_DEADLINES` |
- Mixin for the three deadline row actions: `RegistrationRowDeadlineMixin` `deadline_actions.py:752-819`:
  `row_param="registration"`, `get_row_queryset` = learner's non-superseded individual registrations
  `:775-780`; `get_row_object` falls back to the learner's visible active-cohort registrations `:782-802`
  (so the deadline actions apply to cohort rows; Deactivate/Reactivate do not); `course_progress` resolves
  the record via `course_progress_for(learner.user, registration.course)` `:804-819`.
- Deadlines-6 is on this branch already: those classes, `RegistrationRow.course_progress_id/is_paused/
  learner_is_active` `data_table_panels.py:135-139`, `_deadline_records` `:216-242`, and the
  `open_pauses_for` call `:283` all exist. Docs refer to them: `docs/user_manual/educator/
  change-a-learners-deadlines.md:141`, `pause-a-learners-course.md:120`, `docs/product/educator-interface.md:79`.
  (A `deadlines-6-educator-management` idea/todo still sits in another worktree's `spec_dd/2. in progress`.)

### Why cohort registrations have no Deactivate
- `can_deactivate`/`can_be_reactivated` both require `is_individual` (`isinstance(registration,
  LearnerCourseRegistration)` `data_table_panels.py:196-198`). A `CohortCourseRegistration` is shared by all
  members of the cohort, so it is deactivated from the cohort/course pages instead:
  `CohortRegistrationDeactivation` `registration_actions.py:98-166` (dialog names `losing_count` and
  `keeping_names`; row action on the course Overview "Cohort registrations" panel,
  `educator-interface/SKILL.md:33`). A cohort row's Pause/Extend/Resume work because they act on the learner's
  own `CourseProgress`.
- Cohort vs individual distinguished: `via` text, `is_individual` property, and in the Courses panel by
  `detail.cohort_name is None` (`learner/panels.py:246-248`).

### Courses tab
- Panel: `learner/panels.py:135-279` `LearnerCoursesPanel(Panel)`, template `panels/learner_courses.html`,
  stack `instance_view.py:60-63`.
- Header action: `get_actions` `:151-158` = `RegisterLearnerForCourseAction()` (`learner/actions.py:309-321`,
  `renders_in_header=True`, `capability="freedom_ls_learner_management.add_learnercourseregistration"`),
  `RestartCourseAction()` (`actions.py:375-380`, `LearnerRestart` `registration_actions.py:327-`,
  `row_param="course"`, `capability=CHANGE_LEARNER_REGISTRATION`, reason required), and every class in
  `LEARNER_REGISTRATION_ROW_ACTIONS`.
- Contributed row actions: `educator_interface/contributions.py:21-24, 46-60`; `messaging_policy/
  educator_panels.py:384-408` appends `LearnerRegistrationMessagingSettingsAction` ("Messaging settings",
  `capability=CHANGE_LEARNER`, active individual, not-superseded rows only). Rendered through
  `partials/contributed_row_actions.html` using `individual_registration_pk`. So a current individual row on
  the Courses tab can already carry Restart course plus Messaging settings, and after this work Deactivate,
  Extend deadline, Pause/Resume, plus Messaging settings: up to 6 buttons.
- Rows: `get_context_data` `:192-279`. Data: `visible_registrations_with_progress(learner, request)` (active
  registrations only, `learner_progress/queries.py:540-574`: individual `NOT_SUPERSEDED, is_active=True`
  and `access_granting_cohort_registrations` minus closed) plus `visible_earlier_runs` (`:577-611`:
  superseded individual and cohort registrations closed by a restart). Gathered by
  `gather_learner_course_details(...)` (`reports/gather.py`). INACTIVE individual registrations are NOT in
  the Courses tab today (that is why the Overview panel is the only place to Reactivate). Needs a new read
  (e.g. an inactive, non-superseded individual query) plus a row kind/badge; `visible_registrations_with_progress`
  and the `learner_for_course` resolution at `:161-175` assume active runs.
- Row tuple `_CourseRow` `:122-132` is unpacked positionally in `learner_courses.html:65, :77`
  (`for detail, course, sharers, individual_registration_pk, restartable, has_actions, deadline_summary in details`),
  so new fields change both loops (table + `card_rows`).
- Row actions layout: `learner_courses.html:47-52` partial `restart-trigger` wraps buttons in
  `<c-data-table-actions>`; table cell `:73` and card footer `:80`. Header "Actions" column `:62`.
- Existing deadline summary / Paused badge in Status cell (`:31-43`) already shows pause state; Pause/Resume
  not present on the Courses tab yet.

### Row-action layout conventions (panel framework, installed pkg)
- `panel_framework/templates/cotton/data-table-actions.html` (read in full): wrapper
  `.panel-data-table-actions flex gap-2 [&_.panel-btn]:whitespace-nowrap`; `layout="wrap"` (default, flex-wrap),
  `"line"` (no wrap from md up; wraps on a phone card), `"stack"` (one button per line, `flex-col items-start`).
  The wrapper owns the gap; every button is small and labels stay on one line.
- `panel-button-table-cell.html`: `url` opens a dialog (`c-modal-trigger`), `url`+`post` posts with
  `hx-swap="none"`, `variant` secondary default or `link`; accepts `aria_label`.
- `panel-table-card.html:12-22`: `footer` slot is the item footer (`mt-3`, under everything else); "cards at 768,
  on a phone and beside an open quick view" (educator-interface skill line 103).
- No row overflow/More menu exists in the table row convention. `<c-dropdown-menu>` / `c-panel-dropdown-menu`
  exist (`freedom_ls/base/templates/cotton/dropdown-menu.html`, `panel-dropdown-menu.html`) and the selection bar
  uses a More menu (`fls-dev/skills/panel-framework/SKILL.md:168`); the tab row explicitly says "Don't add a More
  menu" (`:148-152`) but that is about tabs. `layout="stack"` is the framework's answer for a column of
  whole-row buttons. Button sets of 5-6 on one row are a design call for the spec.

### Tests / invariants touching the Registrations panel (all need updating)
- URL helpers hard-code the panel path: `freedom_ls/educator_interface/tests/helpers.py:775-788`
  (`.../__tabs/overview/__panels/registrations/__actions/deactivate_registration` and
  `.../reactivate_registration`). Action URLs follow the panel path, so moving the actions to the Courses
  panel changes them to `__tabs/courses/__panels/courses/__actions/...`.
- `tests/invariants/test_organisation_isolation.py:1026-1060` `TestLearnerRegistrationIsolation` (path
  parametrised with `__tabs/overview/__panels/registrations/__actions/deactivate_registration`).
- `tests/invariants/test_course_shares.py:219, 239` (`registration-row` testid).
- `tests/panels/learner/test_data_table_panels.py` (Registrations card; many `registration-row` asserts at
  `:107-214, :969-1068, :1198-1259`), `tests/panels/learner/test_deadline_actions.py:1226-1360`
  (`__tabs/overview/__panels/registrations/` at `:1237`, `registration-row` `:1358`),
  `tests/panels/common/test_registration_actions.py:190` (`name="registrations"`), `tests/panels/learner/
  test_panels.py:136` `TestLearnerCoursesPanel`, `test_learner_course.py`, `test_actions.py`,
  `test_quick_view.py`.
- `tests/invariants/test_permission_matrix.py`, `test_config_authorisation.py` also name actions (not read).
- Playwright (`educator_interface/tests/playwright/`): `test_register_deactivate.py`,
  `test_deactivate_reactivate.py`, `test_course_restart_flow.py`, `test_course_registration_flow.py`,
  `test_keyboard_flow.py:50-64` (focus returns to the Registrations card's re-rendered trigger),
  `test_learner_page_flow.py:73-127` (heading "Registrations", `registration-row`).
- Seeds: `qa_helpers/management/commands/qa_create_learner_registrations_panel.py` (seeds every row kind for the
  panel), `qa_create_course_restart_scenario.py`, `qa_create_deadlines_seed.py`.
- Learner quick view reads registrations separately: `learner/quick_view.py:58-108` (not the panel; likely unchanged).
- Docs referencing the Registrations panel/card: `docs/user_manual/educator/change-a-learners-deadlines.md:141`,
  `pause-a-learners-course.md:120`, `spot-retired-content.md:87, 102, 180-184` (screenshot
  `educator-spot-retired-content-07.png`), `docs/product/educator-interface.md:79`.

### Skill lines that will need updating (`claude_plugins/fls-dev/skills/educator-interface/SKILL.md`)
- `:22` "| A learner's Courses tab | Register for a course (header); Restart course on each current run's row: the one registration the learner's work on that course is recorded under (not on another cohort's row for the same course, an earlier run's row or a retired course's row, which shows the Retired badge) |"
- `:23` "| A learner's Courses tab registrations table | The course name opens the learner course page (quick view; full page) |"
- `:29` "| A learner's Registrations card (Overview tab) | Deactivate / Reactivate a registration; on the row the learner's unfinished current run came through, Extend deadline and Pause course or Resume course (a retired course offers only Resume course, and only while paused) |" (goes)
- `:42` "| A cohort's Courses panel and a learner's Courses tab | Messaging settings on each registration's row..." (stays; check it still reads true)
- Learner Courses tab section `:71-103`: `:73-75` "The Courses panel is one table with one row per run (Course, Status, Progress, Items, Last completed, Actions) and nothing after it: a course's current run first, then a row per earlier run marked "Earlier run"."; `:77-79` "Restart course is on the current run's row (the card footer when shown as cards), never on an earlier run's row or a retired course's row. A retired course's row shows the Retired badge, and a row with no action has no actions cell or card footer."; `:80-83` current-run/two-cohorts rule (only that run's row offers Restart course); `:103` "The table shows as cards at 768, on a phone and beside an open quick view."
- Visual checklist `:320-326`: "On a learner's Courses tab, Restart course shows on one row per course at most ..." and "A learner's Courses tab is the table of registrations and nothing else: ..."; `:294` "Each instance-page action sits where the Placement table puts it".
- Also `claude_plugins/fls-dev/resources/mockup_shells.md:109-113` describes the Courses tab card and the Overview.
- Learner skill `claude_plugins/fls-dev/skills/learner-interface/SKILL.md:32-48` ("The course player holds every control over a run") has no rule on busy states or outline links; any new player rule goes there. Its description scopes it to "which controls belong in the course player".

## 3. Course player

### Templates and HTMX config
- Base: `freedom_ls/learner_interface/templates/learner_interface/_course_base.html` extends the panel
  framework shell (`.venv/.../panel_framework/templates/panel_framework/shell/base.html`; `<main id="interface-main">`
  at `:62`, sidebar `side-panel-body ... overflow-y-auto overscroll-contain` at `:52`). The outline renders in the
  `navigation_content` block `:141-180` as `<div id="course-toc-region">` containing the header partial,
  `course_minimal_toc.html#course-children` (`:164`), the reference link, revision entry and pause link.
  Analytics events render inside `#interface-main` (`:63-67, :73`) because only that is selected.
- `c-player-nav`: `freedom_ls/learner_interface/templates/cotton/player-nav.html:26-32`, the only place HTMX is configured:
  `<div class="{{ class }}" hx-boost="true" hx-target="#interface-main" hx-select="#interface-main"
  hx-swap="outerHTML show:window:top" hx-select-oob="#course-toc-region">{{ slot }}</div>`.
  - `hx-boost` auto-pushes the URL; no explicit `hx-push-url`, `hx-history`, `hx-indicator` or
    `hx-disabled-elt`. No `hx-sync`. Header comment `:3-24`.
  - `c-player-footer` (`cotton/player-footer.html:28-42`) wraps `c-player-nav`; Previous `c-button`
    (`data-testid="previous-button"`) on the left, slot on the right.
- Users of `c-player-nav` / `c-player-footer`: `course_topic.html:28-76` (Next as a POST form with
  `name="mark_complete"` `:32-55`, or a plain link `:57-59`, Finish Course/Home `:61-74`), `course_form.html:74-122`,
  `course_form_complete.html:289-311`, `course_item_closed.html:36-42` (and `:24, :30` outside the footer),
  `form_declaration.html:69-76`, and the reference page `course_reference_topic.html:24-39` (`c-player-nav`
  directly, with `<nav aria-label="Reference topics">`, `aria_label` "Previous: <title>").
- Not boosted: outline links. `course_minimal_toc.html:47-50` `<a href="{{ child.url }}" ...>` sit in
  `#course-toc-region` inside the shell's side panel, outside any `c-player-nav`, so they do full document
  loads; current item is a non-link `<span aria-current="page">` `:44-46`. Part rows are `li x-data="coursePart"`
  with `data-storage-key` `:105-110`. The Reference outline reuses the same partial. Outline renders for course
  detail too (`hide_status_chips`).
- `c-button`: `freedom_ls/base/templates/cotton/button.html`. Props incl. `loading=""` and `loading_text="Saving..."`
  `:19-20`. With `loading` it renders two spans `:57-61`: idle `[.htmx-request_&]:hidden`, busy
  `hidden [.htmx-request_&]:inline-flex` with spinner + loading_text. Needs `.htmx-request` on the button
  or an ancestor. Doc `:115-121` says "loading only works when the HTMX attribute is on an ancestor element...
  not on the button itself" (htmx adds `htmx-request` to the element issuing the request). For a boosted `<a>`
  the anchor is the c-button itself (class lands on the `<a>`, descendants react: works); for a boosted
  `<form>` the form gets the class, the button is a descendant (works). Nothing in the player uses `loading`
  today; `disabled` renders only as the static attribute. Tests: `base/tests/components/test_button_component.py:11-15`.
- Mark-complete button disabled with reason: `course_topic.html:35-49` uses `disabled="disabled"` +
  `id="learning-time-next"` + `aria_describedby="learning-time-reason"` (presence/learning-time). A busy state
  must not clash with that disabled state or with `partials/presence_clock.html`.

### Quiz pages (answers.md: busy state wanted here too)
- `learner_interface/course_form_page.html` (the exam runner page; extends `_exam_runner_base.html`, which
  has only `extends "_base.html"`, `alpine_components`, `header`, `footer` blocks, no buttons; `course_form_page.html`
  overrides `body`). It is sidebar-less and is NOT inside `c-player-nav`, no hx-boost: plain full-page POST/GET.
  Buttons:
  - Previous: plain `<a class="btn btn-ghost btn-sm ...">` `:380-386`, GET, "does NOT save answers".
  - Next (non-final): `<button type="submit" form="runner-page-form" x-ref="nextButton" class="btn btn-primary btn-sm ...">` `:399-405`
    (PRG save then advance, full-page).
  - Next (final): same button with `x-on:click.prevent="openSubmitDialog($el)"` `:416-423`; the dialog's
    `Submit` `c-button` has `x-bind:disabled="submitting"` `:498-503` (an existing Alpine double-press guard,
    `examRunnerForm.submit` in `learner_interface/static/learner_interface/js/alpine-components.js:324+`).
  - Exit dialog `Leave and save` / `Leave and submit` `c-button type=submit form=runner-page-form formaction=...`
    `:181-188, :195-202`; hidden Enter-default button `:80-82` ("hands the press to Next" via `pressNext`).
  - Page dots anchors `:29-46`, `exam-page-dots` partial.
  The runner uses CSP-build Alpine (no inline expressions; "All Alpine wiring uses registered method names only"
  `:19`). Full-page navigations on every Next, so `htmx-request` never applies; a busy state here would be
  Alpine/`submit`-event driven or the page would need boosting (a larger change; `examRunner` has a
  `beforeunload` warning and focus handling).
- Other form pages: `course_form.html` (start page; footer `:74-122`), `form_declaration.html:69-76`
  (submit in `c-player-footer`), `course_form_complete.html`, `course_item_closed.html`.
- Reference pages: `course_reference_topic.html:24-39` (boosted already via `c-player-nav`), `course_reference.html`
  (listing; outline `reference_outline.html`).

### What the server does per step
- URLs: `learner_interface/urls.py` (not read); item route `view_course_item(course_slug, index)` `views.py:2248-2499`
  (`@login_required @refuse_earlier_run`). Boosted/htmx requests get the SAME full page; there is no
  `HX-Request` branch in the player views (only dashboard `dashboard_sections.py:49`, revision `views.py:3718`
  `_htmx_redirect`, `vary_on_headers` on dashboard `:874`). hx-select picks `#interface-main` and
  `#course-toc-region` out of the full document in the browser.
- Mark-complete: `view_topic` `views.py:2677-2743`: POST `mark_complete` sets `complete_time` then
  `redirect(next_url)` (or `course_finish`) `:2701-2719`. A boosted POST therefore costs POST (full item
  pipeline up to the redirect, since the view runs the gates and `_topic_progress_for_visit` before
  `view_topic`) + a follow-up GET of the next item with its own full pipeline: two requests, each building
  the outline.
- Pipeline in `view_course_item` (each step):
  1. `course = get_object_or_404`, `_course_access_decision` `:2255`.
  2. `course.viewable_collection_items()` `:2257` (memoised per instance:
     `content_engine/models/courses.py:528-570`, one items query with `prefetch_related("child")` = one query
     per content type; `live_collection_items` `courses.py:39-47` in memory).
  3. `_ensure_player_course_progress` `:2304` (`learner_for_course` + `ensure_course_progress_record`).
  4. `_player_course_index` `:1960-1998` -> `get_course_index` `learner_interface/utils.py:583-661`
     (outline build #1): `_fetch_player_progress_maps` `:477-545` (TopicProgress query + CourseFormAttempt query
     with `select_related("form_progress__form")`, plus extra-attempts query only if a failed capped quiz
     `:548-580`), then `create_child_dict_with_flattened_index` `:858-1036` per item: pure Python but one
     `reverse("learner_interface:view_course_item")` per item row (`:915, :1010`), `get_content_status`,
     `_deadline_keys`, dict build. Parts recurse via `live_collection_items(content_item)` (cached).
  5. Rebuild of the outline when the item is a form with a stale open attempt (`:2358-2379`) and on a topic's
     first visit (`:2455-2467`), so up to 3 builds per request. `TopicProgress.get_or_create` or `save` per
     visit `:2657-2674`; `update_current_run(...)` write `:2427`; presence stamp, `records_learning_time`.
  6. `_player_chrome_context` `:2555-2654`: `get_item_part` (walks course, `utils.py:457-474`), `current_part`
     placement scan `:2597-2609`, `current_entry(rows)`, `_outline_header_context` (`next_deadline_card`
     `:2523-2552`), `_revision_due_text`, self-pause decision.
  7. Template render: whole shell + outline, `course_minimal_toc.html` loops every row, each row with several
     `{% include %}`/partials (`content-row-inner`, `content-icon`, `content-title`, `due-date`), `<c-icon>`,
     `<c-chip>`, `<c-deadline-label>` cotton components, per-part `x-data`, `course_part_storage_key_tag`
     template tag per part. Cost is O(rows) in Python; cotton component rendering per row is the likely heavy
     part but nobody has measured it.
- Query counts: current budget guards, cold first visit 78, revisit 62 (`learner_interface/tests/views/
  test_course_player.py:1505-1542` docstring `:1509-1532`); the 13-item `big_course` fixture `:1545-1595`
  is 80 (two more queries, from forms). `test_player_page_query_count_does_not_grow_with_items` is the guard that
  query count does NOT grow with item count, so DB queries per se are flat (~60-80), i.e. the O(n) part is Python
  and template work plus the HTML size shipped and parsed/swapped. Other budgets: `:4352` (76), `:5770` (64),
  `:4985-4992` (chip outline, compares against baseline), `test_form_runner.py:4996 FILL_PAGE_QUERY_BUDGET`,
  `:5793` (75), `test_presence_interaction.py:432` (45), `test_middleware.py:275` (40),
  `test_course_detail.py:1955` (45), `test_utils.py:1203` and `test_course_reference.py:414` (`REFERENCE_QUERY_BOUND`).
- Middleware/presence: `learner_interface/middleware.py:40, 93-102` classifies `HX-Request` non-GET as
  `HTMX_SAVE`; `presence.py:163-174` treats `HX-Boosted: true` as a navigation. Tests `test_middleware.py:144-145`,
  `test_presence.py:408`, `test_course_shell.py:143`.
- Plain 403/404 on a learner request: `data-htmx-no-reload` on the wrapper (`_course_base.html:35`;
  handled in `base/static/base/js/alpine-components.js:16`).
- Redirects out of the shell: `base/static/base/js/interface-swap-fallback.js:9-18` (loaded globally in
  `_base.html:63`): on `htmx:beforeSwap` for target `#interface-main`, if the response lacks `id="interface-main"`
  it cancels the swap and does `window.location.href = responseURL`. A CSRF failure (`data-htmx-csrf-failure`) is left
  to base alpine-components. There is no `htmx:responseError`/`sendError` handler to clear a busy state; a network
  failure leaves `htmx-request` cleared by htmx itself (class removed in the request lifecycle) but a button disabled
  via `hx-disabled-elt` is re-enabled by htmx on error too.

### Outline client state
- `coursePart` Alpine component `learner_interface/static/learner_interface/js/alpine-components.js:70-113`:
  `expanded` initialised from `localStorage[data-storage-key]` `:77-80`; auto-expands (no write) when
  `data-contains-current="true"` and scrolls the current row into view `:85-88, :97-102`; `toggleExpanded` writes
  localStorage `:103-108`. Storage keys: `learner_interface/templatetags/course_storage_keys.py`
  (`course_part_storage_key_tag`).
- The OOB swap replaces `#course-toc-region` (child of the scrolling `side-panel-body`, which sits under the
  shell's `x-data` panel). The scroll container and open/closed state of the panel (mobile dialog) survive
  (`_course_base.html:147-153` comment), but every `li x-data="coursePart"` is a brand new component:
  state is rebuilt from localStorage (manual toggles persist, auto-expanded parts do not), and each new
  contains-current part runs `scrollIntoView({block:"nearest"})` on every step. `coursePlayer` `:126-135`
  (on `course_topic.html:12`, inside `#interface-main`, re-inits each swap) also scrolls the current outline row
  into view with `document.querySelector('[aria-label="Course outline"] [aria-current="page"]')`.
- htmx config `base/templates/_base.html:87-88`: `{"historyCacheSize": 0, "historyRestoreAsHxRequest": false,
  "attributesToSettle": ["class","width","height"]}` (no history snapshots; back/forward re-fetch the full page;
  settle-attribute list excludes `style` so `x-show` display survives a same-id swap). htmx 2.0.8 from CDN `:54`.
- `ux` comments: `partials/analytics_events.html:13`, `google_tag/.../google_analytics_events.html:4` remove themselves
  so history snapshots stay clean.
- No-JS: all controls have real `href`/`<form method=post>`; the boost config is attributes only, so with JS off
  they are plain links/forms (the Next form is a plain POST+redirect). Keep that.

### Busy/loading conventions already in the project
- `c-button loading=true loading_text="..."` (see above); used by the panel framework forms: golden markup
  `base/tests/components/test_panel_form_golden_markup.py:67, 159-162, 192-193` (form has `hx-disabled-elt` +
  `hx-indicator` pointing at the submit); `hx-disabled-elt="find button[type='submit']"` / `"this"` /
  `"#app-modal-body button[type='submit']"` on educator dialogs (`educator_interface/templates/.../modal/*.html`),
  `comms/partials/composer.html:38`, `course_interest/partials/express_interest_cta.html:15-47`,
  `course_applications/partials/claim_link_notice.html:50-67` (two spans keyed on `[.htmx-request_&]`),
  `accounts/panels/email_addresses.html:26-33`, `deadline_extend_preview.html:18` (`hx-disabled-elt="unset"`
  opts out). `base/templates/cotton/loading-indicator.html` (`.htmx-indicator`). `aria-busy="true"` is used on
  region cards in educator panels (tests `test_report_panels.py:563, 1170`), nothing in the player.
- `ds:htmx` skill (`/home/sheena/workspace/control_plane_plugins/plugins/django-stack/skills/htmx/SKILL.md`; the
  `ds` path in the brief resolves to `django-stack/skills/htmx`): `:160-200` Loading Indicators: `.htmx-request`
  on the issuing element or the `hx-indicator` element, `.htmx-indicator`, standalone `c-loading-indicator`,
  inline button swap with `[.htmx-request_&]:hidden` / `hidden [.htmx-request_&]:inline-flex`; "check what exists
  before adding" (`c-button loading`). `:152-158` `hx-boost="false"`. `:202-207` HTMX for server interaction,
  Alpine for client UI state. Testing: `HTTP_HX_REQUEST="true"` header `:209-219`.
- Not yet used anywhere: `hx-disabled-elt` on a boosted nav control, `hx-sync`, `aria-busy`/live-region announcement
  for a boosted link. An `<a>` cannot be `disabled`; double-press protection for links needs `hx-sync` or
  `hx-disabled-elt` + `pointer-events` (htmx adds `disabled` attr to the element; not meaningful for `<a>`) or
  `aria-disabled`. The htmx boost default for links already drops an in-flight request when another is made on
  the same element, but different links race (htmx default `hx-sync` is per-element, boosted anchor in a
  `<div>` inherits nothing).

### Existing player tests
- Django: `learner_interface/tests/views/test_course_player.py` (large; boost attr check
  `:1056 assert 'hx-select-oob="#course-toc-region"' in response.content.decode()`; OOB region content
  `:5511-5528`; outline li/button `:5221, :5584`, `#course-toc-region nav` `:4938, :5003`),
  `test_course_reference.py` (`:580` outline links, `:670` HX request, `:709`, `:745-804` Reference nav parts,
  `:880-946`), `test_course_access.py:1520-1538`, `test_course_shell.py:143`, `test_retired_outline.py`,
  `test_form_runner.py`, `test_course_paused.py`, `tests/components/test_course_shells.py`,
  `test_utils.py` (outline builders, `get_course_index_status_semantics_preserved` in `test_course_player.py:1598`).
- Playwright (`learner_interface/tests/playwright/`): `test_course_browse_flow.py` (HTMX error recorder `:168-187`,
  `_outline_course` `:190-202`, `test_outline_follows_next_and_previous` `:1542-1593` covers boosted
  Next/Previous incl. POST->302->GET, asserts no `htmx:*Error`), `test_form_flow.py`,
  `test_course_self_pause_flow.py:115`, `test_revision_flow.py:118`, `test_minimum_learning_time_flow.py`,
  `test_presence_flow.py`, `helpers.py`.
- Base component: `base/tests/components/test_button_component.py`.

### Large course for measuring
- Nothing that builds a very long course was found. Closest: `qa_helpers/management/commands/
  qa_create_outline_render_scenario.py` (topics in one level, no parts; five courses, small),
  `qa_create_browsable_course.py`, `qa_create_course_structure_variants.py`, `qa_create_course_player_learner.py`
  (login-ready learner with partial progress and resume index; `--help` options not read),
  `qa_set_item_completion.py` (set per-item completion), `qa_reset_learner_progress.py`. The unit-test fixture
  `big_course` (`test_course_player.py:1545-1562`: 10-topic part + 3 forms) is only 13 items, with `FormFactory`,
  `TopicFactory`, `CoursePartFactory`, `LearnerCourseRegistrationFactory` ready for a parametrised large version.
  A new seed (e.g. N parts x M topics) will be needed to measure.

## Conflicts and overlaps

In-progress specs on this repo (`spec_dd/2. in progress/` in the worktrees):
- `bugs-noticed-while-onboarding-1-staff-roles` (sibling; roadmap says parallel): staff panels
  (`educator_interface/panels/staff/*`, cohort Settings). Shared file risk: `fls-dev/skills/educator-interface/SKILL.md`
  Placement table (staff rows `:35`) and `docs/product/educator-interface.md`; `educator_interface/tests/helpers.py`
  (staff helpers sit beside the registration helpers I need to edit). No code overlap with learner/course/player files.
- `ux-bugs-and-polish` (ready, `spec_dd/1. next`; also a stale copy under `2. in progress` in `main`): "illegible
  disabled buttons" (`c-button` disabled state), learner callouts/toasts, quiz copy. Collides with this spec on
  `freedom_ls/base/templates/cotton/button.html` (disabled/loading styling), `course_form_page.html`,
  `course_topic.html`, `course_form_complete.html`. A busy button is a disabled button, so agree one look.
- `user-manual-bugs-render-2026-12-16` (in progress): renders manual screenshots incl. educator Courses list and
  learner Registrations card; user-manual pages that name the Registrations card (list above under Tests/Docs) and
  screenshot `educator-spot-retired-content-07.png` will go stale; also seeds "QA Outline Course". Touches `docs/user_manual/*`.
- `bugs-gneral-stupidity-and-wastefulness` (in progress, other worktree): demo/QA seed consolidation
  (`research_fake_data.md` lists `qa_create_learner_registrations_panel`, `qa_create_outline_render_scenario`). Any
  new/removed qa seed in this spec may collide with its inventory.
- `deadlines-6-educator-management` (an idea/todo copy lives under `bugs-gneral-stupidity-and-wastefulness` worktree's
  `2. in progress`; its code is already on this branch): the action classes this spec moves
  (`learner/deadline_actions.py:752-850`, `RegistrationRow` fields) belong to it. This spec only moves where they render.
- `update_content_from_repos-1-repo-ownership` (closed out per recent commits; folder still listed in another
  worktree): touches retired content; no known file overlap with this spec.
- Others on `main` roadmap that may collide with the player: `learner-quiz-ux` (named in `ux-bugs-and-polish`), anything
  editing `cotton/player-footer.html`, `course_topic.html`, `_course_base.html` or `utils.py:get_course_index`.
- Extracted package: `panel_framework` (`.venv/lib/python3.13/site-packages/panel_framework/`) is read-only here and
  changes follow `Skill(xpkg:extracted-packages)` in a paired worktree. Nothing found so far requires a framework
  change (row actions via `c-data-table-actions layout`; filters/search are plain config), but a row-actions overflow
  menu or an `aria-busy`/loading hook in the framework would.

## Gaps / not verified
- Not read: `learner_interface/urls.py`, `reports/gather.py:gather_learner_course_details`, `_deadline_keys`
  (assumed pure Python), `invariants/test_permission_matrix.py`, `course_form.html` body, the full seed command
  options, `docs/user_manual/educator/spot-retired-content.md` beyond the lines quoted. No timings (no shell).
- Whether the real cost on a long outline is DB, template render or browser swap is unmeasured (matches the idea's
  open question). Evidence so far: DB queries are flat in item count (guard tests), per-row work is Python + cotton
  rendering + `reverse()`, and boosted requests ship and parse the whole page then discard all but two fragments.

status: ok
