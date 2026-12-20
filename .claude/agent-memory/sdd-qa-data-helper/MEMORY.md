# Memory Index
- [reference_switcher_initials_qa_setup.md](reference_switcher_initials_qa_setup.md) — switcher initials QA: Northside/Acme Corp Ltd/123/Logo Org orgs + solo.educator@ org_admin on "123" only; educator iface needs no is_staff
- [reference_audit_log_coverage_seed_command.md](reference_audit_log_coverage_seed_command.md) — qa_create_audit_log_coverage_seed: your-brand/northwind cohorts of 3, ready reports via request_cohort_report (outside atomic), farah.ali org_admin only, job titles, webhook endpoint; idempotent ; --history adds 32 back-dated renames (factory created_at) for paging/History-starts QA
- [reference_educator_deadlines_scenario_command.md](reference_educator_deadlines_scenario_command.md) — qa_create_educator_deadlines_scenario: deadlines-6 educator QA seed; learner-courses/<record pk> URL; mark_moderator = no-deadline staff
- [reference_deactivated_self_registration_scenario_command.md](reference_deactivated_self_registration_scenario_command.md) — qa_create_deactivated_self_registration_scenario: P=functionality-demo-reference-material, QA Org A/B, qa.twoorg deactivated-in-A/active-in-B, qa-twoorg-course-s/t/u; create-only, prints STRAY
- [reference_staff_table_render_scenario_command.md](reference_staff_table_render_scenario_command.md) — qa_create_staff_table_render_scenario: QA Staff Org (qa-staff-org), demodev org_admin, multi/four/whole/bartholomew/inactive @qa.test; empty DB needs create_demo_data --yes first
- [reference_db_main_demodev_renamed_first_class.md](reference_db_main_demodev_renamed_first_class.md) — db_main shared with First Class LMS: old DemoDev pk 3 renamed "First Class"; new DemoDev pk 7 (127.0.0.1:8004) from uuid-remapped content; demodev@ stuck on site 3 so cannot log in on DemoDev
- [reference_ended_access_learner_command.md](reference_ended_access_learner_command.md) — qa_create_ended_access_learner: access ended + after_access_ended=nothing -> outline hidden at /courses/qa-ended-access-course/1/complete; full empty-DB shell-QA baseline recipe; qa.aaron as deactivate target

