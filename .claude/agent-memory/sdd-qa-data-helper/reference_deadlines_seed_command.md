---
name: reference-deadlines-seed-command
description: qa_create_deadlines_seed builds the deadlines-1 frontend QA §0.3 seed (tz config, QA Deadlines Org/Cohort, 4 qa_deadline_* learners with back-dated CourseProgress.created_at)
metadata:
  type: reference
---

`uv run python manage.py qa_create_deadlines_seed [--site-name DemoDev]`
(`freedom_ls/qa_helpers/management/commands/qa_create_deadlines_seed.py`, dev_tooling test alongside).

- Run `content_save demo_content DemoDev` FIRST; the command refuses if the parts course's due
  defaults differ. Item titles in the DB are "What to Expect", "Key Ideas", "Course Feedback"
  (the QA plan writes them lower-case / "Feedback").
- The plan's "plain course" `Functionality Demo - End With Topic` is really titled
  `Functionality Demo - show end with Topic`, slug `functionality-demo-show-end-with-topic`.
- "Reg" date = `CourseProgress.created_at` (auto_now_add) -> back-date with
  `queryset.update(created_at=...)`. Solo = now-100d, so it drifts each re-run.
- Fresh learner's registration + record are deleted and rebuilt every run (new pks each time).
- Registrations mint CourseProgress via `transaction.on_commit`: fires in a shell/command, NEVER in
  a pytest transaction -> tests must build records with `CourseProgressFactory`.
- Leaves `qa_deadline_cohort2@email.com` (an extra cohort member from a QA run) alone.
- Admin app labels: `freedom_ls_learner_progress/courseprogress`,
  `freedom_ls_site_aware_models/sitetimezoneconfig`,
  `freedom_ls_learner_management/cohortcourseregistration`.


## qa_deadline_timelimit@email.com (deadlines-2, Nov 2026) -- NOT built by the seed
Time limit past (content 90d, record now-100d) but every item overridden FIXED today+60, no config
rows (policy = settings defaults). Asked for at least twice. No kept command builds it: make it on the spot
with an unsaved `manage.py shell` script that imports the seed's helpers and wipes only this account's
records/registrations/overrides, then rebuilds it (also back-date LearnerCourseRegistration.registered_at,
which the resolver does not read). Don't touch CourseDeadlineConfig: a course-wide parts row (mark_overdue=on)
the tester made in the UI is shared by all 6 qa_deadline_* parts learners -- report it, don't delete it.
Summary/Going Deeper have no due default, so no override.

## Add-on attempts asked for on top of the seed (deadlines-2, Nov 2026)
Make these with an unsaved shell script right after the seed. Check that neither record has a CourseFormAttempt yet.
- cohort/parts: one COMPLETED Knowledge Check at 2/3 (fails the 80 pass mark) via
  `qa_create_report_cohort._complete_attempt(rec, form, item, site, qs, opts, {qs[2].order}, 0, start, end)`.
  Its `complete()` recalculates the record: the seed's Welcome TopicProgress is written with
  `_base_manager.create` (no recalc), so the stored 0% jumps to 14% (1/7). Report that move.
  Result: KC scores {score 2, max 3}, 3 QuestionAnswers, record 0 -> 14.
- solo/plain: the only form on `functionality-demo-show-end-with-topic` is the survey
  "Course Feedback Survey" (CATEGORY_VALUE_SUM), player index 3; open sitting via the seed's `_open_attempt`
  (survey open, 0 answers).
- Solo may already hold an unrelated completed KC FormProgress on its PARTS record (tester's own) -- leave it.
- The tester's browser edits records between your inspect and your write (cohort record's
  completed_time appeared mid-task): snapshot immediately before writing, not at inspect time.

## Parts-course player order (gotcha, Nov 2026)
Viewable order: 1 Welcome, 2 What to Expect, 3 Key Ideas, 4 Going Deeper (topic), 5 Knowledge Check
(form), 6 Summary, 7 Course Feedback (form). Completing only the first THREE topics unlocks Going
Deeper, NOT Knowledge Check -- a caller asked for that and assumed KC came 4th. Flag it; do not add
a fourth completion unasked. Complete topics like the player does: `TopicProgress.objects.get_or_create(
course_progress=, collection_item=, defaults={site_id, topic})`, then set complete_time + save() (signal
recalcs; 3/7 = 43%). Verify unlock with `_fetch_player_progress_maps` + `get_content_status` in
learner_interface/utils.py. CourseProgress has `learner` (not `user`); user = cp.learner.user.

