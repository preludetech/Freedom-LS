# Research: codebase (user-manual-bugs-render-2026-12-16)

Scope per `answers.md`: A1-A7, B2, B3, B4 (B1 out, demo_content untouched), C validators and C flow map.
Paths are from the repo root. "Package" = the extracted `django-panel-framework`, pinned `v0.22.0` in
`pyproject.toml`, installed at `.venv/lib/python3.13/site-packages/panel_framework/`. A change there
follows `Skill(xpkg:extracted-packages)` (package worktree, release, `sync_pin`); `.claude/xpkg/config.md`
has no link worktree set.

## A1. Disturbed attempt ends at different times (learner vs educator)

- Learner page: `freedom_ls/learner_interface/templates/learner_interface/partials/disturbance_note.html`
  (included from `course_form_complete.html:77`) writes `{% local_time form_progress.disturbed_at %}`.
  Tag: `freedom_ls/base/templatetags/time_tags.py::local_time`. Server text is the site zone
  (`site_zone_text`, `freedom_ls/site_aware_models/time_zones.py`), then the `localTime` Alpine component
  (`freedom_ls/base/static/base/js/alpine-components.js`, `learner_interface/.../alpine-components.js`)
  rewrites it into the viewer's browser zone.
- Educator page: `freedom_ls/educator_interface/panels/learner/quiz_attempt.py` (summary panel, lines ~310-321)
  `detail_row("Completed" / "Disturbed at", ..., "datetime")`. The package renders it with
  `panel_framework/templates/cotton/panel-datetime.html`, which uses `{{ value|date:"H:i" }}` in Django's
  current zone. `settings.TIME_ZONE = "UTC"` (`config/settings_base.py:284`) and nothing calls
  `timezone.activate` (grep: no match), so the educator sees UTC.
- Likely root cause: two display rules. The learner's time is the browser's zone (render browser was
  UTC+2, hence 04:51), the educator's is server UTC (02:51). FLS's own `<c-datetime>`
  (`freedom_ls/base/templates/cotton/datetime.html`, `freedom_ls/base/date_display.py`) also uses the current
  zone, as does `reports/.../learner_detail.html:74`. `SiteTimeZoneConfig` (site zone) is never activated for
  rendering. Fix choices: make educator datetimes use `local_time` (browser zone), or make the learner note
  show the site zone only; the `panel-datetime` cell lives in the package.
- Tests: `freedom_ls/base/tests/templatetags/test_time_tags.py`, `freedom_ls/base/tests/playwright/test_local_time.py`,
  `freedom_ls/learner_interface/tests/views/test_form_disturbance.py`,
  `freedom_ls/educator_interface/tests/panels/learner/test_quiz_attempt.py` (~251, ~1150, ~2345 asserts the
  `<time datetime>` attribute). Other `c-datetime` users would change too if the cell changes.

## A2. Quiz results table collapses when the quick view opens

- Panel: `freedom_ls/educator_interface/panels/learner/learner_course.py` `LearnerCourseQuizResultsPanel`
  (line ~437) with `LearnerCourseQuizTable` (`child_rows_collapsed = True` line 379, `cards_when_narrow = True`
  line 380). Cells: `educator_interface/templates/educator_interface/partials/learner_course_quiz_*.html`
  (`_card`, `_title`, `_attempts`, `_figure`, `_latest`, `_actions`).
- Cause is in the package: `templates/cotton/data-table.html` switches table vs card list on the width of the
  `@container` wrapper (`@min-[58rem]`), and `panel_framework/partials/quick_view_host.html` (line ~85-89) adds
  `padding-inline-end: 30rem` to the page at >=1280px, so the container drops under 58rem and the card list
  shows. Table and card list each have their own `x-data="childRows"` (`static/panel_framework/js/alpine-components.js`
  ~1699-1733: "the two share nothing"), and `data-child-rows-collapsed` starts the card instance collapsed. So the
  expansion state does not carry across the layout switch.
- Fix lives in the package (share `collapsed` state between the two instances, or stop the dock changing the
  layout), unless FLS drops `cards_when_narrow` for this table (an FLS-only workaround at
  `learner_course.py:380`). Same cause class as A3.
- Tests in FLS: `educator_interface/tests/playwright/test_learner_page_flow.py`, `test_learners_table_layout.py`
  (layout); the card/table behaviour tests are in the package repo.

## A3. Bulk selection ticks lost on narrowing