- [reference_admonition_scenarios_command.md](reference_admonition_scenarios_command.md) — qa_create_admonition_scenarios: paused/ended/quiz demodev registrations, qa-solo-org sole admin, delete cascade/blocked cohorts, refused-move race; where each callout's context comes from
- [reference_formula_title_course_command.md](reference_formula_title_course_command.md) — qa_create_formula_title_course: free published course titled =HYPERLINK(...) (slug qa-formula-course) for CSV-injection export checks
- [reference_course_content_preview_command.md](reference_course_content_preview_command.md) — qa_create_course_content_preview: educator content-preview seed; delete-and-recreate (pks change per run); Course has organisations m2m; c-content-link 500s (Topic.preview_url)
- [reference_verified_learner_setup.md](reference_verified_learner_setup.md) — Three records needed for a login-ready QA learner (User, verified EmailAddress, UserCourseRegistration); "right password but lands on Verify Your Email Address" = missing/unverified EmailAddress; use update_or_create
- [reference_completing_a_course.md](reference_completing_a_course.md) — How to mark a course Completed for a user; the save-hook and missing-site gotchas to avoid
- [reference_course_player_learner_command.md](reference_course_player_learner_command.md) — qa_create_course_player_learner command: login-ready learner for the 3 course-player redirect/resume cases
- [reference_sequential_item_unlock.md](reference_sequential_item_unlock.md) — Player items unlock sequentially; complete items 1..N-1 to make item N reachable (image/lightbox + form/quiz QA)
- [reference_demo_content_loader.md](reference_demo_content_loader.md) — Use `content_save <dir> <site>` to (re)load demo course content after markdown edits; idempotent via frontmatter UUID; always load the whole `demo_content` tree: one course dir fails validation and would retire every other course
- [reference_form_question_types_command.md](reference_form_question_types_command.md) — qa_create_form_question_types command: QUIZ form with all 4 question types on a dedicated course for demodev@email.com
- [reference_rich_dashboard_learner_command.md](reference_rich_dashboard_learner_command.md) — qa_create_rich_dashboard_learner: demodev_s1 with all 3 dashboard sections + real scored/passing quiz attempt + completed course
- [reference_password_reset_learner_command.md](reference_password_reset_learner_command.md) — qa_create_password_reset_learner command; demodev_s1@email.com is a SHARED fixture (also enrolled by course-player command)
- [reference_course_access_types_command.md](reference_course_access_types_command.md) — qa_create_course_access_types: free + application_gated courses + unenrolled verified learner; children() memoization gotcha; DemoDev domain is 127.0.0.1:8000
- [reference_application_docs_scenario_command.md](reference_application_docs_scenario_command.md) — qa_create_application_docs_scenario: premium gated course + learner w/ in-flight CourseApplication + in-progress free course (demodev_applicant); TopicProgress.complete_time gotcha
- [reference_additional_registration_form_qa.md](reference_additional_registration_form_qa.md) — Require post-verification "Complete registration" form (Workflow 7): only test-fixture forms exist; SiteSignupPolicy row overrides terms setting; demodev@ is superuser (gate exempt)
- [reference_course_visibility_command.md](reference_course_visibility_command.md) — qa_create_course_visibility: learner+educator + 4 courses (published-free/coming_soon/hidden/hidden-registered) for Coming Soon & Hidden Courses QA; educator interface gated only by @login_required
- [reference_course_detail_variants_command.md](reference_course_detail_variants_command.md) — qa_create_course_detail_variants: TOC-in-development (with/without assessment) + hidden courses + free-course 3-lesson top-up for the override course-access/details-page QA
- [reference_registration_completion_scenario_command.md](reference_registration_completion_scenario_command.md) — qa_create_registration_completion_scenario: free+gated courses + complete learner + SiteSignupPolicy w/ DB-backed QAProfileCompletionForm (gates new signups, seeded learner stays complete)
- [reference_webhook_qa_setup.md](reference_webhook_qa_setup.md) — Webhooks browser QA: reuse access-types free/gated courses + fresh unenrolled webhook_qa_learner for course.registered / apply flows
- [reference_organisation_scenarios_command.md](reference_organisation_scenarios_command.md) — qa_create_organisation_scenarios: 3 orgs + 4 cohorts + 7 personas for Organisations QA; assign_object_role needs a thread-local site + SITE_ID in a command; unregistered learners can never reach the player, so the player's "no organisation / no logo chip" branch is unreachable in the browser (QA §7.6)
- [reference_multiselect_quiz_scoring_command.md](reference_multiselect_quiz_scoring_command.md) — qa_create_multiselect_quiz_scoring: dedicated learner + checkbox quiz (pass%=50) + NULL-pass-% quiz; `checkboxes` not `checkbox`; force_login/axes + start_form gotchas
- [reference_report_fixture_commands.md](reference_report_fixture_commands.md) — qa_create_report_fixtures/_course/_cohort: the eleven-fixture cohort-progress-report QA matrix (incl. blank-answer-cohort for "Not answered"), scored attempts, at-risk flag mix, and the auto-timestamp / CourseProgress-site gotchas
- [reference_quiz_progression_block_command.md](reference_quiz_progression_block_command.md) — qa_create_quiz_progression_block: 3-item course (topic/checkbox-quiz@80%/topic) proving a FAILED quiz blocks the next item; URL-level unlock is NOT enforced
- [reference_free_text_survey_command.md](reference_free_text_survey_command.md) — qa_create_free_text_survey: non-scored CATEGORY_VALUE_SUM questionnaire of short_text/long_text; only 2 strategies exist, so CATEGORY_VALUE_SUM is "the survey one"
- [reference_legacy_checkbox_score_command.md](reference_legacy_checkbox_score_command.md) — qa_create_legacy_checkbox_score: how to craft a pre-fix checkbox attempt whose stored score disagrees with exact-match rescoring (complete() then queryset.update(scores=...)), in a report-ready cohort
- [reference_checkbox_scoring_quiz_and_reset.md](reference_checkbox_scoring_quiz_and_reset.md) — qa_create_checkbox_scoring_quiz (clean option-backed quiz, OPTIONAL checkbox q so "tick nothing" is submittable) + qa_reset_learner_progress; retake = GET start_form; unanswered != incorrect
- [reference_qa_command_site_arg_styles.md](reference_qa_command_site_arg_styles.md) — Which qa_ commands take SITE_NAME positionally vs --site-name, plus the required-option / cohort-membership prerequisites that make them exit 2
- [reference_demodev_s1_fixture_collisions.md](reference_demodev_s1_fixture_collisions.md) — demodev_s1@email.com is shared by 4 commands that overwrite each other; run order and how to repair
- [reference_second_site_form_engine_fixture.md](reference_second_site_form_engine_fixture.md) — qa_create_site_scoping_form: form_engine + learner_progress tree on a 2nd Site (default Demo) for admin site-scoping QA; explicit site= on every factory call, Learner site comes from its Organisation, _base_manager lookups, FORCE_SITE_NAME=DemoDev pins every request
- [reference_form_engine_branch_qa_baseline.md](reference_form_engine_branch_qa_baseline.md) — The whole-DB "documented starting state" recipe for the form_engine-extraction QA pass; reset-then-recalculate ordering; CourseProgress.course (not .collection)
- [reference_proving_allauth_login_works.md](reference_proving_allauth_login_works.md) — Proving a QA user can log in: force_login/check_password are false positives; rolled-back real login POST + verified=False negative control (locmem email backend)
- [reference_report_brand_organisations_command.md](reference_report_brand_organisations_command.md) — qa_create_report_brand_organisations: the 6 extra orgs for report cover/footer branding QA; empty-slug trap for a punctuation-only name; how to attach a deliberately-invalid logo
- [reference_form_engine_app_move_db_repair.md](reference_form_engine_app_move_db_repair.md) — carrying form data across the content_engine -> form_engine app move on a populated dev DB, and the dangling ContentType that breaks every course with a quiz
- [reference_report_org_branding_qa_setup.md](reference_report_org_branding_qa_setup.md) — Per-organisation report-branding seed: the org-slug drift (Northside is `northside-2`), Cohort has no slug field, the flat non-grouped report dropdown, and the legacy learners that inflate fixture cohorts to 18
- [reference_qa_complete_form_now_recalculates.md](reference_qa_complete_form_now_recalculates.md) — qa_complete_form DOES fire a recalculation now (complete() sends form_attempt_completed); a 0-score failed quiz still moves no percentage, so use CourseProgress.last_accessed_time to detect the write
- [reference_org_course_registration.md](reference_org_course_registration.md) — Course has NO organisation FK (nor uuid); the learner's registration carries the org; qa_register_org_course; the co-branding TOC header lives in the PLAYER sidebar only
- [reference_background_tasks_dev.md](reference_background_tasks_dev.md) — Dev needs NO db_worker: TASKS is pinned to ImmediateBackend, so report PDFs render inline
- [reference_legacy_report_prefix_staging.md](reference_legacy_report_prefix_staging.md) — Staging a pre-rename `reports/`-prefix GeneratedReport row; in dev ALL storage aliases share MEDIA_ROOT, so only the key prefix separates them
- [reference_storage_qa_dataset.md](reference_storage_qa_dataset.md) — The whole prod_bucket_setup storage-QA dataset in one recipe; --num-flagged undercounts on a quiz-less course; generate_cohort_report() repairs a row in place
- [reference_dual_grant_course_progress_fixture.md](reference_dual_grant_course_progress_fixture.md) — Two grants (cohort + individual) on one course for grant fall-through QA; SiteAwareFactory needs explicit site= outside a request; cohort registration fans out to the WHOLE cohort
- [reference_seeding_form_attempts_around_the_site_bug.md](reference_seeding_form_attempts_around_the_site_bug.md) — `form_progress__site=site` workaround for the CourseFormAttemptFactory NULL-site bug; how to build a real answered/scored cohort-granted sitting; recalculate surfaces unrelated denominator drift
- [reference_organisation_educator_access.md](reference_organisation_educator_access.md) — Getting a persona into the organisation-scoped educator interface: the two independent access paths, why a missing ObjectRoleAssignment does NOT prove a blocked step, and where cohort reports live
- [reference_admin_constraint_fixtures_command.md](reference_admin_constraint_fixtures_command.md) — qa_create_admin_constraint_fixtures: webhook endpoint/secret + CourseInterest for uniqueness-constraint admin QA; WebhookSecret names forbid hyphens
- [reference_qa_run_residue_cleanup.md](reference_qa_run_residue_cleanup.md) — Tearing down a manual QA run's residue (signup user + LegalConsent x2 + EmailAddress, CourseInterest, a self-service enrolment); Collector.fast_deletes hides half the cascade; CourseProgress PROTECTs LearnerCourseRegistration; also secondary EmailAddress rows on a KEPT user (no cascade, EmailConfirmation always 0); the security-guard hook fails with an EMPTY error and matches its denylist anywhere in the command
- [reference_revision_scenario_reset.md](reference_revision_scenario_reset.md) — Resetting the qa_create_revision_scenario learners: delete RevisionSchedule/Review, strip `revision_session:*` keys from db sessions, re-seed; expected 7 schedules / 4 due / 54 bank / 47 unscheduled; "nothing due" variant via qa_revision_nothing_due_script.py
- [reference_form_first_course_command.md](reference_form_first_course_command.md) — qa_create_form_first_course: course whose item 1 is a Form (no-Previous-button branch of the form start page); FormProgress has a direct `user` FK; last_accessed_item is a plain FK; sequential unlock IS enforced by URL now
- [reference_shell_savepoint_does_not_roll_back.md](reference_shell_savepoint_does_not_roll_back.md) — `transaction.savepoint()` is a NO-OP in `manage.py shell` (autocommit): the "rolled-back probe" pattern silently COMMITS; use `transaction.atomic()` + raise, and re-read the field to prove the restore
- [reference_standalone_form_sitting.md](reference_standalone_form_sitting.md) — qa_create_standalone_form_sitting: the dev DB's only FormProgress with NO CourseFormAttempt, so FormProgressAdmin's "In course" dash (= "sat standalone") is browser-reachable
- [reference_legend_edge_cases_command.md](reference_legend_edge_cases_command.md) — qa_create_legend_edge_cases: one-form course stressing the question <legend> (wrapping asterisk, inline markdown, 2-paragraph question, optional-no-asterisk); render the `#form-question` partial via render_to_string to check markup WITHOUT starting a FormProgress
- [reference_form_count_edge_cases_command.md](reference_form_count_edge_cases_command.md) — qa_create_form_count_edge_cases: the 1-question/1-page and 0-question/0-page forms that make the start page's pluralised fact pills reachable; a Form with ZERO FormPages is legal; ALLOWED_HOSTS trap for rolled-back Client() probes
- [reference_form_attempt_history_command.md](reference_form_attempt_history_command.md) — qa_create_form_attempt_history: N genuinely scored completed sittings on consecutive days for the start page's Previous-attempts list + its 5-row slice; the latest attempt alone decides the placement, so ending on a FAIL leaves the progression-block fixture intact
- [reference_dashboard_paging_fixture_teardown.md](reference_dashboard_paging_fixture_teardown.md) — Tearing down the whole qa_create_dashboard_paging_fixtures seed; delete order forced by 3 PROTECTs (Course.delete() takes its ContentCollectionItems but NOT the child Topics); CourseCategory has `title` not `name`
- [reference_dashboard_catchall_courses_command.md](reference_dashboard_catchall_courses_command.md) — qa_create_catchall_courses: 2 uncategorised courses so the dashboard catch-all "Available courses" section pages; the catch-all also holds hidden-category and coming_soon courses, and its size is per-persona
- [reference_three_page_dashboard_section.md](reference_three_page_dashboard_section.md) — qa_extend_start_here_section: TWO pages cannot exercise courseSectionPagination's primary focus branch, you need a middle page (3 pages); why the new letters must not join PAGINATION_LETTERS; data-direction="previous" and live arrows have NO aria-disabled attribute
- [reference_application_review_permission_accounts.md](reference_application_review_permission_accounts.md) — qa_create_application_review_accounts: applicant/bystander/reviewer trio; app label is `freedom_ls_form_engine`; SuperuserOnlyAdmin makes the 3 view_ perms 403 while /admin/ still renders 200
- [reference_clearing_form_sittings_around_an_application.md](reference_clearing_form_sittings_around_an_application.md) — Clearing a persona's stale FormProgress so every start screen reads "Start Form" without tripping CourseApplication's RESTRICT; qa_reset_learner_progress is now unsafe for applicant personas; the self-registration shape for free courses
- [reference_withdrawing_a_course_application.md](reference_withdrawing_a_course_application.md) — qa_reset_course_application: withdraw a CourseApplication + the FormProgress it named, in the RESTRICT-forced order (recurs on EVERY re-walk); the command gets re-written per worktree so CHECK IT EXISTS first; a Collector preview trips the RESTRICT itself; djclick needs CLI-style args via call_command; FormQuestion is form_page/type/question
- [reference_application_forms_qa_baseline.md](reference_application_forms_qa_baseline.md) — The whole-run simple-application-forms QA setup: content_save on the PARENT demo_content dir, qa_create_application_review_accounts (covers the whole teardown), qa_create_application_docs_scenario (positional site arg), + the 3-course enrolment; the two easily-confused gated courses; a re-run normally deletes nothing
- [reference_browsable_course_command.md](reference_browsable_course_command.md) — qa_create_browsable_course: the factory-built 1-course/1-part/3-topic fixture for a dev DB with ZERO Courses; registers an EXISTING user; CoursePart is dropped from viewable_items(); sequential unlock 302s items 2-3 until item 1 is marked complete
- [reference_coming_soon_section_fixtures.md](reference_coming_soon_section_fixtures.md) — qa_create_coming_soon_sections: the MIX/UNCAT/HIDDEN/ONLY coming-soon dashboard seeds; a coming_soon course with no/hidden category renders ONLY in Coming soon (never the catch-all); the "Free" chip is anonymous-only; demo category slugs are `*-demo`

