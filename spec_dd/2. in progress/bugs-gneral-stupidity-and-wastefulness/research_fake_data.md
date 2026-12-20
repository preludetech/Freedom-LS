# Research: the code that creates fake data

Scope: owner brief, section "dev content stupidity". Demo and QA data never need to be realistic. Only data in user-manual screenshots does. Nothing here proposes making demo or QA data nicer.

Method: Grep and Read only (no shell). Line counts are exact (ripgrep `^` counts). Reference checks are exact greps over the paths named. Items marked (inferred) were not checked directly.

Baseline used: the worktree `/home/sheena/workspace/lms/freedom-ls-worktrees/user-manual-bugs-render-2026-12-16` (called "the manual worktree" below). Its `qa_helpers` has 128 commands and 38,446 command lines. Main has 128 commands and 38,967 lines. The two differ:

- Main has `qa_create_audit_log_coverage_seed` (451 lines). The manual worktree does not.
- The manual worktree has `qa_create_seeded_courses` (32 lines) and `seeded_courses.py` (1,827 lines). Main has neither.
- The manual worktree's `qa_helpers` totals 51,445 lines in 214 .py files. About 10,235 of those are tests under `qa_helpers/tests/`. The rest, about 2,700, is helper modules.

## Checked keep and delete lists

These replace the counts in "Conclusions" and section 2 below. Those missed eight commands that First-Class-LMS runs from its `system_qa/` plans. The counts cover `main` plus the `user-manual-bugs-render-2026-12-16` and `deadlines-6-educator-management` branches, and follow every import between commands.

- 131 commands, about 39,500 lines. Keep 54 (about 18,400). Delete 77 (about 21,100).
- Kept: 33 the manual needs, 13 more First-Class-LMS needs, 8 general tools.
- First-Class-LMS runs these from `system_qa/`: `qa_create_application_docs_scenario`, `qa_create_course_access_types`, `qa_create_course_player_learner`, `qa_create_course_visibility`, `qa_create_free_text_survey`, `qa_create_incomplete_registration_learner`, `qa_create_password_reset_learner`, `qa_create_rich_dashboard_learner`. Several are listed as unused below; they are not.

Delete:

- `qa_create_account_page_users`
- `qa_create_admin_constraint_fixtures`
- `qa_create_admin_render_seed`
- `qa_create_admonition_scenarios`
- `qa_create_application_review_accounts`
- `qa_create_application_review_states`
- `qa_create_audit_log_coverage_seed`
- `qa_create_audit_log_paging`
- `qa_create_audit_log_subjects_scenario`
- `qa_create_branching_survey`
- `qa_create_browsable_course`
- `qa_create_bulk_applications`
- `qa_create_bulk_operations_scenario`
- `qa_create_catchall_courses`
- `qa_create_checkbox_scoring_quiz`
- `qa_create_coming_soon_sections`
- `qa_create_course_cohort_registrations`
- `qa_create_course_detail_variants`
- `qa_create_course_price_scenarios`
- `qa_create_course_structure_variants`
- `qa_create_dashboard_applications_panel`
- `qa_create_deactivated_self_registration_scenario`
- `qa_create_deadline_outline_scenario`
- `qa_create_deadlines_seed_extras`
- `qa_create_dev_org_baseline`
- `qa_create_dialogs_without_js_scenario`
- `qa_create_direct_course_registrations`
- `qa_create_educator_interface_seed`
- `qa_create_educator_looks_good_seed`
- `qa_create_educator_page_polish_scenario`
- `qa_create_educator_polish_scenario`
- `qa_create_educator_small_polish_scenario`
- `qa_create_empty_learner_cohort`
- `qa_create_ended_access_learner`
- `qa_create_erase_users`
- `qa_create_error_pages_seed`
- `qa_create_export_edge_users`
- `qa_create_form_attempt_history`
- `qa_create_form_count_edge_cases`
- `qa_create_form_course_scenario`
- `qa_create_form_first_course`
- `qa_create_formula_title_course`
- `qa_create_ga_setup_seed`
- `qa_create_header_bar_users`
- `qa_create_hr_attributes_scenario`
- `qa_create_learner_registrations_panel`
- `qa_create_legacy_checkbox_score`
- `qa_create_legend_edge_cases`
- `qa_create_manual_render_scenario`
- `qa_create_minimum_learning_time_course`
- `qa_create_notification_scenarios`
- `qa_create_org_course_scope_scenario`
- `qa_create_outbound_email_rows`
- `qa_create_outline_render_scenario`
- `qa_create_password_toggle_learners`
- `qa_create_permissions_scenario`
- `qa_create_phone_question_scenario`
- `qa_create_profile_picture_id_rows_scenario`
- `qa_create_profile_picture_messaging_scenario`
- `qa_create_question_versions_scenario`
- `qa_create_recommend_outcome_scenario`
- `qa_create_referral_attribution_scenario`
- `qa_create_registration_rules_scenario`
- `qa_create_report_brand_organisations`
- `qa_create_revision_scenario`
- `qa_create_save_on_exit_form`
- `qa_create_second_application_form_course`
- `qa_create_served_paper_scenario`
- `qa_create_site_isolation_fixture`
- `qa_create_site_scoping_form`
- `qa_create_staff_administration_scenario`
- `qa_create_staff_table_render_scenario`
- `qa_create_superuser_without_organisations`
- `qa_create_timed_quiz_sittings`
- `qa_create_version_line_scenario`
- `qa_extend_start_here_section`
- `qa_repair_form_engine_content_types`

