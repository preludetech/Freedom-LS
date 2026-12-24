# Memory Index
- [reference_switcher_initials_qa_setup.md](reference_switcher_initials_qa_setup.md) — switcher initials QA: Northside/Acme Corp Ltd/123/Logo Org orgs + solo.educator@ org_admin on "123" only; educator iface needs no is_staff
- [reference_educator_deadlines_scenario_command.md](reference_educator_deadlines_scenario_command.md) — qa_create_educator_deadlines_scenario: deadlines-6 educator QA seed; learner-courses/<record pk> URL; mark_moderator = no-deadline staff
- [reference_db_main_demodev_renamed_first_class.md](reference_db_main_demodev_renamed_first_class.md) — db_main shared with First Class LMS: old DemoDev pk 3 renamed "First Class"; new DemoDev pk 7 (127.0.0.1:8004) from uuid-remapped content; demodev@ stuck on site 3 so cannot log in on DemoDev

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
- [reference_webhook_qa_setup.md](reference_webhook_qa_setup.md) — Webhooks browser QA: reuse access-types free/gated courses + fresh unenrolled webhook_qa_learner for course.registered / apply flows
- [reference_organisation_scenarios_command.md](reference_organisation_scenarios_command.md) — qa_create_organisation_scenarios: 3 orgs + 4 cohorts + 7 personas for Organisations QA; assign_object_role needs a thread-local site + SITE_ID in a command; unregistered learners can never reach the player, so the player's "no organisation / no logo chip" branch is unreachable in the browser (QA §7.6)
- [reference_multiselect_quiz_scoring_command.md](reference_multiselect_quiz_scoring_command.md) — qa_create_multiselect_quiz_scoring: dedicated learner + checkbox quiz (pass%=50) + NULL-pass-% quiz; `checkboxes` not `checkbox`; force_login/axes + start_form gotchas
- [reference_report_fixture_commands.md](reference_report_fixture_commands.md) — qa_create_report_fixtures/_course/_cohort: the eleven-fixture cohort-progress-report QA matrix (incl. blank-answer-cohort for "Not answered"), scored attempts, at-risk flag mix, and the auto-timestamp / CourseProgress-site gotchas
- [reference_quiz_progression_block_command.md](reference_quiz_progression_block_command.md) — qa_create_quiz_progression_block: 3-item course (topic/checkbox-quiz@80%/topic) proving a FAILED quiz blocks the next item; URL-level unlock is NOT enforced
- [reference_free_text_survey_command.md](reference_free_text_survey_command.md) — qa_create_free_text_survey: non-scored CATEGORY_VALUE_SUM questionnaire of short_text/long_text; only 2 strategies exist, so CATEGORY_VALUE_SUM is "the survey one"
- [reference_qa_command_site_arg_styles.md](reference_qa_command_site_arg_styles.md) — Which qa_ commands take SITE_NAME positionally vs --site-name, plus the required-option / cohort-membership prerequisites that make them exit 2
- [reference_demodev_s1_fixture_collisions.md](reference_demodev_s1_fixture_collisions.md) — demodev_s1@email.com is shared by 4 commands that overwrite each other; run order and how to repair
- [reference_form_engine_branch_qa_baseline.md](reference_form_engine_branch_qa_baseline.md) — The whole-DB "documented starting state" recipe for the form_engine-extraction QA pass; reset-then-recalculate ordering; CourseProgress.course (not .collection)
- [reference_proving_allauth_login_works.md](reference_proving_allauth_login_works.md) — Proving a QA user can log in: force_login/check_password are false positives; rolled-back real login POST + verified=False negative control (locmem email backend)
- [reference_qa_complete_form_now_recalculates.md](reference_qa_complete_form_now_recalculates.md) — qa_complete_form DOES fire a recalculation now (complete() sends form_attempt_completed); a 0-score failed quiz still moves no percentage, so use CourseProgress.last_accessed_time to detect the write
- [reference_org_course_registration.md](reference_org_course_registration.md) — Course has NO organisation FK (nor uuid); the learner's registration carries the org; qa_register_org_course; the co-branding TOC header lives in the PLAYER sidebar only
- [reference_background_tasks_dev.md](reference_background_tasks_dev.md) — Dev needs NO db_worker: TASKS is pinned to ImmediateBackend, so report PDFs render inline
- [reference_legacy_report_prefix_staging.md](reference_legacy_report_prefix_staging.md) — Staging a pre-rename `reports/`-prefix GeneratedReport row; in dev ALL storage aliases share MEDIA_ROOT, so only the key prefix separates them
- [reference_storage_qa_dataset.md](reference_storage_qa_dataset.md) — The whole prod_bucket_setup storage-QA dataset in one recipe; --num-flagged undercounts on a quiz-less course; generate_cohort_report() repairs a row in place
- [reference_dual_grant_course_progress_fixture.md](reference_dual_grant_course_progress_fixture.md) — Two grants (cohort + individual) on one course for grant fall-through QA; SiteAwareFactory needs explicit site= outside a request; cohort registration fans out to the WHOLE cohort
- [reference_seeding_form_attempts_around_the_site_bug.md](reference_seeding_form_attempts_around_the_site_bug.md) — `form_progress__site=site` workaround for the CourseFormAttemptFactory NULL-site bug; how to build a real answered/scored cohort-granted sitting; recalculate surfaces unrelated denominator drift
- [reference_organisation_educator_access.md](reference_organisation_educator_access.md) — Getting a persona into the organisation-scoped educator interface: the two independent access paths, why a missing ObjectRoleAssignment does NOT prove a blocked step, and where cohort reports live
- [reference_qa_run_residue_cleanup.md](reference_qa_run_residue_cleanup.md) — Tearing down a manual QA run's residue (signup user + LegalConsent x2 + EmailAddress, CourseInterest, a self-service enrolment); Collector.fast_deletes hides half the cascade; CourseProgress PROTECTs LearnerCourseRegistration; also secondary EmailAddress rows on a KEPT user (no cascade, EmailConfirmation always 0); the security-guard hook fails with an EMPTY error and matches its denylist anywhere in the command
- [reference_shell_savepoint_does_not_roll_back.md](reference_shell_savepoint_does_not_roll_back.md) — `transaction.savepoint()` is a NO-OP in `manage.py shell` (autocommit): the "rolled-back probe" pattern silently COMMITS; use `transaction.atomic()` + raise, and re-read the field to prove the restore
- [reference_standalone_form_sitting.md](reference_standalone_form_sitting.md) — qa_create_standalone_form_sitting: the dev DB's only FormProgress with NO CourseFormAttempt, so FormProgressAdmin's "In course" dash (= "sat standalone") is browser-reachable
- [reference_dashboard_paging_fixture_teardown.md](reference_dashboard_paging_fixture_teardown.md) — Tearing down the whole qa_create_dashboard_paging_fixtures seed; delete order forced by 3 PROTECTs (Course.delete() takes its ContentCollectionItems but NOT the child Topics); CourseCategory has `title` not `name`
- [reference_clearing_form_sittings_around_an_application.md](reference_clearing_form_sittings_around_an_application.md) — Clearing a persona's stale FormProgress so every start screen reads "Start Form" without tripping CourseApplication's RESTRICT; qa_reset_learner_progress is now unsafe for applicant personas; the self-registration shape for free courses
- [reference_withdrawing_a_course_application.md](reference_withdrawing_a_course_application.md) — qa_reset_course_application: withdraw a CourseApplication + the FormProgress it named, in the RESTRICT-forced order (recurs on EVERY re-walk); the command gets re-written per worktree so CHECK IT EXISTS first; a Collector preview trips the RESTRICT itself; djclick needs CLI-style args via call_command; FormQuestion is form_page/type/question