- [reference_clean_applicant_command.md](reference_clean_applicant_command.md) — qa_create_clean_applicant: one verified learner with zero applications/sittings and optional registrations (the A/B applicant pair); "no sitting" != "reachable" — sequential unlock still blocks the form at item 3; ContentCollectionItem uses child_id/collection_id
- [reference_submit_on_exit_flag_flip.md](reference_submit_on_exit_flag_flip.md) — Form.submit_on_exit has no admin widget: flip it with queryset.update(); it gates the runner's "Leave and submit" button AND makes view_form/form_start auto-finalise any open attempt (finalise_stale_incomplete); content_save reverts it; CourseApplication filters on `user` not `applicant`; the question model is FormQuestion not Question
- [reference_rearming_the_finish_page.md](reference_rearming_the_finish_page.md) — GA4 course_completed re-arm: null ONLY CourseProgress.completed_time (leave TopicProgress/percentage); the finish page's complete-vs-not branch is outstanding_items, so zero TopicProgress rows already make a "not complete" fixture; course_finish has no unlock gate

- [reference_educator_polish_scenario_command.md](reference_educator_polish_scenario_command.md) — qa_create_educator_polish_scenario: run after the 5 educator seeds (bulk reset strips data); Checkpoint quizzes, over-limit cohort, nameless learner/educator, demodev org_admin; untracked config/settings_local.py via DJANGO_SETTINGS_MODULE; cohort_viewer gets 404 on Members/Audit log
- [reference_branching_survey_command.md](reference_branching_survey_command.md) — qa_create_branching_survey: 3-page CATEGORY_VALUE_SUM form, page 2 gated on want_extra=yes (condition_option), learner qa.branch@email.com
- [reference_in_progress_learner_import.md](reference_in_progress_learner_import.md) — LearnerImport staging: RUNNING (script), FAILED (queryset.update), other-org educator via qa_create_single_org_educator --password, cohort admin via --cohort-name; reuse existing 962e2d06/38d52845 first; BULK_BACKGROUND_THRESHOLD is a settings-only AppSettings value (default 250)
- [reference_empty_db_baseline.md](reference_empty_db_baseline.md) — Empty branch DB ("FORCE_SITE_NAME DemoDev does not match any Site"): create_demo_data --yes + content_save demo_content DemoDev + script granting demodev@ site_admin/organisation_admin on default org `demodev` (50 learners); also content-widgets Media learner-view unlock recipe
- [reference_phone_question_scenario_command.md](reference_phone_question_scenario_command.md) — qa_create_phone_question_scenario: QA Phone Course (phone+short_text, demodev registered) + qa-legacy@ unsubmitted gated application with legacy "082 123 4567" phone answer; login-check host gotcha
- [reference_deadlines_seed_command.md](reference_deadlines_seed_command.md) — (+ today-override/long-title script for §0.3 items 3-5) qa_create_deadlines_seed: deadlines-1 QA §0.3 seed (tz config, QA Deadlines Cohort, 4 qa_deadline_* learners, back-dated created_at); plain course is "show end with Topic"; on_commit minting never fires in pytest; plus the hand-built qa_deadline_timelimit learner (script in memory dir)
- [reference_deadline_outline_scenario_command.md](reference_deadline_outline_scenario_command.md) — qa_create_deadline_outline_scenario: all deadline tiers in one outline + 3 dashboard cards for demodev; fresh-DB bootstrap; GET on a topic page mutates progress

- [reference_audit_log_history_command.md](reference_audit_log_history_command.md) — qa_create_audit_log_history: learner+cohort History tabs + org Audit log seed (bulk run 56 w/ reason, system + deleted actor); audit entries append-only so run-once; bulk summary never shows on the cohort tab
- [reference_referral_attribution_scenario_command.md](reference_referral_attribution_scenario_command.md) — qa_create_referral_attribution_scenario: 3 reused demo courses + PARTNERA/B + 3 learners & no-perm staff (QaPass!2026x); Conversion-before-Touch RESTRICT; admin URLs use freedom_ls_referral_tracking label
- [reference_dev_org_baseline_command.md](reference_dev_org_baseline_command.md) — qa_create_dev_org_baseline: one-shot demodev checklist (QA cohort A/B/inactive/empty, Penny pending, Quinn quiz, Dan deactivated, Cora limited staff, old audit, Alice-Cora conversation); restores Penny
- [reference_attempt_review_scenario_command.md](reference_attempt_review_scenario_command.md) — qa_create_attempt_review_scenario: educator quiz attempt review seed (L1 4 Quiz A sittings w/ shuffled served papers, legacy/changed/deleted-item quizzes, L2 2nd org, cohort E/L3, survey); PROTECT on answered questions; security hook trips on dot-k-e-y text