- Learners table: `freedom_ls/educator_interface/panels/learner/data_tables.py` (bulk actions on
  `LearnerDataTable`). Behaviour is the package's `tableSelection` Alpine component
  (`alpine-components.js` ~1020-1212) and `cotton/data-table.html` / `data-table-card.html`.
- Root cause (in code): every row has two checkboxes named `keys`, one in the `<table>` and one in the card
  (`data-table-card.html:42`). `update()` counts only the visible ones (`_visibleRowBoxes`, uses
  `offsetParent`) and sets `count` and the select-all box, but nothing copies a tick from the hidden box to the
  visible one when the viewport changes, and nothing re-runs `update()` on resize. So count ("2 selected") and
  select-all keep their state while the newly shown card boxes are unticked.
- Fix lives in the package. Tests: package repo; FLS has `educator_interface/tests/panels/learner/test_bulk_actions.py`
  and `tests/panels/common/test_table_toolbar_markup.py` (server markup only).

## A4. History names an actor by email after the account gains a name

- Write time snapshot: `freedom_ls/audit_log/writer.py:91` `actor_label=actor.display_name`; model
  `freedom_ls/audit_log/models.py:95` `actor_label` (docstring: labels keep an entry readable after the actor is
  gone; append-only, `AuditLogEntryQuerySet.update` raises `AppendOnlyError`). Display name falls back to the
  email when the name is blank (`freedom_ls/accounts/models.py:72 display_name_for`, `:167`).
- Read side: `educator_interface/templates/educator_interface/data-table-cells/audit_who.html` and
  `partials/audit_person.html` pass `label=object.actor_label`, `user_pk=object.actor_id`;
  `audit_row_detail.html:19-22` too; export `_export_who` (`panels/audit_log/data_tables.py:153`);
  actor filter `panels/audit_log/filters.py:57` already uses live `actor.display_name`. The querysets already
  `select_related("actor")` (`panels/audit_log/config.py:44`, `data_table_panels.py:58`). Learner History tab
  uses the same cells (`panels/learner/data_table_panels.py`).
- Likely fix: when `actor` is set show the live name, fall back to `actor_label` when it is null (deleted user).
  That keeps the append-only design (no row rewrite). `target_label` has the same snapshot behaviour
  (`record_entry` callers pass `target_label=user.display_name`, e.g. `role_based_permissions/utils.py:277`).
  Note in the render the name appeared only because `qa_apply_persona_map` renames `demodev@email.com` after
  the seed wrote the rows.
- Tests: `freedom_ls/audit_log/tests/test_writer.py`, `educator_interface/tests/panels/audit_log/test_data_tables.py`
  (15 `actor_label` refs), `tests/panels/learner/test_data_table_panels.py` (8). Several assert the stored label
  shows; they need updating where the live name should win.

## A5. Remove the question UUID from the educator Paper

- Template: `freedom_ls/form_engine/templates/form_engine/answers/question.html` lines 18-19, the
  `<code data-testid="question-id">{{ question.id }}</code>`, plus the header comment (lines 9-10) and the
  `min-w-0 flex-col gap-0.5` wrapper. Included only by
  `educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html:35` (grep: the only
  `answers/question.html` include), so removing it affects only the educator Paper.
- `quiz_attempt_paper_region.html:33` keeps `id="question-{{ question.id }}"` as an anchor (used by
  `quiz_attempt_verdict.html:27` `#question-<id>`); keep it.
- Tests to change: `freedom_ls/form_engine/tests/test_answer_templates.py` lines 68-88
  (`test_the_question_shows_its_number_id_and_text` asserts `str(question.id) in text`;
  `test_the_question_id_sits_under_the_question_text_as_code`). A past spec
  (`spec_dd/3. done/2026-12-08_15:20_sacaa-compliance-content-versions-and-access-5-answered-version-review/research_codebase.md`)
  recorded the id as intended; this answer reverses it.

## A6. Email footer shows port 8000

- Footer: `freedom_ls/accounts/templates/emails/base_email.html:34` and `base_email.txt:8` write
  `{{ email_label|default:current_site.name }} | {{ current_site.domain }}`. `current_site.domain` is the
  `Site.domain` row, which for DemoDev is `127.0.0.1:8000` (`dev_tools/management/commands/create_demo_data.py:33`
  `demo_sites`). The link in the body uses the request host. Context is built in
  `freedom_ls/accounts/allauth_account_adapter.py` (~72-170, injects `email_logo_url` / `email_label`;
  `_resolve_email_logo_url` also uses `current_site.domain` at :170 for the logo URL).