## Extra data for §0.3 items 3-5 of the learner-interface-deadlines frontend QA (Nov 2026)
No kept command builds it. Make it on the spot with an unsaved shell script after the seed:
- a Today override (fresh / What to Expect, FIXED site-today 23:59);
- a `QA Long Deadline Titles` course (slug qa-long-deadline-titles, org QA Deadlines Org via course.organisations M2M ->
  single_organisation() drives the dashboard byline, fresh registered);
- delete ALL Site/Org/CourseDeadlineConfig rows (the plan demands zero; the seed's Cohort config (1) and
  LearnerCourseRegistration configs (3) stay -- they are the §0.3-item-2 policies).
LearnerCourseRegistration FK is `course` (not `collection`). The DB was not empty on a rebuild; the seed cleaned the residue.

## Band states for §1.2.5 / §1.3.1 / §1.3.5 (Nov 2026)
No kept command builds the whole set. Use `qa_set_item_completion` (below) plus an unsaved shell script. States asked for:
A restored: 3 topics + passed KC + Course Feedback; B solo: 5 topics + the seed's open KC answered correctly and
completed; C fresh registered on the plain course. Print every created pk. Assert no prior attempt on A's forms, so
run only after the seed. Never touch fresh's parts record.
- **Plan error (§1.3.1)**: solo/parts' content time limit (90d from created_at now-100d = ~Oct 24) is
  ALSO a missed deadline, earlier than Course Feedback (yesterday), so the band reads "Missed deadline
  Course <date>", not "Course Feedback ... Closes ...". `card_deadline_line` adds the time limit even
  with end_course_access=off. Report it; don't paper over it unasked (fix would be a course-wide
  FIXED LearnerDeadlineOverride >= today on solo/parts).
- Course Feedback (item 7) needs Summary (item 6) COMPLETE to be READY; the caller asked for Going
  Deeper too. KC is QUIZ pass 80 -> answer correct options or it stays FAILED and blocks item 6.
- Factories need `site=<Site>`, not `site_id=` (NotNull on formprogress.site_id).
- Course `completed_time` is only set by the finish view (learner_interface/views.py ~2156).
- The fix callers asked for, 4+ times: course-wide FIXED override site-today+30 on solo/parts via the
  seed's `_fixed_override(cp, cp.site, _local_today()+30d)` -> band "Missed deadline Course Feedback
  2 Nov Closes 5 Nov", next = Course. The seed strips it on every run. Offer it up front, and offer Going Deeper + Summary too.
- §1.3.5 (fresh completes the plain course): 6 topics + survey answered + CP.completed_time; card lands under
  "Learning history", no band. If the tester already opened item 1, its TopicProgress pre-exists (no
  complete_time) -- get_or_create, and report it as modified, not created.