- [reference_cohort_grant_shadows_individual_progress.md](reference_cohort_grant_shadows_individual_progress.md) — cohort registration added on a self-enrolled course hides the learner's progress (cohort wins); re-point the existing CourseProgress to the CCR
- [reference_self_register_like_browser.md](reference_self_register_like_browser.md) — register an existing user like the browser does: self_register(user, get_default_organisation(site), course) -> Learner + registration + CourseProgress; used for functionality-demo-presence-rule

- [reference_admin_render_seed_command.md](reference_admin_render_seed_command.md) — qa_create_admin_render_seed: user-manual render-bug QA seed (=SUM(1) user, pw learner, no-perm staff, api keys, pauses, resend/no-resend emails, progress on 3 days, messaging configs); needs content_save first; Resend/Resume admin conditions

## Recurring requests

**"Re-arm the course_completed event for one more page load"** (Sep 2026, google-analytics-setup,
`qa-learner-a@email.com` pk 69 / DemoDev pk 3). The GA4 pass burns its own fixture: the very GET
under test re-stamps `completed_time`, so the reset is needed once per pass. One-column
`update(completed_time=None)`; explicitly leave `TopicProgress` and `progress_percentage` alone.
It arrived paired with a "and give her a genuinely incomplete course for the withheld-completion
page" clause — which needed **nothing created**, because an existing registration already had a
`CourseProgress` at 0% with zero `TopicProgress` rows. Always enumerate the learner's
registrations and run `outstanding_items()` over each before building a second fixture; the ask
usually says "if she already has one, just tell me the slug". If the re-arm is asked a third time,
wrap it as `qa_reset_course_completion --user EMAIL --course-slug SLUG`.
See [[reference_rearming_the_finish_page]].

**A fifth shape of the same ask: "one course per coming-soon rendering branch"** (Sep 2026, learner-dashboard-small-fixes): MIX (coming_soon beside published in a shown category), UNCAT (no category), HIDDEN (category with show_on_dashboard=False), ONLY (a category that is entirely coming soon). `qa_create_coming_soon_sections` covers all four; extend it rather than starting a new command. Read `_discovery_pools` before promising where a course will appear. See [[reference_coming_soon_section_fixtures]].

**Sixth shape, same branch: "just move this category's `order`".** One-field tweaks on an existing QA fixture (`qa-soon-only` order 0 -> 60) are their own ask now. Recipe: locate + print, `assert` the prior value, `queryset.update(order=...)`, re-read and print, report old AND new. The gotcha is that the seeding command's `update_or_create` `defaults` hold the ORIGINAL order, so a re-run of `qa_create_coming_soon_sections` reverts the tweak — warn about it every time. See [[reference_coming_soon_section_fixtures]].

**The learner-dashboard section/pagination QA pass keeps asking for "section X needs enough courses to page"** (Sep 2026, better-learner-dashboard-course-display): first the "Start here" category section (`qa_create_dashboard_paging_fixtures` Seed A), then its teardown, then the catch-all "Available courses" section (`qa_create_catchall_courses`). The recipe is always the same one-topic filler course; only the categorisation changes (`dashboard_category`+m2m set = a category section, both empty = the catch-all). SECTION_PAGE_SIZE is 3. Remember the section is computed per-persona — registered courses drop out of the discovery sections — so verify with the persona the tester will actually log in as. See [[reference_dashboard_catchall_courses_command]].

Then, same pass, a **fourth** shape: "the section pages, but I can only reach the FALLBACK branch
of the focus handler". Two pages means every paging action lands on a boundary, so the pressed
arrow is always disabled afterwards. Seeding a *middle* page (>= 2*SECTION_PAGE_SIZE+1 items) is
the fix — `qa_extend_start_here_section` took Start here from 6 to 9. Generalise across this whole
branch: **"section X needs enough courses to page" is now four different asks** (page at all /
catch-all / straddle a boundary / have a middle page). Always ask how many PAGES the assertion
needs, not how many rows. See [[reference_three_page_dashboard_section]].

**Temporary, revert-on-request edits are now a shape too** (Sep 2026: put
`content-widgets-demo-reference` into the `start-here` category "until I say revert task 1").
Record the prior state in the report AND in memory, use `queryset.update()` + `m2m.add()` so no
save-hook fires, and `assert` the prior state before writing so a second run cannot destroy the
thing you are meant to restore. Prior state here: `dashboard_category=None`, `categories=[]`,
`visibility='coming_soon'` (never touched). It was silently reverted 20 minutes later by the
tester's own `content_save demo_content DemoDev` — the loader resets every content field the
frontmatter omits. **Re-read the field just before you report, not just after you write it**, and
warn that a content reload undoes it. See [[reference_demo_content_loader]].