- Other users of `Site.domain` in emails: `accounts/account_setup.py:98` (`setup_url`, uses `user.site.domain`);
  `course_applications/emails.py`. Dev already pins any port to the DemoDev site (`ForcedSiteHostMiddleware`,
  `FORCE_SITE_NAME` in `config/settings_dev.py`), so the Site row can't hold the real port. In production
  `Site.domain` is correct, so the fix is probably dev-only (drop the domain from the footer, or use the
  request host).
- Tests: `freedom_ls/accounts/tests/test_email_utils.py` (render with `base_context`, `email_label` "TestSite"),
  `test_allauth_account_adapter.py`, `test_account_setup.py:256`.

## A7. Smaller items

- Org tile "N" / "DemoDev" instead of a logo. Code is fine: `content_engine/templates/cotton/organisation-mark.html`
  (profile_logo, else logo, else initials) and `educator_interface/scoping.py::organisation_mark_url`. Data cause:
  - Northwind Logistics logos come from `freedom_ls/dev_tools/demo_organisations.py` (`ensure_demo_organisations`,
    `ensure_northwind_logistics`, fixtures `freedom_ls/dev_tools/fixtures/northwind-logistics-*.png`, filled by
    `dev_tools/organisation_logos.py::fill_empty_logos`). But `content_save`
    (`content_engine/management/commands/content_save.py:957-978`) creates a missing organisation named by a
    course's `organisations:` slug with no logo, so loading demo content before any seed that calls
    `ensure_demo_organisations` leaves a logo-less Northwind. `create_demo_data` (line 131) does call it.
  - "DemoDev" is the site's default organisation, made by the Site post-save receiver
    (`freedom_ls/organisations/signals.py:34`), with no logo and nothing fills one. Fixing = give it a logo in
    `create_demo_data` / `qa_helpers/your_brand.py`-style helper, or accept that it is not a manual-visible org.
  - Tests: `qa_helpers/tests/test_your_brand.py`, `content_engine/tests/demo_content/test_organisation_courses.py`.
- Audit log "Role removed" generic person icon. `role.removed` entries have `target=user`
  (`role_based_permissions/utils.py::_record_role_change`, :273-283). `panels/audit_log/data_tables.py::_attach_people`
  sets `target_user_pk` only when the user row still exists; `partials/audit_person.html` shows
  `fallback_icon="user"` (neutral circle) for a label with no pk. Marcus Ellis's user is deleted on purpose by
  `qa_create_audit_log_history.py:221`; Vic Moyo comes from `qa_create_extra_attempts_scenario.py` (staff
  member). So it is the designed deleted-user look; to show initials, drop `fallback_icon` for a deleted
  person in `audit_person.html` (the package's `panel-avatar-chip.html` derives initials from `name` when no
  `fallback_icon`), or change the seeds so the user still exists.
- Ben Carter 0% / "No recorded activity". Seed `qa_create_learner_administration_scenario.py:228,264-266`
  `_ensure_progress(... , 10)` / `70` writes the stored `CourseProgress.progress_percentage` only. The Learners
  list Courses cell uses recomputed completion and the at-risk rule
  (`panels/learner/data_tables.py::ranked_course_summaries` uses `detail.completion_percentage`;
  `freedom_ls/reports/at_risk.py::NoRecordedActivityRule` fires when `has_any_progress` is false). A seeded
  percentage with no completed items reads 0% and "No recorded activity". Fix is in the seed: complete real items
  (helpers in `qa_set_item_completion.py`: `_complete_topic`, `_complete_form`). Test:
  `qa_helpers/tests/management/commands/test_qa_create_learner_administration_scenario.py`.
- Exit test ignored click: no code cause found (idea says possibly automation timing); nothing to change.

## B2. Seeds named after the scenario (rename to realistic names; QA plans need not be updated)

Naming rule: `claude_plugins/fls-dev/resources/qa_data_helper.md` "Seed identities" (no "QA", `qa_`, `qa-`, `@qa.test`
for organisations, cohorts, people; Your Brand / Northwind Logistics; persona map emails). The check helper
`freedom_ls/qa_helpers/tests/seed_identity.py::identities_that_read_as_test_data`
(`TEST_DATA_PATTERN = QA|qa\.test|qa_|qa-`) only looks at user emails/names, cohort names and organisation names,
not course, quiz, question or option titles. Seeds have a test each under
`freedom_ls/qa_helpers/tests/management/commands/test_<seed>.py` that assert the current names.