- [reference_clean_applicant_command.md](reference_clean_applicant_command.md) — qa_create_clean_applicant: one verified learner with zero applications/sittings and optional registrations (the A/B applicant pair); "no sitting" != "reachable" — sequential unlock still blocks the form at item 3; ContentCollectionItem uses child_id/collection_id
- [reference_submit_on_exit_flag_flip.md](reference_submit_on_exit_flag_flip.md) — Form.submit_on_exit has no admin widget: flip it with queryset.update(); it gates the runner's "Leave and submit" button AND makes view_form/form_start auto-finalise any open attempt (finalise_stale_incomplete); content_save reverts it; CourseApplication filters on `user` not `applicant`; the question model is FormQuestion not Question
- [reference_rearming_the_finish_page.md](reference_rearming_the_finish_page.md) — GA4 course_completed re-arm: null ONLY CourseProgress.completed_time (leave TopicProgress/percentage); the finish page's complete-vs-not branch is outstanding_items, so zero TopicProgress rows already make a "not complete" fixture; course_finish has no unlock gate

- [reference_empty_db_baseline.md](reference_empty_db_baseline.md) — Empty branch DB ("FORCE_SITE_NAME DemoDev does not match any Site"): create_demo_data --yes + content_save demo_content DemoDev ; demodev@ site_admin/organisation_admin on default org `demodev` (50 learners) is granted by a one-off shell script; also content-widgets Media learner-view unlock recipe
- [reference_deadlines_seed_command.md](reference_deadlines_seed_command.md) — qa_create_deadlines_seed: deadlines-1 QA §0.3 seed (tz config, QA Deadlines Cohort, 4 qa_deadline_* learners, back-dated created_at); plain course is "show end with Topic"; on_commit minting never fires in pytest; plus the hand-built qa_deadline_timelimit learner, today-override/long-title data and band states (one-off shell scripts)