- §5.5 cleanup: the long-titles course is PROTECTed by fresh's registration + record
  and its placements are generic-FK (no cascade from Course): delete CP -> registration -> placements
  -> topics (slug qa-long-deadline-*) -> course, THEN re-run the seed (it strips every override,
  completion and sitting, and wipes all of fresh's registrations incl. the plain course). Seed pks for
  overrides/configs/attempts change on every run.

## Kept commands that cover most re-arming (all `--site-name`, default DemoDev)
- `qa_course_deadline_config --course-slug S --action add|delete [--mark-overdue off ...]`
- `qa_set_item_completion --learner E --course-slug S --item "Title" (repeatable) --action complete|undo [--finish-course]`
  Forms: answers every correct option + complete(); undo DELETES every FormProgress for that form on the
  record, including the seed's open KC attempt on solo -> after undo on solo, re-open it with the seed's
  `_open_attempt(cp, _item_titled(course,"Knowledge Check"), cp.site)` or re-run the seed.
  It does NOT set started_at.
- `qa_reset_learner_progress --learner qa_deadline_fresh@email.com --course-slug functionality-demo-course-parts --include-topics`
  resets fresh/parts to 0% (keeps overrides + other registrations).
- Fresh on plain: seed's `_individual_registration` + `_record_for` in a shell.
Results seen: restored all 7 -> 100%, completed_time None (app does NOT auto-stamp; card stays "In progress");
solo 86% (not Course Feedback), band "Missed deadline Course 30 Oct" (time-limit plan error above) -- reported, fix offered, not applied unasked.
Full baseline restore = seed, then fresh on plain via `_individual_registration(fresh, plain, site)` +
`_record_for(fresh, plain, site, learner_registration=reg)` in a shell. The seed strips the solo/parts course-wide
override (re-made 4 after removing 5). LearnerDeadlineOverride fields: collection_item (NULL = course-wide), kind, due_date, due_time, course_progress.
Verify with django.test.Client(HTTP_HOST="127.0.0.1") + force_login + regex-stripped HTML of "/" and
"/courses/<slug>/<n>/"; DemoDev domain is 127.0.0.1:8000, set settings.ALLOWED_HOSTS=["*"] in-shell.
GOTCHA: a test-client GET of /courses/<slug>/<n>/ creates an open TopicProgress for that item (the player creates one on view).
Probe player URLs only for items that are already complete, or report the row the probe created.
Late learner (3 topics + KC submitted): `qa_set_item_completion` on solo with Welcome, What to Expect, Key Ideas, Knowledge Check -> 57% (4/7);
band reads "Missed deadline Course 30 Oct", Course Feedback stays BLOCKED until Going Deeper + Summary are done (band ignores
reachability: `_missed_and_next` takes the earliest unfinished due_at). With Going Deeper + Summary -> 86%, Course Feedback READY.
The seed's CF due date was fixed 2026-11-08 (not re-dated per run), so "yesterday / closes in 2 days" in the plan drifts.

## Course-wide mark_overdue=off row on the parts course (Nov 2026)
Make it with `qa_course_deadline_config --course-slug functionality-demo-course-parts --action add --mark-overdue off`
(or `CourseDeadlineConfigFactory(course=c, site=c.site, mark_overdue='off')`) to prove the fresh learner's past-due Welcome
reads UPCOMING not MISSED. Model defaults are 'inherit' (resolve to settings: close/end_access off, grace 0) -- "defaults" means
inherit, not explicit 'off'. Verify via scratch script: get_deadline_policy().resolve(cp) + course_deadlines_for([cp])
+ get_course_index(...) + _item_rows -> row['deadline_tier']. Shared by all 4 qa_deadline_* parts learners.
Delete: `qa_course_deadline_config --site-name DemoDev --course-slug functionality-demo-course-parts --action delete`.

## Undoing the long-titles extras without re-running the seed (Nov 2026)
Targeted removal: fresh's today LDO, then long course in order
CP -> LearnerCourseRegistration -> ContentCollectionItem (collection_type=Course, collection_id) ->
Topics (slug qa-long-deadline-titles-*) -> Course (cascades 1 Course_organisations row).
ContentCollectionItem's generic child accessor is `.child`, not `.child_object`.

## Course-layer-only learner for the set-a-deadline-policy manual run (Dec 2026)
Thandiwe Nkosi (thandiwe.nkosi@example.com, pw = email), default org "DemoDev", solo LearnerCourseRegistration
on parts, Welcome completed (14%), started_at set by hand. Built in a shell with the seed's `_ensure_user` / `_learner` /
`_individual_registration` / `_record_for`, then `qa_set_item_completion --item Welcome`. Also deleted every
CourseDeadlineConfig on DemoDev (the run adds the parts one in the admin). Resolver import:
`freedom_ls.deadlines.loader.get_deadline_policy` (not .policy).

## Deadline reminder educators (deadlines-5, Dec 2026)
Cohort + org educators for the missed-deadline notifications come from `qa_create_single_org_educator`:
`--site DemoDev --organisation-slug qa-deadlines-org --email qa_deadline_educator@email.com --password <email>
--cohort-name "QA Deadlines Cohort"` (cohort_admin) and the same without `--cohort-name` for
qa_deadline_org_educator@email.com (organisation_admin). The StaffMember row appears automatically on grant.
All qa_deadline_* learners (except none, who has no Learner row) are in QA Deadlines Org, so the org educator is
educators_of every one of them; the cohort notification path uses through_organisation_and_site=False, so only the
cohort educator gets that one.

## Realistic names for the set-a-deadline-policy manual (Dec 14 2026)
After seed + qa_apply_persona_map: cohort learner (user pk 75) -> lerato.molefe@yourbrand.test / Lerato Molefe /
manual-pass-2026 via `apply_persona(Persona(...), set())` from qa_apply_persona_map (an empty renamed set means it
never deletes a clash; check the clash yourself first). It replaces the EmailAddress row (new pk). Cohort -> "Intake
February 2027", org "QA Deadlines Org" -> "Your Brand" (slug stays qa-deadlines-org). No CourseDeadlineConfig existed.
The seed's CohortDeadlineConfig (end_course_access=on, after_access_ended=outline_and_results) overrides the course
layer for this learner: tell the caller.