| Seed | Where the names are | Notes and conflicts |
| --- | --- | --- |
| `qa_create_extra_attempts_scenario` | `COURSE_TITLE`, `COHORT_NAME` (lines 110-112), `CAPPED`/`CAPPED_WITH_WAIT`/`WAIT_ONLY` via `_quiz(...)` lines 129-131 | `COURSE_SLUG = "extra-attempts-qa-course"`. Test asserts "Capped quiz", "Wait-only quiz", cohort name (`test_qa_create_extra_attempts_scenario.py` 92-201). `qa_seed_attempt_status.py:156` has its own "Wait-only quiz". Flows 422, 559, 574 use this seed. |
| `qa_create_disturbance_quizzes` | `COURSE_TITLE` "Timed Quiz Practice" (already renamed), `QUIZZES` titles lines 110-127, `PART_TITLE` "Timed part", `PAGES` "First page" / "Is this the first page of the quiz?" lines 86-97 | Slugs `qa-disturbance-*`. `flows.md:477-478` uses `--course-slug qa-disturbance-quizzes` and Start `/courses/qa-disturbance-quizzes/`; renaming the slug needs the flow map edit. Registers the admin persona as learner via `_get_learner(site)` (`demodev@email.com`, docstring line 21, `_build_cohort` :231). |
| `qa_create_mark_moderation_scenario` | `COURSE_TITLE` "Assessment Moderation Practice", `COHORT_NAME`, quiz "Moderation Practice Quiz M" line 142, "Quiz M questions" 149, option "Very Fast Rockets" 156, topic titles 105-107 | Question versions: `_sit(... started_days_ago=1)` line 263 backdates the attempt, while `FormQuestionVersion.saved_at` is `auto_now_add` (`form_engine/models.py:616`), so versions post-date the attempt. Test: `test_qa_create_mark_moderation_scenario.py:80`. |
| `qa_create_attempt_review_scenario` | titles at lines 181, 241, 274, 312 ("... (legacy)", "(revised)", "(item removed)"); slugs `qa-attempt-review-*` | Learner in no cohort: cohorts C1/C2 only for chosen learners (lines 782-787). No commit: `qa_helpers/question_versions.py::save_missing_question_versions` passes `""` as `source_commit` (`FormQuestionVersion.source_commit`, models.py:617). Flows 378, 391. Uses `ensure_northwind_logistics` (:758). |
| `qa_create_multiselect_quiz_scoring`, `qa_create_form_question_types` | `qa_create_form_question_types.py:54-61` ("QA Question Types Course", "QA All Question Types Form", "QA Question Types Page", "MC question" :63, "Checkbox option A" :183); multiselect: `COHORT_NAME` :111, `NO_PCT_*` titles/slugs :94-104; imports the other seed | `flows.md:336` Start `/courses/qa-question-types-course/1/complete`, seed line 335. Slugs `qa-*`. |
| `qa_create_course_content_preview` | subtitle `_rich_fields` :586; "Other org topic" :666; slugs `qa-preview-*` :120-129; "Communication Report/Clean Cohort" are in `qa_create_question_access_scenario.py:132-133` (the flow seeds both) | Flows 66, 103, 438, 497 run both seeds. Test: `test_qa_create_course_content_preview.py`, `test_qa_create_question_access_scenario.py`. |
| `qa_create_quiz_declaration_scenario` | signer `"QA Decl C"` lines 206-209; defaults `qa-decl-{a,b,c}@example.com` lines 167-169 | See B4 about `--email-a`. Imports `_ensure_user` (which names new users first_name "QA", last_name = email local part) and `_register` from other seeds. |
| `qa_create_retired_content_scenario` | `COHORT_NAME` "QA Retire Cohort" :76; emails `qa.retire.a/b@example.com` :101,111 | Imported by `qa_create_retire_walkthrough_scenario` (`_complete_topic`, `_course`, `_sit_quiz_before_retirement`). |
| `qa_create_course_restart_scenario` | `REASON = "QA: course restart scenario"` :133; also `WEBHOOK_DESCRIPTION` :128, `WEBHOOK_URL` :130, `PASSWORD "qa-password-123"` :109 | Learners already `*.yourbrand.test` persona-map names. |
| Other seeds | `qa_create_outline_render_scenario.py:70,95-115` ("QA Outline Course", "QA Markdown/Hostile Category/Course"), emails `qa.outline@`, `qa.paused@example.com` :79-80, `qa_create_catchall_courses`, `qa_create_browsable_course.py:51` ("QA Browsable Course"), `qa_create_course_access_types.py:44-47` | Many more seeds still use `qa.*@email.com` (e.g. `qa_create_dev_org_baseline`, `qa_create_educator_looks_good_seed`, `qa_create_educator_page_polish_scenario`, `qa_create_staff_administration_scenario` `@qa.test`); only the ones the manual flows run matter (flows.md Seed lines). |