## Conclusions

1. **The manual uses 31 commands.** The flow seeds name 18. `qa_apply_persona_map` (named in `config.md` and `personas.md`) makes 19. The imports and `call_command` calls those 19 make add 12 more. The 31 total about 13,040 lines, 34% of the command code.
2. **Three more commands must stay because First-Class-LMS imports them.** They are `qa_create_dronex_demo`, `qa_create_organisations` and `qa_create_report_fixtures`, 1,401 lines. First-Class code imports them from `freedom_ls.qa_helpers`. Total kept: 34 commands, 14,437 lines.
3. **The other 94 commands (24,009 lines) are called by no kept command, no non-QA code, no script and no CI.**
   - 12 of the 94 are imported by other unused commands only.
   - 82 are referenced by nothing outside their own test, the QA data helper's memory, `spec_dd/3. done/` and the spec notes in `spec_dd/1. next/`.
   - The "nothing in non-QA code" count is exact. The split by memory or `3. done` per command is (inferred).
4. **About 10 of the 94 are general tools worth keeping for ad hoc QA (1,348 lines).** Nothing uses them except `qa_complete_form`, which two unused commands import. They are `qa_login_session`, `qa_reset_learner_progress`, `qa_toggle_cohort_learner`, `qa_complete_form`, `qa_clear_form_sittings`, `qa_reset_course_application`, `qa_create_bulk_learners`, `qa_create_large_cohort`, `qa_register_org_course` and `qa_course_deadline_config`. This is a judgment, not a measurement.
5. **Everything else, 84 commands and 22,661 lines, is deletable on the group-2 evidence.** Deleting it also frees:
   - about 2,700 lines of tests for those commands, in about 35 test files;
   - 36 memory files (1,251 lines) that document them;
   - 17 one-off scripts in the memory folder (1,587 lines).
6. **Hand-written ORM wrapped around factories is the main duplication.**
   - Factories are used. `UserFactory`, `CohortFactory`, `CourseFactory` and others appear in 91 command files (165 occurrences).
   - Each command still wraps them in its own get-or-reset helper. About 122 such helpers are defined per command: about 43 for users or learners, 35 for courses, 14 for cohorts and 10 for quiz builders (counted by eye from the `def` list).
7. **The demo content is already a second copy of the seeded courses.**
   - `demo_content/` holds 24 course dirs plus 3 non-course dirs. Roughly 10 demo courses repeat the topics of the 11 seeded courses (see section 5).
   - Seven price courses are one test's worth of content.
   - The demo tests that touch realism or wording are `test_demo_text.py` (and the `test_picture_titles.py` wording guard on one demo file).