- [reference_audit_log_history_command.md](reference_audit_log_history_command.md) — qa_create_audit_log_history: learner+cohort History tabs + org Audit log seed (bulk run 56 w/ reason, system + deleted actor); audit entries append-only so run-once; bulk summary never shows on the cohort tab
- [reference_attempt_review_scenario_command.md](reference_attempt_review_scenario_command.md) — qa_create_attempt_review_scenario: educator quiz attempt review seed (L1 4 Quiz A sittings w/ shuffled served papers, legacy/changed/deleted-item quizzes, L2 2nd org, cohort E/L3, survey); PROTECT on answered questions; security hook trips on dot-k-e-y text

- [reference_cohort_grant_shadows_individual_progress.md](reference_cohort_grant_shadows_individual_progress.md) — cohort registration added on a self-enrolled course hides the learner's progress (cohort wins); re-point the existing CourseProgress to the CCR
- [reference_self_register_like_browser.md](reference_self_register_like_browser.md) — register an existing user like the browser does: self_register(user, get_default_organisation(site), course) -> Learner + registration + CourseProgress; used for functionality-demo-presence-rule


## Recurring requests

**"Re-arm the course_completed event for one more page load"** (Sep 2026, google-analytics-setup,
`qa-learner-a@email.com` pk 69 / DemoDev pk 3). The GA4 pass burns its own fixture: the very GET
under test re-stamps `completed_time`, so the reset is needed once per pass. One-column
`update(completed_time=None)`; explicitly leave `TopicProgress` and `progress_percentage` alone.
It arrived paired with a "and give her a genuinely incomplete course for the withheld-completion
page" clause — which needed **nothing created**, because an existing registration already had a
`CourseProgress` at 0% with zero `TopicProgress` rows. Always enumerate the learner's
registrations and run `outstanding_items()` over each before building a second fixture; the ask
usually says "if she already has one, just tell me the slug". Re-arm with an unsaved shell script that resets that learner's
CourseProgress for the course (completion cleared, percentage recalculated) and deletes its TopicProgress/FormProgress.
See [[reference_rearming_the_finish_page]].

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

The **report QA matrix** is repeatedly extended one fixture at a time as the QA plan finds an
unreachable render branch. Always add a new fixture key + (if the data shape needs it) a new course
key to `qa_create_report_fixtures`, never patch the dev DB by hand, and never `--reset` a cohort the
tester has already archived artifacts from.

The **prod bucket / file-storage QA run** (Aug 2026) has now been set up TWICE. Full
recipe in [[reference_storage_qa_dataset]]. The second pass was almost entirely
verification — the fixtures survive between runs — so ALWAYS inspect first and only
repair the deltas: a report row left staged on the legacy `reports/` prefix, and a
flag count short because `--num-flagged`'s `failing` flavour needs a pass-marked quiz.
Redo the deltas with an unsaved shell script each time.

**"Persona X's password works but login bounces to /accounts/confirm-email/" has now been
reported once** (Eve, better_course_progress_tracking). It is never a password bug: it is a
missing or unverified allauth `EmailAddress`. Fix the seeding command's user helper (so the
next run self-heals) AND backfill the existing rows with a targeted script — do NOT re-run a
whole `qa_create_*` command to fix a login, because it rewrites the progress rows the tester
is mid-assertion on. Prove the fix with the rolled-back POST + negative control from
[[reference_proving_allauth_login_works]]; the negative control reproduces the tester's exact
symptom, which is what confirms the diagnosis. See [[reference_verified_learner_setup]].

The **"put the dev DB into the documented QA starting state" whole-run request** (as opposed to
"seed me one fixture") has now been made for the form_engine-extraction branch. It is a fixed
list of ~11 commands plus a cleanup pass; see
[[reference_form_engine_branch_qa_baseline]]. Two things bite every time:
`qa_reset_learner_progress` zeroes `progress_percentage`, so `recalculate_progress_percentages`
must run LAST; and QA plans list some commands bare that REQUIRE a positional `DemoDev`
([[reference_qa_command_site_arg_styles]]). Run the list each time; no single wrapper command exists.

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
unfixed next time this is asked, use an unsaved shell script that completes forms for the cohort-granted CourseProgress
rows (selected by registration pk) with real QuestionAnswers, a pass/fail score spread, and members left
deliberately un-sat. See [[reference_seeding_form_attempts_around_the_site_bug]].