Cross-cutting: `qa_create_fresh_course_learners.py:68` creates new users as first_name `"QA"`, last_name = email local
part (the source of "QA qa-open-course"-style names); the persona map renames them after the seed.

## B3. Placeholder emails, duplicates, wrong organisation

- `qa_create_report_cohort.py`: `--email-prefix` default `"qa-report-learner"` (line 810), emails
  `<prefix>-NN@email.com` (help :811, output :873); `build_report_cohort` (:648) names learners with
  `_name_for(index)` (:284) from the fixed `FIRST_NAMES` / `SURNAMES` lists (lines 103-187). Because the index
  is the only input, every seed using it gets the same people: Amara Okonkwo at index 0 etc.; callers:
  `qa_create_question_access_scenario` (`REPORT_PREFIX = "access-report"`, `CLEAN_PREFIX = "access-clean"`
  :134-135, builds at :493, :505), `qa_create_audit_log_history` (imports `_name_for`, skips persona emails
  `PERSONA_MAP_EMAILS` :73), `qa_create_dronex_demo`, `qa_create_educator_polish_scenario`,
  `qa_create_report_fixtures`. Ben Carter-style duplicates (Chidi Abara, Giulia Marchetti) come from the same
  lists. Fix: make the generated name depend on cohort/organisation or offset index per caller, and change the
  default `email_prefix` to a realistic pattern. Flow `flows.md:166` runs it with `--organisation-slug your-brand`.
- Your Brand Staff list with three nameless inactive rows `qa.role.a/b/c@yourbrand.test`: not created by any
  repo seed. Spec `spec_dd/3. done/2026-12-17_10:29_user-manual-bugs-render-2026-12-13/qa_report.md:87` says
  they came from a one-off script in a past QA session, not the repo. Nothing in the repo to fix; there is no
  reset command either.
- Wrong organisation: `qa_create_dashboard_paging_fixtures.py:352 _learner_for` uses
  `get_default_organisation(site)` (DemoDev); `_register` (:361) is imported by
  `qa_create_fresh_course_learners`, `qa_create_quiz_declaration_scenario` and others (note
  `qa_create_multiselect_quiz_scoring._register` takes an `organisation=` arg already). Changing `_learner_for`
  to Your Brand (`ensure_your_brand_organisation(site)` in `qa_helpers/your_brand.py`) fixes every importer.
  Other seeds that use default org: `qa_create_learner_administration_scenario.py:208,256-260` (deliberately,
  learner "Deirdre Walsh" in the default org). Tests: `test_qa_create_fresh_course_learners.py`.
- Duplicate course titles in filters: "Workplace Communication" is created by
  `qa_create_course_content_preview.py:632` (slug `qa-preview-course`) and by
  `qa_create_learner_administration_scenario.py:70` (slug `workplace-communication`);
  `qa_create_question_access_scenario.py` builds on the preview one. "Workplace Safety Essentials" is
  `demo_content/functionality_demo_organisation_course_{harbour,northwind}/course.md` (titles in demo content,
  out of scope); `Course.label_for` already adds "(Northwind Logistics)" for another organisation's course
  (`content_engine/tests/models/test_courses.py:1251`), so only the Workplace Communication pair is fixable in
  seeds.

## B4. Seeds that can't set up their flow, or can't run twice

- `qa_create_retire_walkthrough_scenario.py`: by design it seeds the state before a retirement (docstring
  lines 1-4: "BEFORE the tester retires anything"). It imports `_register_cohort`, `_get_or_create_user` etc. from
  the multiselect seed and retire helpers from `qa_create_retired_content_scenario.py`
  (`_sit_quiz_before_retirement`, `_placements`; retirement is un-retire/re-retire inside one transaction).
  The flow (`flows.md:148-160`) needs a retired topic, question and course; the render did this through the ORM.
  Fix needs retiring through the app's retire path (content save of a changed demo file, or the
  `retired_at` fields on topic/question/course, which that module already manipulates at :183-255) or a
  documented step. It hard-codes demo content UUIDs (lines 73-82), which is why B1 stays untouched. Test:
  `test_qa_create_retire_walkthrough_scenario.py`.