**"Flip a field the admin does not expose" is the same shape** (Sep 2026: `Form.submit_on_exit` on the end-with-topic survey, to make the runner's "Leave and submit" exit path reachable at all). Same recipe: `assert` the prior value, `queryset.update()`, re-read and print, and warn that `content_save` reverts it whenever the demo-content markdown omits the field. Check whether turning the flag on changes OTHER code paths before reporting — `submit_on_exit` also makes `view_form`/`form_start` auto-finalise the learner's open attempt. See [[reference_submit_on_exit_flag_flip]].

**"Clear the leftover form attempt so the start page says Start Form"** (Sep 2026,
misc-small-fixes-manual): deleting the single `FormProgress` takes its `CourseFormAttempt`
with it, but NOT the stale `CourseProgress.progress_percentage` — recompute that too.
Recipe + why `qa_reset_learner_progress` is the blunter tool: [[reference_form_first_course_command]].

**Form start-page content variations are now a recurring ask.** The `better-form-start-page`
branch QA needs one fixture per render branch of `course_form.html` (counts, subtitle, markdown
intro, previous-attempts list). `qa_create_form_count_edge_cases` covers the two *count* branches
(singular and zero). If the next ask is "a form with a subtitle" or "a form with a long markdown
intro", ADD a scenario to that command rather than starting a new one — it is already the
"start-page render variations" fixture and its `_report()` helper prints the pill text.
See [[reference_form_count_edge_cases_command]].

Asked THREE times now on this branch. The split that has settled: **form-shape** branches (how
many questions/pages, subtitle, intro) belong in `qa_create_form_count_edge_cases`, which builds
its own courses; **attempt-history** branches (previous-attempts rows, the `[:5]` slice, a
pass/fail verdict) belong in `qa_create_form_attempt_history`, which is argument-driven and sits
an EXISTING form. Do not add attempt seeding to the count command — the third ask named a
specific existing course+form (`qa-progression-block-*`) and wanted its progression-block
behaviour preserved. See [[reference_form_attempt_history_command]]. Every one of these asks so
far has been on `demodev_quizqa@email.com` (password == email).

The **quiz-marking browser QA pass** (multi-select scoring fix) has now been set up twice. The full
recipe is: `qa_create_form_question_types DemoDev`, `qa_create_multiselect_quiz_scoring`,
`qa_create_quiz_progression_block`, `qa_create_free_text_survey`, `qa_create_legacy_checkbox_score`,
`qa_create_checkbox_scoring_quiz`, then
`qa_reset_learner_progress --learner demodev_quizqa@email.com`, then
`content_save demo_content DemoDev`. All are idempotent; run the reset LAST so the walk starts clean.

The **report QA matrix** is repeatedly extended one fixture at a time as the QA plan finds an
unreachable render branch. Always add a new fixture key + (if the data shape needs it) a new course
key to `qa_create_report_fixtures`, never patch the dev DB by hand, and never `--reset` a cohort the
tester has already archived artifacts from.

The **legacy checkbox score discrepancy** cohort (`qa_create_legacy_checkbox_score`) has now been
asked for three times (QA 12.6, then QA 2.11 twice). It is stable across the whole report redesign.
Always **inspect the existing cohort first** — twice now the answer was "already correct, change
nothing".

The **terminology-rename (learner_*) browser QA run** was set up once (Aug 2026). Full recipe in
[[reference_demodev_s1_fixture_collisions]]; the run is: `qa_create_bulk_learners --site-name DemoDev --count 25 --cohort-name "QA Large Cohort" --course-slug functionality-demo-course-parts`,
`qa_create_empty_learner_cohort DemoDev --course-slug functionality-demo-course-parts`,
`qa_create_rich_dashboard_learner DemoDev`, `qa_create_course_player_learner DemoDev`,
`qa_create_organisation_scenarios --site-name DemoDev`,
`qa_create_password_reset_learner --site-name DemoDev`, `qa_create_course_access_types DemoDev`,
`qa_create_deadline_overrides ...`,
`qa_create_course_visibility DemoDev`, then assign_perm view_cohort for the large/empty cohorts.
NO qa_ command output contains the word "student" as of this branch.

**"Seed deadlines" is ambiguous and has now bitten twice.** Always ask/confirm WHICH of
`CohortDeadline` / `UserCohortDeadlineOverride` / `LearnerDeadline` is wanted, and state in
the report which model you wrote. `qa_create_deadline_overrides` writes only the middle one.

The **prod bucket / file-storage QA run** (Aug 2026) has now been set up TWICE. Full
recipe in [[reference_storage_qa_dataset]]. The second pass was almost entirely
verification — the fixtures survive between runs — so ALWAYS inspect first and only
repair the deltas: a report row left staged on the legacy `reports/` prefix, and a
flag count short because `--num-flagged`'s `failing` flavour needs a pass-marked quiz.
If it is asked for a third time, wrap the recipe in one command.

**"Persona X's password works but login bounces to /accounts/confirm-email/" has now been
reported once** (Eve, better_course_progress_tracking). It is never a password bug: it is a
missing or unverified allauth `EmailAddress`. Fix the seeding command's user helper (so the
next run self-heals) AND backfill the existing rows with a targeted script — do NOT re-run a
whole `qa_create_*` command to fix a login, because it rewrites the progress rows the tester
is mid-assertion on. Prove the fix with the rolled-back POST + negative control from
[[reference_proving_allauth_login_works]]; the negative control reproduces the tester's exact
symptom, which is what confirms the diagnosis. See [[reference_verified_learner_setup]].

**Never pad `functionality-demo-course-parts` for pagination QA.** It is the shared
course-player / resume / TOC fixture. `qa_add_course_items_for_pagination` DEFAULTS to it;
always pass an explicit `--course-slug`.

**Site-scoping / multi-tenant demos need data on a SECOND site. Asked TWICE now** (Bloom form
tree, then a Demo/site-2 Form + FormProgress + CourseFormAttempt tree for the form_engine app
split). The dev DB is almost entirely DemoDev, so "prove the admin filters per site" always means
seeding a small tree on another Site. `qa_create_site_scoping_form` now covers the whole chain down
to the attempt join row and defaults to `Demo`; extend that command rather than writing a new one.
See [[reference_second_site_form_engine_fixture]]; the pattern generalises to any app whose models
subclass SiteAwareModel. Expect the ask to be phrased as "the check is vacuous" — the deliverable is
per-site counts showing a non-zero row on BOTH sites.

The **"put the dev DB into the documented QA starting state" whole-run request** (as opposed to
"seed me one fixture") has now been made for the form_engine-extraction branch. It is a fixed
list of ~11 commands plus a cleanup pass; see
[[reference_form_engine_branch_qa_baseline]]. Two things bite every time:
`qa_reset_learner_progress` zeroes `progress_percentage`, so `recalculate_progress_percentages`
must run LAST; and QA plans list some commands bare that REQUIRE a positional `DemoDev`
([[reference_qa_command_site_arg_styles]]). If this is asked a third time,
wrap the list in a single `qa_setup_qa_baseline` command.

The **"prove a command fires no recalculation" assertion** was asked once (B4, form_engine
branch). Percentage-diffing is a FALSE NEGATIVE test on this branch: `qa_complete_form`
now calls `complete()` and does fire `form_attempt_completed`, but its 0-score attempts
fail the quiz pass mark and so never change a percentage. Detect the write via the
`auto_now` `CourseProgress.last_accessed_time` instead, and always check `git log -p` on
the command before trusting a QA plan's description of what it does — the plan described
the pre-`7a78c4f6` factory-based version. See
[[reference_qa_complete_form_now_recalculates]].

**`qa_create_report_fixtures` ACCUMULATES the restricted user's grant.** It calls
`assign_perm("view_cohort", restricted, permitted)` and never revokes, so running it in N
organisations leaves `qa-report-restricted@email.com` holding view_cohort on *every* one of the
N "QA Report Standard Cohort" rows, not just the last. Same for
`assign_object_role(org_staff, organisation, ...)`: `qa-report-orgstaff@email.com` ends up
organisation_staff on every organisation the command was ever pointed at. Check and say so before
a permission-scoping QA pass — "cohort B" has to be a cohort with a *different* fixture key.

The **per-organisation report-branding seed** (one `standard-cohort-medium-course`
cohort in each of a dozen organisations) was set up once, Aug 2026, for the
`report-rendered-with-org-name` branch. Full recipe and the four traps in
[[reference_report_org_branding_qa_setup]]. If it is asked again, the loop over
`--organisation-slug` is worth wrapping in one command — but always dump
`(name, slug)` from the DB first, because renamed orgs keep their original slug
and `Northside` is `northside-2`.

The **better_course_progress_tracking branch** introduces per-grant `CourseProgress`: two
nullable grant FKs (`learner_registration` / `cohort_registration`), one record per grant, minted
only by the registration `post_save` signals. Expect repeat asks for "give persona X a second
grant of a different kind". Never hand-create the progress rows; create the registration and let
the signal mint it. See [[reference_dual_grant_course_progress_fixture]]. The follow-on ask is now
also on record: **"take one of the two grants away again"**. Do it by deleting the
`CohortMembership`, not the progress row — the resolver joins through membership, and the
progress row is meant to survive.

The `CourseFormAttemptFactory` **NULL-site sub-factory bug is FIXED** by commit 2c2b5e35
(`site=factory.SelfAttribute("..site")` on `form_progress` / `collection_item` in both
`CourseFormAttemptFactory` and `TopicProgressFactory`). Re-verified from a management command in
Aug 2026: an explicit `site=` now reaches the nested rows, so the `form_progress__site=site`
workaround below is belt-and-braces only. Check `git log freedom_ls/learner_progress/factories.py`
before assuming a QA plan's description of the bug is current.

The **"qa_complete_form is blocked by the NULL-site bug, seed the data another way"** request
arrived once (seam QA S9, better_course_progress_tracking). The fix is a single
`form_progress__site=site` kwarg at the call site — no product change needed. If the bug is still
unfixed next time this is asked, promote the scratchpad script to
`qa_helpers/management/commands/qa_complete_form_for_grant.py` (cohort-granted CourseProgress
selected by registration pk, real QuestionAnswers, a pass/fail score spread, and members left
deliberately un-sat). See [[reference_seeding_form_attempts_around_the_site_bug]].