8. **The realism rule exists but is missing from the files the common commands read.** The "realism is for the manual only" rule is in three places: `user-docs/resources/page_standard.md:263`, `fls-dev/resources/qa_data_helper.md:25` (main only) and `fls-dev/skills/learner-interface/SKILL.md:50-62` (demo content only). Nothing in `sdd` (spec, plan, do_qa, qa-data-helper, review) or in `CLAUDE.md` says it. The code itself pushes the other way:
   - `qa_helpers/tests/seed_identity.py` and 30 test files fail any seed whose names look like test data.
   - `test_demo_text.py` fails demo text that does not read as real.
9. **The QA data helper's own instructions breed commands.**
   - `sdd/agents/qa-data-helper.md` ends: "when a non-trivial request recurs, build a reusable command or script for it."
   - `do_qa_test_data.md` says the helper's files are always kept and committed ("never ask whether to keep or delete them").
   - Together these explain 128 commands and 17 saved scripts.

## 1. Commands the manual uses (31, about 13,036 lines)

Source: the manual worktree's `.claude/user-docs/flows.md` and `config.md` (checked), plus `from freedom_ls.qa_helpers.management.commands.X import` and `call_command` in `qa_helpers/management` (checked). `qa_data_helper.md` and `claude_plugins/fls-dev` name no other command.

Named by flows or config (19):

| Command | Lines |
|---|---|
| qa_create_seeded_courses | 32 |
| qa_create_fresh_course_learners | 149 |
| qa_create_direct_messaging_scenario | 614 |
| qa_create_course_content_preview | 709 |
| qa_create_question_access_scenario | 528 |
| qa_create_retire_walkthrough_scenario | 284 |
| qa_create_report_cohort | 908 |
| qa_create_quiz_declaration_scenario | 237 |
| qa_create_multiselect_quiz_scoring | 535 |
| qa_create_course_restart_scenario | 513 |
| qa_create_attempt_review_scenario | 929 |
| qa_create_mark_moderation_scenario | 351 |
| qa_create_extra_attempts_scenario | 405 |
| qa_create_disturbance_quizzes | 316 |
| qa_create_force_delete_users | 547 |
| qa_create_learner_administration_scenario | 372 |
| qa_create_audit_log_history | 216 |
| qa_create_deadlines_seed | 676 |
| qa_apply_persona_map | 115 |

Pulled in by imports or `call_command` (12):

| Command | Lines | Pulled in by |
|---|---|---|
| qa_create_report_course | 533 | seeded_courses, mark_moderation, disturbance |
| qa_create_dashboard_paging_fixtures | 713 | fresh_course_learners, quiz_declaration |
| qa_create_cohort_administration_scenario | 300 | direct_messaging, course_restart, learner_administration |
| qa_create_organisation_scenarios | 502 | most of the scenarios above |
| qa_create_single_org_educator | 209 | course_content_preview, force_delete_users |
| qa_create_retired_content_scenario | 287 | retire_walkthrough |
| qa_create_form_question_types | 293 | multiselect, disturbance |
| qa_set_item_completion | 342 | course_restart, quiz_declaration, learner_administration, deadlines_seed |
| qa_create_quiz_progression_block | 363 | mark_moderation |
| qa_seed_attempt_status | 561 | extra_attempts |
| qa_create_clean_applicant | 280 | force_delete_users |
| qa_create_standalone_form_sitting | 217 | force_delete_users |

Non-command code the 31 depend on: `seeded_courses.py` (1,827), `retirement.py` (200), `retirement_content.py` (415), `question_versions.py` (20), `your_brand.py` (39), `seed_names.py` (44), `seed_defaults.py` (64), `answers.py` (20).

## 2. Everything else

### 2a. Kept for First-Class-LMS (3 commands, 1,401 lines)

Checked: First-Class `apps/qa_helpers` imports these. First-Class's vendored FLS copy was ignored.

- `qa_create_dronex_demo` (678). First-Class imports it from `demo_courses.py`, `demo_courses_e_retire.py`, `qa_create_cohort_report_tour` and `qa_create_your_brand_world`.
- `qa_create_organisations` (131). Imported by `qa_create_dronex_demo`.
- `qa_create_report_fixtures` (592). Imported by `qa_create_dronex_demo`.

First-Class also imports 10 commands already in the manual 31:

- `report_cohort`
- `report_course`
- `attempt_review_scenario`
- `multiselect_quiz_scoring`
- `organisation_scenarios`
- `single_org_educator`
- `set_item_completion`
- `direct_messaging_scenario`
- `course_restart_scenario`
- `report_fixtures`, via `dronex_demo`