- `qa_create_course_restart_scenario.py`: docstring :25-27 "A learner whose C1 run has already been restarted is
  left alone". Claire Dubois ("c", line 139) is the flow's restart target (`flows.md:363,543`), so a second run
  needs a fresh learner. Fix: reset her run (delete the restarted run and its registration) on re-run, or give
  the flow an extra spare learner. Test: `test_qa_create_course_restart_scenario.py`.
- `--email-a` default: `qa_create_quiz_declaration_scenario.py:167` `qa-decl-a@example.com`; the flow passes
  `--email-a aisha.khan@yourbrand.test`. `.claude/user-docs/personas.md` lists only the `*.yourbrand.test`
  address (no `qa-decl-a` line any more), so today the persona map no longer renames that default; the stale
  case is a database where an earlier map did. `qa_apply_persona_map.py::_retire` (:65-73) makes
  `replaced-<pk>@persona-map.invalid`. Fix: default the three emails to the persona addresses
  (aisha.khan; B and C new realistic ones) so a bare run never makes a second user.
  Tests: `test_qa_create_quiz_declaration_scenario.py`, `test_qa_apply_persona_map.py`,
  `test_seeds_with_persona_map.py`.
- `qa_create_multiselect_quiz_scoring.py` summary line: in `command` (:395-449) `learner` is bound to the
  demodev_quizqa user at :401 and then rebound by `for ... in COHORT_LEARNERS` at :433, so the print at
  :445-446 shows the last cohort learner (daniel.smit) while `created` still refers to the first. Fix: keep the
  loop variable separate. Test: `test_qa_create_multiselect_quiz_scoring.py`. (Note: its learner email is
  `demodev_quizqa@email.com`, and its educator/learner emails need no persona renames: grace.mokoena and
  daniel.smit are not in `personas.md` but are named in `flows.md`.)

## C. FLS-side render items

- Validators: `config/settings_dev.py:29` `AUTH_PASSWORD_VALIDATORS = []`; the real list is
  `config/settings_base.py:262-276` (similarity 0.7 on email/first/last name, min length 10, common, numeric).
  Conflict: `pyproject.toml:90` makes pytest use `config.settings_dev` too, so deleting the override turns the
  validators on for the whole suite (tests that post short passwords through signup/reset/set-password forms,
  Playwright flows, `qa_*` seeds go via `set_password`, which does not validate). Tests already opt in with
  `@override_settings(AUTH_PASSWORD_VALIDATORS=EMAIL_SIMILARITY_VALIDATORS)`
  (`accounts/tests/test_allauth_pages.py:234`, `test_forms.py:818`, `panels/personal_details/test_actions.py:746`)
  and `accounts/tests/test_views.py:867` reads `settings_base.AUTH_PASSWORD_VALIDATORS`. Safest: keep `[]` only
  when `TESTING` (the flag defined at `settings_dev.py:38`, after line 29, so the assignment must move). Dev logins
  built by `create_demo_data` (password == email, via `set_password`) are unaffected; the persona passwords
  (`manual-pass-2026`, `Learning-path-2026`) pass the list.
- Flow map: `.claude/user-docs/flows.md` (shape in the user-docs plugin's `flow_map.md`; persona map
  `.claude/user-docs/personas.md`, config `.claude/user-docs/config.md`).
  - `Start: /educator/learners` appears 11 times (lines 149, 167, 182, 215, 379, 392, 407, 423, 439, 529, 544).
    `educator_interface/urls.py` has only `^$` (root redirect), `^create/$` and `organisations/<slug>/...`, so
    `/educator/learners` 404s. The same applies to `/educator/cohorts` (line 67), `/educator/courses` (104) and
    `/educator/staff` (498); `/educator/` (560, 575) works as a redirect via `views.interface_root`. Use
    `/educator/organisations/your-brand/<tab>` as lines 228 and 244 already do.
  - Persona display names: grep for `QA qa-` and `qa-open-course` finds nothing in the repo (outside spec_dd);
    every persona line in `flows.md` already carries a realistic name. Check that every persona's email is in
    `personas.md` or a seed's own realistic user: `grace.mokoena@` and `daniel.smit@` (flows 335) are from
    `qa_create_multiselect_quiz_scoring` and are not in the map. The flows pass `--email-a aisha.khan@...`; the
    `qa-open-course` style names came from `qa_create_fresh_course_learners.py:68`.
  - Flows that name seed slugs: line 336 `/courses/qa-question-types-course/1/complete`, 477-478
    `qa-disturbance-quizzes`; seed renames in B2 must update these.

status: ok