**"Persona X has no role on org Y, the educator step is blocked" arrived once**
(better_course_progress_tracking, Olive/DemoDev). It was a **false diagnosis**: a bare
guardian `view_cohort` grant already opened the cohort page. Always run the rolled-back
counterfactual (delete the grant, hit the URL, roll back) before claiming credit for
unblocking anything — and check the persona's real password, which is usually their own
email rather than whatever the plan quotes. The standalone grant command written that day
has been deleted; grant inline if a persona genuinely needs it. See
[[reference_organisation_educator_access]].

The **"seed me a row so I can try to DUPLICATE it in the admin" pass** arrived once
(final_pre_deploy_db_structure_cleanup, Aug 2026): `WebhookEndpoint`/`WebhookSecret`,
`CourseInterest`, a second-organisation `Learner` and per-organisation `Cohort`s, all at zero
rows on a freshly rebuilt DB. The learner and cohort rows were dropped later, with their admins. Wrapped in `qa_create_admin_constraint_fixtures`; see
[[reference_admin_constraint_fixtures_command]]. Two things to carry forward:
**(a)** always run the rolled-back *form* probe (`SomeAdminForm(data=...).errors`) to show the
tester the exact message the constraint produces — twice it revealed the requested fixture
value would have failed validation for an unrelated reason (the hyphenated
`qa-existing-secret`); **(b)** `CohortCourseRegistration` creation fans out `CourseProgress`
to every cohort member, so prefer stacking extra `CohortDeadline` rows on the registrations
that already exist over minting new registrations "for variety".

**`CohortDeadline` scope shapes**: `content_type`/`object_id` BOTH NULL = whole-course;
both set = item-scoped. `CohortDeadline.clean()` allows only ONE course-level row per
registration (Python-level, not a DB constraint), while item-level rows are capped by
`unique_cohort_deadline_per_item`. So "4 deadlines across 2 registrations" = one course-level
+ one item-level each. `qa_create_soft_deadline` covers both shapes via `--item-slug`.
`freedom_ls/content_engine/models` is a PACKAGE (`courses.py`/`topics.py`/`files.py`) — import
from `freedom_ls.content_engine.models`, and `ContentCollectionItem`'s GenericFK fields are
`collection_type`/`collection_id` and `child_type`/`child_id` (not `*_content_type`/`*_object_id`).

The **"clear a CourseInterest row so the express-interest flow can be re-walked"** ask arrived
once (bug-interested-login-405, Sep 2026). `CourseInterest` (app label
`freedom_ls_course_interest`) has **no inbound relations at all** — `_meta.related_objects` is
empty — and no delete signals, so the delete is exactly 1 row, zero cascade, and the User and
Course are untouched. The deferred-login flow is idempotent (`get_or_create` on the unique
`(site, user, course)` constraint), so a leftover row silently makes the "interest recorded"
assertion pass on a re-run — deleting it is the correct way to re-arm the test, not a repair.
The dev DB holds only a couple of these rows total, so `_base_manager` + print-every-row is a
cheap way to prove the target is the right one; note the row seeded by
`qa_create_admin_constraint_fixtures` (demodev@email.com / content-widgets-demo-reference) is a
different fixture and must survive. `qa_create_course_visibility` deliberately pre-creates NO
interest rows — see [[reference_course_visibility_command]].

The **"clear the residue of the manual QA run"** teardown ask arrived once
(bug-interested-login-405, Sep 2026) as the sequel to the single-CourseInterest delete noted just above —
same branch, same day, now a whole-run list: the ad hoc signup user + its allauth/consent rows,
an earlier run's user (absent), the interest row, and the "Enrol for free"
`LearnerCourseRegistration`. Expect this shape after every browser-QA pass on a signup/interest
flow. Full cascade shapes and the four field-name gotchas in
[[reference_qa_run_residue_cleanup]]. The two that matter: a browser signup writes **two**
`LegalConsent` rows (terms + privacy), and `CourseProgress.learner_registration` is **PROTECT**,
so the enrolment cannot be deleted until its signal-minted progress row (plus any `TopicProgress`
the tester created by opening a lesson) goes first. Size every delete with `Collector` but print
`c.fast_deletes` as well as `c.data` — `c.data` alone under-reported the User delete by 2 rows.
If a third teardown is asked for, wrap it in `qa_helpers` as
`qa_clear_run_residue --user EMAIL --interest-user EMAIL --interest-course SLUG
--unenrol-user EMAIL --unenrol-course SLUG`, with the constraint-fixture pk hard-guarded.

The **"seed a course shaped so template branch X is reachable in a browser"** ask arrived once
(form at index 1, so `course_form.html` renders no Previous button — misc-small-fixes-manual,
Sep 2026). The shape is always: read the template's `{% if %}`, read the pytest that covers the
same branch, then build the smallest course whose item ORDER produces it. Building it as a
`qa_helpers` command took no longer than a shell script and left the branch re-seedable. Do NOT
reorder an existing demo course to get the shape — seed a dedicated one.
See [[reference_form_first_course_command]].