**"Persona X has no role on org Y, the educator step is blocked" arrived once**
(better_course_progress_tracking, Olive/DemoDev). It was a **false diagnosis**: a bare
guardian `view_cohort` grant already opened the cohort page. Always run the rolled-back
counterfactual (delete the grant, hit the URL, roll back) before claiming credit for
unblocking anything — and check the persona's real password, which is usually their own
email rather than whatever the plan quotes. The standalone grant command written that day
has been deleted; grant inline if a persona genuinely needs it. See
[[reference_organisation_educator_access]].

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
Do each teardown with an unsaved shell script that deletes the named user's run residue, the interest row for the
interest user/course, and the unenrol user/course registration, with the constraint-fixture pk hard-guarded.

**"A previous QA run's fixtures block this run's baseline, delete them"** arrived once
(better-learner-dashboard-course-display, Sep 2026: the whole
`qa_create_dashboard_paging_fixtures` seed). This is now the third teardown ask overall
(single `CourseInterest`, then the signup-run residue, now a whole seeding command's output),
so treat "tear down seed X" as a standing shape. The move that saved the most time: **read the
seeding command's module docstring for the inventory** instead of querying model by model - it
names every slug, email and demo course the seed touches, including the ones outside the
caller's description. Full cascade counts, the PROTECT-driven delete order and the orphaned-Topic
trap in [[reference_dashboard_paging_fixture_teardown]]. Do each teardown with an unsaved shell script that deletes exactly the fixtures that note lists.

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
Make it each time with an unsaved shell script that creates a verified learner with no applications, sittings or registrations.

**"Withdraw the enrolment but do NOT delete the row"** (Sep 2026, google-analytics-setup:
`LearnerCourseRegistration.is_active` -> False for `qa-learner-b@email.com` on
`qa-free-course-self-registration`, DemoDev). **Asked TWICE now** — same branch, same user, same
course, same reg pk `0d04c36a-bb98-4252-b615-5ef0c533347d` (the 2nd run found it back at
`is_active=True`, so the tester re-enrols in the browser between GA4 passes and needs it flipped
again). It stays a one-column `update()` in an unsaved shell script on every run.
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
- [reference_bulk_threshold_learners.md](reference_bulk_threshold_learners.md) — push demodev past BULK_BACKGROUND_THRESHOLD: use `qa_create_bulk_learners --count N` (pending default; qa.bgNNN 90 pending exist); old qa_bulk_001..210 script
- [reference_reading_setup_email_links.md](reference_reading_setup_email_links.md) — Setup-email URL: sent OutboundEmail payloads are scrubbed, read Mailpit :8025; mint a link with allauth default_token_generator without sending

- Dev TIME_ZONE is UTC, so `timezone.localdate()` can lag the Africa/Johannesburg site date by a day (after 22:00 UTC). When a request says "today" in the site zone, compute it with `datetime.now(ZoneInfo('Africa/Johannesburg')).date()`.
- [reference_retire_walkthrough_scenario_command.md](reference_retire_walkthrough_scenario_command.md) — qa_create_retire_walkthrough_scenario: pre-retirement seed (qa-retire-a/b fresh, QA Retire Cohort qa-cohort-1/2 scored quiz sittings); same cohort name as qa_create_retired_content_scenario — stale qa.retire.a/b residue + PROTECTed show-end-with-topic reg (deactivated, not deleted)
- [reference_mark_moderation_scenario_command.md](reference_mark_moderation_scenario_command.md) — qa_create_mark_moderation_scenario: Quiz M failing/passing learners + mark_moderator/question viewer; empty-DB bootstrap order with attempt review seed
- Minimum-learning-time unlock (qa-minimum-learning-time, Dec 2026): the player's lock is ONLY `TopicProgress.complete_time` (get_content_status); the minimum gates the Mark-complete button, not the outline. `qa_set_item_completion` does not touch `learning_seconds`, so follow it with a `TopicProgress._base_manager.filter(pk=...).update(learning_seconds=<topic_minimum_seconds>)` so `completion_shortfall` is None. Check reachability with `get_course_index(user, course, can_access_content=True)`, not a GET (a GET creates a TopicProgress on the target).
- [reference_moving_a_learner_between_organisations.md](reference_moving_a_learner_between_organisations.md) — show an existing learner under another org: queryset.update the Learner row's organisation (progress follows the Learner pk); a 2nd Learner row means empty progress; learner page/Courses tab URLs
- [reference_autoexit_answers_course_qa.md](reference_autoexit_answers_course_qa.md) — AutoExit triggers (no 'inactivity'), building non-quiz sittings with a file-upload answer via seeded_courses helpers, can() location
- qa_create_bulk_learners without `--org` writes to the default organisation (`demodev`), not Your Brand: pass `--org your-brand` when the tester works there