First-Class has its own `qa_manual_*` seeds (17 files) and `qa_create_your_brand_world`. It has not moved to `qa_create_seeded_courses`. A change that drops FLS commands has to leave these imports intact. (inferred: whether First-Class is meant to follow the manual worktree's approach.)

### 2b. Referenced by non-QA code, tests, scripts or CI (checked, manual worktree)

- Imports or `call_command` of a `qa_*` command outside `qa_helpers`: none.
- Two test files only mention `qa_complete_form` in comments: `form_engine/tests/test_queries.py:71` and `learner_progress/tests/test_factories.py:27`.
- One prose mention of `qa_reset_course_application`: `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md:312`.
- No match in `.github/`, `claude.sh`, `.claude/*/scripts`, `docs/` or `config/`.
- `config/settings_dev.py:77` installs `freedom_ls.qa_helpers`. `config/urls.py:96` mounts `qa/` (`toast_views.py`, 70 lines).

### 2c. Imported only by other unused commands (12)

- qa_create_dev_org_baseline (390)
- qa_create_browsable_course (277)
- qa_create_hr_attributes_scenario (246)
- qa_create_registration_rules_scenario (387)
- qa_create_application_review_accounts (254)
- qa_create_profile_picture_messaging_scenario (208)
- qa_create_staff_administration_scenario (301)
- qa_create_question_versions_scenario (477)
- qa_create_deadline_outline_scenario (496)
- qa_create_outline_render_scenario (326)
- qa_login_session (46), called by password_toggle_learners
- qa_complete_form (140), imported by form_attempt_history and timed_quiz_sittings

These 12 go with their importers.

### 2d. Referenced only by memory, `3. done`, spec notes or nothing (82)

Spec notes in `spec_dd/1. next/` that name an unused command are research text, not callers:

- `qa_extend_start_here_section`
- `qa_reset_learner_progress`
- `qa_create_application_review_accounts`
- `deadlines/research_current_deadlines.md:78` names commands that no longer exist: `qa_create_soft_deadline`, `qa_create_learner_deadlines`, `qa_create_half_nulled_deadlines`, `qa_create_deadline_overrides`.

`spec_dd/3. done/` mentions `qa_*` names 1,434 times in 460 files. Per-command split was not checked (inferred).

The memory folder documents one command that no longer exists: `qa_create_registration_completion_scenario`.

### 2e. All 94 unused commands by theme (lines)

Tools for ad hoc QA (10, 1,348):

- qa_login_session 46
- qa_reset_learner_progress 167
- qa_toggle_cohort_learner 137
- qa_complete_form 140
- qa_clear_form_sittings 222
- qa_reset_course_application 217
- qa_create_bulk_learners 111
- qa_create_large_cohort 115
- qa_register_org_course 108
- qa_course_deadline_config 85

Educator polish seeds (5, 1,475):

- educator_interface_seed 187
- educator_looks_good_seed 283
- educator_page_polish_scenario 407
- educator_polish_scenario 234
- educator_small_polish_scenario 364

Login-ready learner one-offs (10, 1,839):

- course_player_learner 272
- password_reset_learner 91
- password_toggle_learners 101
- rich_dashboard_learner 335
- incomplete_registration_learner 161
- ended_access_learner 251
- header_bar_users 236
- account_page_users 135
- export_edge_users 142
- erase_users 115

Form and quiz fixtures (16, 5,480):

- checkbox_scoring_quiz 266
- legacy_checkbox_score 612
- form_attempt_history 331
- form_count_edge_cases 259
- form_course_scenario 192
- form_first_course 227
- free_text_survey 287
- branching_survey 285
- save_on_exit_form 225
- legend_edge_cases 304
- phone_question_scenario 277
- timed_quiz_sittings 232
- version_line_scenario 349
- question_versions_scenario 477
- served_paper_scenario 661
- revision_scenario 496

Course-shape and catalogue fixtures (12, 2,716):

- course_access_types 145
- course_detail_variants 287
- course_price_scenarios 211
- course_visibility 296
- course_structure_variants 258
- formula_title_course 106
- outline_render_scenario 326
- browsable_course 277
- minimum_learning_time_course 171
- catchall_courses 114
- coming_soon_sections 369
- extend_start_here_section 156

Table-paging fillers (4, 739):

- course_cohort_registrations 292
- direct_course_registrations 196
- learner_registrations_panel 152
- audit_log_paging 99

Deadlines extras (2, 705):

- deadlines_seed_extras 209
- deadline_outline_scenario 496

Audit (1, 522):

- audit_log_subjects_scenario 522

Applications (6, 1,848):

- application_docs_scenario 396
- application_review_accounts 254
- application_review_states 408
- bulk_applications 219
- second_application_form_course 236
- dashboard_applications_panel 335

Organisation, staff, site and render one-offs (27, 7,274):

- dev_org_baseline 390
- org_course_scope_scenario 145
- permissions_scenario 306
- staff_administration_scenario 301
- staff_table_render_scenario 133
- bulk_operations_scenario 464
- hr_attributes_scenario 246
- registration_rules_scenario 387
- recommend_outcome_scenario 373
- notification_scenarios 362
- referral_attribution_scenario 209
- site_isolation_fixture 272
- site_scoping_form 400
- superuser_without_organisations 72
- report_brand_organisations 170
- error_pages_seed 215
- ga_setup_seed 301
- profile_picture_id_rows_scenario 213
- profile_picture_messaging_scenario 208
- dialogs_without_js_scenario 313
- empty_learner_cohort 66
- outbound_email_rows 202
- admin_render_seed 344
- admin_constraint_fixtures 176
- manual_render_scenario 389
- deactivated_self_registration_scenario 240
- admonition_scenarios 377

One-off DB repair (1, 63): `qa_repair_form_engine_content_types`. It repoints GenericFKs a past app move left dangling.

Check: 10 + 5 + 10 + 16 + 12 + 4 + 2 + 1 + 6 + 27 + 1 = 94. 1,348 + 1,475 + 1,839 + 5,480 + 2,716 + 739 + 705 + 522 + 1,848 + 7,274 + 63 = 24,009.

Main-only: `qa_create_audit_log_coverage_seed` (451). It is unused by the manual flows (inferred, not in the manual worktree).

Tests of the unused commands: about 2,700 lines in about 35 files (checked by listing; sum is approximate). Examples: `test_qa_create_deadlines_seed_extras`, `test_qa_create_outline_render_scenario`, `test_qa_create_timed_quiz_sittings`, `test_qa_create_dialogs_without_js_scenario`. Tests of tools in the 10 above (`reset_course_application` 133, `toggle_cohort_learner` 67, `course_deadline_config` 45) are included in that sum.

The `seed_conventions` test scans every file in the commands directory (`COMMANDS_DIR.glob("*.py")`), so it needs no edit when commands go.

## 3. General-purpose tools worth keeping

- Reset: `qa_reset_learner_progress` (167), `qa_reset_course_application` (217), `qa_clear_form_sittings` (222).
- Toggle: `qa_toggle_cohort_learner` (137).
- Login: `qa_login_session` (46, prints a session cookie). `qa_create_fresh_course_learners` (149, already kept) makes a login-ready learner registered on a course.
- Complete an item: `qa_set_item_completion` (342, already kept) and `qa_complete_form` (140).
- Bulk learners: `qa_create_bulk_learners` (111, past the bulk-run threshold), `qa_create_large_cohort` (115).
- Register: `qa_register_org_course` (108).
- Deadline config: `qa_course_deadline_config` (85).

Overlaps worth cutting rather than keeping:

- **Four overlapping commands make N learners or registrations to push a table past its page size.** `bulk_learners`, `large_cohort`, `course_cohort_registrations` (292) and `direct_course_registrations` (196). The last two are the unused ones. Keep `bulk_learners` and `large_cohort`. (inferred: their option sets cover the paging cases.)
- **Five educator polish seeds** (1,475 lines) all build the same org, cohorts and learners on top of `organisation_scenarios`, `report_cohort` and `report_course`.
- **Report fixtures.** `report_cohort` and `report_course` (kept) are building blocks. `report_fixtures`, `dronex_demo` and `report_brand_organisations` sit on them. Only `report_fixtures` and `dronex_demo` are needed (by First-Class).
- **Ten one-off "login-ready learner" commands** repeat what `fresh_course_learners` does.
- **Dashboard paging:** `catchall_courses`, `coming_soon_sections` and `extend_start_here_section` all import `dashboard_paging_fixtures` or duplicate it.

## 4. Duplicate building of users, learners, cohorts, courses and quizzes

Factories are used. Hand-written get-or-reset wrappers around them are repeated per command.

- **User** `_ensure_user` / `_get_or_create_user` / `_get_or_create_learner`. About 43 definitions across the commands. Four to compare:
  - `qa_create_organisation_scenarios.py:229`
  - `qa_create_permissions_scenario.py:85`
  - `qa_create_force_delete_users.py:166`
  - `qa_create_export_edge_users.py:45`
  - Each one looks up by email, calls `UserFactory(...)` when missing, and otherwise sets `first_name`, `last_name`, `is_active`, `is_staff`, `is_superuser` and `set_password` by hand. Only the password and the verified-email step differ.
  - `permissions_scenario` imports four helpers from `organisation_scenarios` but redefines `_ensure_user` anyway.
- **Course** `_get_or_create_course` / `_ensure_course` / `_build_course`. About 35 definitions. Examples: `qa_create_report_course.py` (kept, 533 lines), `qa_create_legacy_checkbox_score.py`, `qa_create_form_first_course.py`.
- **Cohort** `_ensure_cohort` / `_get_or_create_cohort`. About 14 definitions. Examples: `qa_create_cohort_administration_scenario.py`, `qa_create_organisation_scenarios.py`, `qa_create_served_paper_scenario.py`.
- **Quiz** `_build_quiz` / `_create_quiz` / `_seed_quiz`. About 10 definitions. Examples: `qa_create_checkbox_scoring_quiz.py`, `qa_create_disturbance_quizzes.py`, `qa_create_quiz_progression_block.py`, `qa_seed_attempt_status.py` (`create_quiz`).
- **Shared already:** `_pin_current_site` and `_site_context` from `organisation_scenarios`, `_get_site` from `report_course`, and `seed_defaults.py`. About 25 commands reach into `organisation_scenarios` for these.
- The app `factories.py` files (`UserFactory`, `CohortFactory`, `LearnerFactory`, `CourseFactory`, `FormFactory`) are the ones imported (checked by name in 91 files). The 122-helper count comes from a `def` grep of names containing user, learner, cohort, course or quiz (counted by eye).

## 5. `demo_content/` and `freedom_ls/dev_tools/`

`demo_content/` holds 24 course dirs (each with `course.md`), plus three non-course dirs: `functionality_demo_application_form` (4 form pages), `functionality_demo_articles` (4 articles) and `functionality_demo_revision_bank` (1 bank form). It also holds `course_categories.yaml` and a README.

What each demonstrates (24 courses):

| Course | Demonstrates |
|---|---|
| application_gated | application form flow |
| content_widgets | every content widget |
| standard_markdown | standard markdown rendering |
| course_parts | parts / chapters |
| course_parts_placement | per-placement due dates on a shared part |
| end_with_quiz | course ending with a quiz |
| end_with_topic | course ending with a topic |
| reference_material | reference parts |
| minimum_learning_time | minimum learning time |
| presence_rule | presence / inactivity rule |
| question_pools | question pools |
| quiz_time_limit | quiz time limit |
| quiz_declaration | quiz declaration |
| shuffled_quiz | shuffled quiz |
| organisation_course_harbour | organisation course (Harbour College) |
| organisation_course_northwind | organisation course, shared (Northwind) |
| organisation_course_northwind_unshared | organisation course, unshared (Northwind) |
| price_fixed | fixed price |
| price_from | "from" price |
| price_range | price range |
| price_on_request | price on request |
| price_sale_ending | sale ending |
| price_sale_expired | sale expired |
| price_zero_decimal | zero-decimal currency |

Overlaps:

- **7 price courses** show one tiny variant each. One test (`test_prices.py`, 26 lines) covers them all. One course or a single `course.md` with an override list could carry the same cases (inferred).
- **3 organisation courses** (two titled "Workplace Safety Essentials") differ in organisation and sharing.
- **Demo vs seeded courses.** Demo and seeded versions of the same feature exist for these topics:
  - warehouse induction and parts
  - receiving goods
  - delivery schedules and ending with a quiz
  - safety programme and application gated
  - minimum learning time (safe lifting)
  - assessment integrity and quiz declaration
  - stock counting and shuffled quiz
  - loading dock and presence rule
  - hazardous goods and quiz time limit
  - forklift refresher and reference material
- `seeded_courses.py` builds 11 courses: warehouse-induction, receiving-goods, delivery-schedules, safety-programme, forklift-operator-refresher, safe-lifting-at-work, assessment-integrity, stock-counting, shipping-documents, hazardous-goods-handling, loading-dock-safety. The manual flows also name `timed-quiz-practice` (built by `qa_create_disturbance_quizzes`) and `complaint-handling-essentials` (built by `qa_create_multiselect_quiz_scoring`).

`freedom_ls/dev_tools/` (1,196 lines in 15 files):

- `create_demo_data.py` (234) makes 5 demo sites (Demo, DemoDev with 50 learners, Bloom, Prelude, Wrend), cohorts and accounts.
- `demo_organisations.py` (56) and `organisation_logos.py` (32).
- `danger_clear_all_course_progress.py` (86) and `danger_content_delete.py` (145).
- `guard.py` (21) and `config.py`.
- Tests (7 files, 600 lines).

Tests under `freedom_ls/*/tests/demo_content/` (23 files in `content_engine`, 7 in `learner_interface`, 2 in `blog`):

- **Realism and wording:**
  - `content_engine/tests/demo_content/test_demo_text.py` (49 lines) has three parametrised tests over every demo text file. `test_course_title_is_not_a_functionality_demo_title`, `test_file_has_no_placeholder_text` (no "blah" or "content title"), and `test_form_page_has_no_option_with_the_text_correct`. Its docstring: "The demo courses read as real courses: no placeholder text and no tester titles." This contradicts `learner-interface/SKILL.md:55-57` ("Its title and text stay as they are ... exempt from the realistic-data rules").
  - `test_picture_titles.py` (55 lines) is a regression guard against a doubled "Figure N: Figure N:" caption in `functionality_demo_content_widgets/2. media/content.md`. It guards a real rendering bug, but through one demo file's wording. A widget test with its own markdown would cover it without the demo file.
- Check load or feature behaviour, not wording: all the others (for example `test_content_save_command.py`, `test_uuids.py`, `test_course_slugs.py`, `test_prices.py`, `test_quiz_*`, `test_shuffled_quiz.py`, `test_question_pools.py`, `test_organisation_courses.py`).
  - `blog/.../test_articles.py` and `content_engine/.../test_articles.py` pin specific demo article names. `test_the_getting_started_article_has_the_drone_flight_image` and `test_the_mixed_grid_article_shows_a_linked_article_card_title` couple to demo text. (inferred: borderline, not realism.)

## 6. Where instructions raise demo or QA realism

Rule present ("realism is for the manual only"):

- `/home/sheena/workspace/control_plane_plugins/plugins/user-docs/resources/page_standard.md:263-268`: "**Realism is for the manual only.** The rules below bind the data a manual capture shows ... QA data, dev data and demo course content may be made up and unrealistic. Their realism is never a bug, an idea or a question for the owner." Also line 266: "**Seeded courses only.** A capture shows only courses the flow seeds build."
- `claude_plugins/fls-dev/resources/qa_data_helper.md:25` (main; the manual worktree's copy lacks this sentence): "These rules exist because user-manual flows reuse the seeds; only data a manual capture shows must be realistic. Other QA data, dev data and demo course content may be made up, and their realism is never a bug, an idea or a question for the owner."
- `claude_plugins/fls-dev/skills/learner-interface/SKILL.md:50-62`: "Demo content is exempt from the realistic-data rules that bind seeds and the user manual." Its description limits it to learner-interface work, and QA judging a demo course.

Lines that push the other way, no "manual only" qualifier:

- `claude_plugins/fls-dev/resources/qa_data_helper.md:23-29`, which the QA data helper reads before every run. In the manual worktree's version:
  - "The seeds name nothing 'QA': no `QA ...` organisation, cohort or person, and no `@qa.test`, `qa_*` or `qa-*` email."
  - "People: emails are `first.last@yourbrand.test` with a realistic name."
  - "Cohorts read like real ones."
  - "Courses, quizzes, questions and options: titles read like real training content ... never the scenario under test."
  - Main softens this with the line-25 sentence above, but the lines below it still apply to every seed.
- `freedom_ls/qa_helpers/tests/seed_identity.py`: "Check that the people, cohorts and organisations a seed creates read as real ones", with `TEST_DATA_PATTERN = re.compile(r"QA|qa\.test|qa_|qa-")`. It is used by 30 test files (100 occurrences), including 25 per-command tests, `test_seed_identity.py` and `test_seeded_courses.py` (13). It is a hard test failure for any QA seed, not only the manual's.
- `freedom_ls/content_engine/tests/demo_content/test_demo_text.py`: "The demo courses read as real courses." This is a test failure for demo text.
- `claude_plugins/fls-dev/commands/update_product_docs.md:174` says "Use the **DemoDev** site and demo content for seed data." This contradicts page_standard "Seeded courses only".
- `/home/sheena/workspace/control_plane_plugins/plugins/user-docs/resources/flow_map.md:34`: "Email and display name are realistic" (correct, manual-only).

Which commonly run command or agent file lacks the rule (checked: no match for "realis", "demo", "fake data" or "real data" in these):

- `sdd/agents/qa-data-helper.md`. Its own file and `do_qa_test_data.md` have nothing on realism. It reads the project guide, which in the manual worktree demands realism for all seeds. It also says "when a non-trivial request recurs, build a reusable command or script".
- `sdd/commands/spec_from_idea.md`, `plan_from_spec.md`, `implement_plan.md`, `do_qa.md`, `qa_fix.md`, `spec_review.md`, `review_pr.md`, `roadmap.md` and `capture_feedback.md`.
- `sdd/agents/sdd-worker.md`, `qa-bugfixer.md` and `sdd-mechanic.md`.
- `/home/sheena/workspace/lms/freedom-ls-worktrees/main/CLAUDE.md` (its only demo line is `demo_content/ — Course content demonstrating all course functionality`).
- The `ds-code-reviewer` agent and the `ds` plugin. (inferred: no search of `ds` agent files beyond the plugin-wide "demo" grep, which matched only `user-docs`.)

`.claude/agent-memory/` bodies were excluded from the search, as asked. The `domain_vocabulary.md` file in `sdd/resources/` mentions none of this.

## 7. QA data helper memory (117 files, 7,115 lines)

Counted by file name (checked). A file counts as documenting a command when its name carries `_command` or `_scenario`, or when it is `reference_report_fixture_commands.md`:

| Group | Files | Lines |
|---|---|---|
| Documents one specific command | 49 | 1,979 |
| ...of which kept (manual 31 or First-Class 3) | 13 | 728 |
| ...of which unused (group 2) | 36 | 1,251 |
| One-off `qa_*_script.py` files | 17 | 1,587 |
| `MEMORY.md` index | 1 | 521 |
| Other topic notes | 50 | 3,028 |

- 1,251 lines (17.6%) document unused commands. With the one-off scripts (also unused, not commands): 2,838 lines (40%).
- The `MEMORY.md` index (521 lines) lists most of these files. The index lines for the 36 unused-command files were not counted (inferred: about 36 of its lines).
- One file documents a command already deleted: `reference_registration_completion_scenario_command.md` (55 lines).
- Several "topic notes" are about unused tools or unused-command residue: `reference_clearing_form_sittings_around_an_application.md` (257, tool `qa_clear_form_sittings`), `reference_withdrawing_a_course_application.md` (108, tool `qa_reset_course_application`), `reference_dashboard_paging_fixture_teardown.md` (81, kept). The split of the 50 "other" files was not examined.
- Main's `.claude/agent-memory/sdd-qa-data-helper/` is the folder counted. The manual worktree has a copy; the sizes were not compared.
- First-Class's agent memory also names stale commands that no longer exist in FLS (`qa_create_soft_deadline`, `qa_create_cohort_progress`, `qa_set_local_site_port`, and others). First-Class code does not use them.

status: ok