The **"seed a row so an admin list_display method's None/empty-value branch is reachable"** ask
arrived once (FormProgressAdmin's "In course" dash, misc-small-fixes-manual, Sep 2026). It is the
[[reference_form_first_course_command]] template-branch ask one layer down: read the
`@admin.display` method, find which relation it returns `None` for, and seed a row that simply
LACKS that relation rather than one that has it deleted. Here every fixture command had gone
through `CourseFormAttemptFactory`, which always mints the join row, so 406/406 rows named a
course — the fix was to call `FormProgressFactory` on its own.
See [[reference_standalone_form_sitting]]. Generalise: whenever a QA plan says "every row shows X,
I cannot see the empty case", check whether the seeding factory is a *join-row* factory that makes
the absent case unreachable by construction.

The **"an admin paginator has too few rows to page"** ask arrived once (misc-small-fixes-manual,
Sep 2026: an organisation-admin cohort inline, since removed, at `per_page = 20` with 16
cohorts). It is the
[[reference_form_first_course_command]] shape one more layer out — read the paginator's own
`per_page`/`ordering` off the class instead of hardcoding it, then seed the SMALLEST, emptiest
rows that satisfy the ordering. Two things carry forward: **zero-pad** the scaffolding numbers,
because under an alphabetical `ordering` an unpadded `10` sorts before `2` and looks exactly like
the skipped row under test; and aim the padded block to STRADDLE a page boundary so both sides of
it are individually identifiable. Verify by rebuilding the `Paginator` under a thread-local
request and asserting the concatenated pages equal the flat queryset — never by eyeballing the
tab.

**"A previous QA run's fixtures block this run's baseline, delete them"** arrived once
(better-learner-dashboard-course-display, Sep 2026: the whole
`qa_create_dashboard_paging_fixtures` seed). This is now the third teardown ask overall
(single `CourseInterest`, then the signup-run residue, now a whole seeding command's output),
so treat "tear down seed X" as a standing shape. The move that saved the most time: **read the
seeding command's module docstring for the inventory** instead of querying model by model - it
names every slug, email and demo course the seed touches, including the ones outside the
caller's description. Full cascade counts, the PROTECT-driven delete order and the orphaned-Topic
trap in [[reference_dashboard_paging_fixture_teardown]]. If a fourth is asked for, the pattern is
regular enough to wrap as `qa_teardown_dashboard_paging_fixtures` (or a generic
`qa_teardown --seed <command-name>`) rather than another shell script.

The **"seed a staff account holding exactly N model permissions, to prove they do NOT
open the admin"** ask arrived once (simple-application-forms, Sep 2026), bundled with two
throwaway plain learners (applicant + bystander) that must hold ZERO applications and ZERO
registrations. Wrapped in `qa_create_application_review_accounts`; see
[[reference_application_review_permission_accounts]]. Three things to carry forward:
**(a)** FLS app labels are prefixed — the perms are `freedom_ls_form_engine.*`, so resolve
them via `ContentType.objects.get_for_model(Model)` instead of a literal label;
**(b)** always run the rolled-back logged-in admin probe and report the actual codes —
`/admin/` is **200** for any staff user, and only the three changelists 403, so "no admin
access" needs stating precisely or the tester will read the 200 as a failure;
**(c)** direct `user_permissions.set(...)` is an established project pattern (guardian is
for object-level grants only), so no need to route a model permission through a group.

The **"clear this persona's stale form sittings + enrol them in N free courses"** teardown-plus-seed
pass arrived once (`simple-application-forms`, Sep 2026, `qa_applicant@email.com` pk 73). It is the
[[reference_qa_run_residue_cleanup]] shape aimed at form_engine instead of signup, and it is now the
THIRD "clear the leftover form attempt so the start page says Start Form" ask. Three things changed
on this branch and must be re-checked every time:
**(a)** `qa_reset_learner_progress` without `--course-slug` deletes ALL of a learner's FormProgress
and now aborts with `RestrictedError` for any persona holding a `CourseApplication` — delete an
explicit pk list with a per-row "no application points at this" assertion instead;
**(b)** a duplicate `Application form` sitting from an earlier run is normally **orphaned**, because
the apply flow re-points the single (`unique_application_per_site_user_course`) application at the
new sitting — query before chaining a delete, twice now the assumed prerequisite delete was a no-op;
**(c)** a persona with no registration has no `CourseProgress` and therefore **zero**
`CourseFormAttempt`, so "delete the join rows as well" can be entirely vacuous — check
`form_progress__user=` AND `course_progress__learner__user=` and report the 0 explicitly.
Full recipe, cascade counts and the `QuestionAnswerFile` storage sweep in
[[reference_clearing_form_sittings_around_an_application]].

**It was asked a fourth time (Sep 2026, clear two named placements) and the command now EXISTS:**
`freedom_ls/qa_helpers/management/commands/qa_clear_form_sittings.py` --
`qa_clear_form_sittings --learner EMAIL [--course-slug SLUG]... [--item-title TITLE]...
[--keep-pk UUID]... [--site-name DemoDev] [--dry-run]`. It is **placement-scoped** (filters on
`collection_item`, so one form placed twice is two placements), skips-and-lists any sitting a
`CourseApplication` names instead of aborting like `qa_reset_learner_progress` does, never touches
`TopicProgress`/`CourseProgress`, and prints the resulting outline so the re-lock question answers
itself. `--dry-run` first, always. Reach for this instead of hand-scripting the delete.

The **whole-run "put the dev DB into the QA starting state" ask has now landed for
`simple-application-forms` too** (Sep 2026, a seven-item end-state spec). It is the fifth
application-forms data ask on this branch and it is entirely covered by commands that already
exist: `content_save demo_content DemoDev` (the PARENT dir, which is what sets the gated course's
`application_form` FK), `qa_create_application_review_accounts --site-name DemoDev`,
`qa_create_application_docs_scenario DemoDev` (positional site arg), then a short enrolment script
putting the applicant into the three free demo courses. Full recipe in
[[reference_application_forms_qa_baseline]]. Two things to carry forward: **(a)** the spec is
written as if a re-run always has residue to clear, but `qa_create_application_review_accounts` is
destructive-idempotent, so on this pass it removed *nothing* — inspect and report "already
correct" instead of scripting the RESTRICT-ordered teardown by hand; **(b)** the only application
left on the gated course belonged to the SUPERUSER `demodev@email.com`, which is out of scope but
must be reported, because `unique_application_per_site_user_course` means a tester walking the
apply flow as demodev lands on the status page rather than the form.

The fourth ask arrived (`simple-application-forms`, Sep 2026) as the OTHER half of the same QA-plan
setup: not "clear the sittings", but **"withdraw the application AND the sitting it names"** so the
plan can be re-walked from §2. Both halves are written into the plan's §0.2 (items 3 and 7) as
things a *second run* needs, so expect them together after every application-forms QA pass. The
application half is now `qa_reset_course_application --learner EMAIL --course-slug SLUG`; see
[[reference_withdrawing_a_course_application]]. Two things carry forward: the RESTRICT dictates
application-then-sitting and nothing FKs to `CourseApplication` itself (cascade is exactly 1 row);
and `CourseApplication.__str__` prints two bare UUIDs, so never report it without the email and
slug beside it.

**A parallel agent editing the shared worktree can break your ORM reads mid-session.** A model
field added without a migration made every `FormProgress` query fail with
`ProgrammingError: column ... does not exist`, while `showmigrations` showed everything applied
(it compares migrations to the DB, never the model to the DB). Do not write the missing migration
— it is another worker's in-progress diff — and do not bake `.only()`/`defer()` into a committed
command; defer in the scratch script only, and re-check before assuming it is still broken, because
their migration landed 20 minutes later and the plain query recovered on its own.

The **"one throwaway blank learner for a UX walk of the apply flow"** ask arrived
(`simple-application-forms`, Sep 2026: `ux_walk@email.com`, pk 80, password == email). It is the
smallest version of [[reference_verified_learner_setup]] and needs exactly two rows —
`UserFactory(email=..., password=..., site=<DemoDev>)` plus an `update_or_create`d verified+primary
allauth `EmailAddress`. Deliberately create **no `Learner` row**: a fresh signup has none, and both
the dashboard and the gated course-detail page render 200 without one (`ensure_learner` mints it on
the first enrol/apply), so adding one only makes the fixture less like the state under test.
Two import/field drifts bit here and are written up in
[[reference_clearing_form_sittings_around_an_application]]: `CourseApplication` now lives in
`freedom_ls.course_applications.models`, and `CohortMembership` keys on `learner`, not `user`.
If this is asked a third time, wrap it as `qa_create_blank_learner --email EMAIL`.

The **"the dev DB has ZERO Courses, seed me one I can actually browse"** ask arrived once
(referal_tracking frontend QA, Sep 2026). A fresh worktree DB really does start with an empty
Course table — [[reference_seeding_course_catalogue]] is the background. There are now TWO
answers and the ask decides which: `content_save` for the real demo catalogue (images, forms,
several accent slots), or `qa_create_browsable_course` when the ask says "use the factories".
Prefer extending the latter over writing another one-off. Whichever is used, ALWAYS tell the
tester that items 2..N 302 back to the detail page until item 1 is marked complete — sequential
unlock looks exactly like a broken fixture from the browser.
See [[reference_browsable_course_command]].

**"Two clean applicant accounts, A and B, verified, no application, no sitting"** (Sep 2026,
form_engine_data_field): the third variation of the applicant-persona ask. The first two were
served by `qa_create_application_review_accounts` (which hardcodes `qa_applicant@` /
`qa_bystander@` / `qa_reviewer@`), so the moment the tester names their *own* addresses that
command is the wrong tool. `qa_create_clean_applicant --email ... --register-course-slug ...`
is the per-persona version; run it once per account. Expect the ask to keep arriving with a
"delete the previous run's CourseApplication then its FormProgress" clause attached that has
nothing to delete — inspect and report "already clean" rather than hunting.
See [[reference_clean_applicant_command]].

**"Withdraw the enrolment but do NOT delete the row"** (Sep 2026, google-analytics-setup:
`LearnerCourseRegistration.is_active` -> False for `qa-learner-b@email.com` on
`qa-free-course-self-registration`, DemoDev). **Asked TWICE now** — same branch, same user, same
course, same reg pk `0d04c36a-bb98-4252-b615-5ef0c533347d` (the 2nd run found it back at
`is_active=True`, so the tester re-enrols in the browser between GA4 passes and needs it flipped
again). Still a one-column `update()`, so it does not earn a management command yet; if a third
run arrives, add `qa_set_registration_active --user EMAIL --course-slug SLUG --active false`.
The `CourseProgress`/`TopicProgress` rows survived the first withdrawal and were still there
(percentage 0, one `TopicProgress` with `complete_time=None`) at the start of the second — proof
of the "no deactivation counterpart" design note below, not residue to clean. This is the non-destructive sibling of the
self-service-enrolment teardown in [[reference_qa_run_residue_cleanup]] §3, and it sidesteps that
recipe's `CourseProgress` PROTECT entirely — nothing is deleted, so nothing is protected.
Recipe: `_base_manager.get(pk=...)`, `assert` email/user_id/course slug/course id/`site.name`,
print the row, then `_base_manager.filter(pk=...).update(is_active=False)`, then `refresh_from_db`
and re-read from a SECOND process to prove the commit. `registered_at` is `auto_now_add` so an
`update()` leaves it alone.

Two facts worth carrying: (a) `ensure_course_progress_on_learner_registration`
(`learner_progress/signals.py`) returns early when `instance.is_active` is False, so even a plain
`save()` would not have minted or announced anything — but `update()` is still the right tool
because it writes exactly one column; (b) the signals module's own comment says there is
**deliberately no post_delete/deactivation counterpart**: "withdrawing a registration is an access
decision, and does not retire work already recorded". So the `CourseProgress` row surviving a
withdrawal is designed behaviour, not leftover state — say so in the report before the tester
files it as a bug. Verify it by diffing `values("id","progress_percentage","completed_time",
"last_accessed_time")` before and after.
- [reference_direct_messaging_scenario.md](reference_direct_messaging_scenario.md) — qa_create_direct_messaging_scenario personas, the s1-zero-conversations delete, CohortMembership uses learner FK
- [reference_in_progress_learner_import.md](reference_in_progress_learner_import.md) — Frozen RUNNING LearnerImport (300/120) for the import result page polling/progress bar; no factory; requester-only lookup; script qa_running_learner_import_script.py
- [reference_bulk_threshold_learners.md](reference_bulk_threshold_learners.md) — push demodev past BULK_BACKGROUND_THRESHOLD: use `qa_create_bulk_learners --count N` (pending default; qa.bgNNN 90 pending exist); old qa_bulk_001..210 script
- [reference_staff_admin_scenario_leftovers.md](reference_staff_admin_scenario_leftovers.md) — staff-admin seed leaves browser-added grants/staff rows behind; reset diff recipe; Cohort W sole-admin script (Wanda)
- [reference_profile_picture_messaging_scenario.md](reference_profile_picture_messaging_scenario.md) — qa_create_profile_picture_messaging_scenario: Lena learner + admin cohort_admin cohort + 1 message; also does the demodev@ StaffMember/site_admin/org_admin baseline grants; User has no get_full_name (use display_name)
- [reference_profile_picture_id_rows_command.md](reference_profile_picture_id_rows_command.md) — qa_create_profile_picture_id_rows_scenario: Cohort P + Pia/Nadia/Gone/Tariq/Ava with/without pictures + 5 audit-entry shapes for educator ID-row picture QA; run-once (append-only audit)
- [reference_reading_setup_email_links.md](reference_reading_setup_email_links.md) — Setup-email URL: sent OutboundEmail payloads are scrubbed, read Mailpit :8025; mint a link with allauth default_token_generator without sending

- Dev TIME_ZONE is UTC, so `timezone.localdate()` can lag the Africa/Johannesburg site date by a day (after 22:00 UTC). When a request says "today" in the site zone, compute it with `datetime.now(ZoneInfo('Africa/Johannesburg')).date()`.
- [reference_demo_content_uuid_collision_remap.md](reference_demo_content_uuid_collision_remap.md) — content_save demo_content DemoDev blocked by example.com holding canonical UUIDs; load a UUID-remapped git-committed scratch copy (qa_question_pools_uuid_remap_script.py); educator courses list pages via ?courses-page=2
- [reference_retire_walkthrough_scenario_command.md](reference_retire_walkthrough_scenario_command.md) — qa_create_retire_walkthrough_scenario: pre-retirement seed (qa-retire-a/b fresh, QA Retire Cohort qa-cohort-1/2 scored quiz sittings); same cohort name as qa_create_retired_content_scenario — stale qa.retire.a/b residue + PROTECTed show-end-with-topic reg (deactivated, not deleted)
- [reference_mark_moderation_scenario_command.md](reference_mark_moderation_scenario_command.md) — qa_create_mark_moderation_scenario: Quiz M failing/passing learners + mark_moderator/question viewer; empty-DB bootstrap order with attempt review seed
- [reference_staff_noperms_user.md](reference_staff_noperms_user.md) — qa.staff.noperms@email.com Stan Staff: is_staff, nothing else; idempotent qa_staff_noperms_user_script.py
- [reference_outline_render_scenario_command.md](reference_outline_render_scenario_command.md) — qa_create_outline_render_scenario: QA Outline Course 5 flat topics, qa.outline@ no progress, qa.paused@ topic 1 + open pause, QA Markdown/Hostile categories; re-run resets learners; _link_child order=0 trap
- [reference_form_course_scenario_command.md](reference_form_course_scenario_command.md) — qa_create_form_course_scenario: topic-then-form QA Form Course for qa.outline@ with no progress; client GET on item 1 writes progress, re-run after verifying
- [reference_extra_attempts_cohort_admins.md](reference_extra_attempts_cohort_admins.md) — cohort-admin-own/other on extra-attempts QA (single_org_educator --cohort-name + StaffMember), no-pass-mark Wait-only quiz (quiz_pass_percentage), Topic presence 45/20, deadline config; redo after reseeding extra attempts
- Minimum-learning-time unlock (qa-minimum-learning-time, Dec 2026): the player's lock is ONLY `TopicProgress.complete_time` (get_content_status); the minimum gates the Mark-complete button, not the outline. `qa_set_item_completion` does not touch `learning_seconds`, so follow it with a `TopicProgress._base_manager.filter(pk=...).update(learning_seconds=<topic_minimum_seconds>)` so `completion_shortfall` is None. Check reachability with `get_course_index(user, course, can_access_content=True)`, not a GET (a GET creates a TopicProgress on the target).
- [reference_backdated_completion_before_retirement.md](reference_backdated_completion_before_retirement.md) — completions dated before a course's retired_at: qa_set_item_completion --completed-at, then retire via update()+course_retirement_changed; show-end-with-topic is un-retired by any content_save (check retired_at first); already-retired course + chosen run: qa_set_item_completion --course-progress works directly
- [reference_moving_a_learner_between_organisations.md](reference_moving_a_learner_between_organisations.md) — show an existing learner under another org: queryset.update the Learner row's organisation (progress follows the Learner pk); a 2nd Learner row means empty progress; learner page/Courses tab URLs
- [reference_dialogs_without_js_scenario_command.md](reference_dialogs_without_js_scenario_command.md) — qa_create_dialogs_without_js_scenario: dialogs-without-JS QA seed; course learners table has no filter/search (sort only, page 10); plain learner 404s in /educator, cohort_viewer action URL gives the 403
