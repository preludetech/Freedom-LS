# Research: codebase (what the retire-walkthrough seed fix touches, reuses or conflicts with)

Paths: `W12` = /home/sheena/workspace/lms/freedom-ls-worktrees/user-manual-bugs-render-2026-12-13 (read only).
`MAIN` = this worktree. All line numbers are in the file named.

## 1. Bottom line

The 12-13 branch's version of `qa_create_retire_walkthrough_scenario` (spec R9, plan slice 17) fixes bug 2 (emails) and
bug 3 (organisation) and half of bug 1's names. It does **not** retire anything, so bug 1 is the whole of this
spec's real work. Nothing in either seed ever sets `retired_at`.

| Bug | On MAIN now | In W12 | Left for this spec |
| --- | --- | --- | --- |
| 1a. Retires nothing | no | no. Module docstring (lines 1-29) and `command()` (lines 214-256) never stamp a retirement. Quiz "retired rows" are handled only if they are already retired (`_sit_quiz_before_retirement`, see section 3) | **All of it**: a retired course, topic and quiz question (with its options) that learners worked on first |
| 1b. Placeholder names | cohort "QA Retire Cohort", users "Cohort 1/2", "Retire A/B" | cohort "Warehouse Induction Retire Review" (`COHORT_NAME`, line 71); Zodwa Mthembu, Hugo Lambert (`FRESH_LEARNERS`, lines 85-88), Yusuf Karim, Ingrid Olsen (`COHORT_LEARNERS`, lines 101-125) | Leftover "Retire A/B" members, see section 5. Names may need to change to what the manual page uses (section 6) |
| 2. Emails | `qa-cohort-1@example.com` etc. (MAIN seed lines 70-87) | all four are `first.last@yourbrand.test`, password equals email; created directly under their final identity, so no persona-map line is needed (`.claude/user-docs/personas.md` in W12 has none for them, and none is needed) | nothing, unless names change |
| 3. Organisation | `qa_create_retired_content_scenario._get_or_create_cohort` -> `seed_organisation(site, None)` -> default org DemoDev (MAIN retired_content line 261) | `ensure_your_brand_organisation(site)` (line 223); cohort found by name+site+organisation (lines 151-159); fresh learners registered with `organisation=organisation` (line 171); cohort members take `cohort.organisation` through `_add_member` | the switcher still reads DemoDev for ada, see section 7 |

W12 also changed `.claude/user-docs/personas.md` (removed old `qa-*@example.com` lines, 18 lines now) and added
`freedom_ls/qa_helpers/question_versions.py`, `freedom_ls/qa_helpers/tests/seed_identity.py`,
`freedom_ls/qa_helpers/tests/management/commands/test_qa_create_retire_walkthrough_scenario.py` and
`test_seeds_with_persona_map.py`. None of these exist on MAIN except `your_brand.py` and `tests/test_your_brand.py`
(which came in with `qa_create_question_access_scenario`). MAIN has no test at all for either retire seed
(grep of `**/tests/**` for `retire_walkthrough|retired_content_scenario` finds nothing).

W12 does **not** touch `qa_create_retired_content_scenario.py` (plan slice 17, "is not changed"). Its copy is the
same as MAIN's: cohort "QA Retire Cohort" (line 76), `qa.retire.a/b@example.com` (lines 101, 111), default org
(line 261). The W12 walkthrough imports only helpers from it (lines 59-67): `PARTS_COURSE_SLUG`, `QUIZ_COURSE_SLUG`,
`QuizOverrides`, `_complete_topic`, `_course`, `_placements`, `_sit_quiz_before_retirement`. It no longer imports
`_get_or_create_cohort`, so on a fresh DB the walkthrough leaves no "Retire A/B". The "leftover members" bug only
happens when `qa_create_retired_content_scenario` is also run (or on a DB with old rows), see section 5.

## 2. How retirement works in FLS

- **Column.** `BaseContent.retired_at` (`freedom_ls/content_base/models.py:64`, nullable, indexed) and `is_retired`
  (line 77). `RetirableManager.not_retired()` (lines 22-29) filters it; the default manager filters nothing. Rows that
  carry it: Course, CoursePart, Topic, Activity, Article, Form, FormPage, FormContent, FormQuestion, QuestionOption,
  CourseCategory, File (`RETIRABLE_MODELS`, `content_engine/management/commands/content_save.py:130-143`).
  `FormQuestion`/`QuestionOption`/`FormPage` have their own `retired_at` (`form_engine/models.py:522`, `is_retired` 548).
- **Only `content_save` retires.** `_retire_missing` (content_save.py:2040-2050) stamps `retired_at=run_time,
  updated_at=run_time` on every live row of the site not seen in the source, one stamp for the whole run, using
  `_base_manager.filter(...).update(...)`. `save_with_uuid` (line 480) sets `retired_at = None` on every row it
  finds, which is the un-retire. `save_content_to_db(..., retire_missing=True)` is the entry; the CLI always passes it
  (line 2546). A run that would retire a course is refused unless `allow_course_retire=True` (lines 1572-1586,
  2099-2130). After the sweep it sends `course_retirement_changed` for every course whose child or part changed
  (lines 2131-2134, helper 236-250), and `mark_dropped_questions` (1132-1156) separately sets
  `FormQuestion.dropped_from_source_at` for questions missing from a loaded form's files and sends
  `form_questions_dropped`.
- **Progress handler.** `course_retirement_changed` -> `learner_progress/signals.py:287-301`
  `recalculate_course_progress_on_retirement_change` -> `_recalculate_course_records` (251-266), which **returns
  without writing when the fresh course has nothing completable** (so a fully retired course keeps the stored
  percentages from before retirement). Live course with a retired topic: records are recalculated against the shorter
  path (the "1 of 6 items" figure).
- **Retired quiz question.** Not a separate mechanism: the question row (and its options) get `retired_at`.
  New sittings are served only `not_retired()` questions on non-retired pages (`form_engine/queries.py:107-108`).
  A sitting served before retirement keeps its served paper and answers (the paper-version badge reads
  `question.is_retired`, `educator_interface/panels/common/badges.py:72`: "Version N · Retired").
  `FormQuestionVersion` (saved by `save_question_version`, `form_engine/models.py:720`; `content_save` calls it in
  `save_form_question`, line 1128) is created when demo content is loaded, so a question has Version 1 already; W12's
  `qa_helpers/question_versions.py:11-19` `save_missing_question_versions(form)` fills any gap but the retire seed
  does not call it.
- **Existing precedent for writing `retired_at` directly.** `qa_create_retired_content_scenario._sit_quiz_before_retirement`
  (lines 206-257) un-retires the form's pages, questions and options inside `transaction.atomic()`, completes the
  sitting through the app's own `complete()`, then restores each original `retired_at` with `queryset.update(...)`
  (`_retired_rows`, 183-203). The qa-data-helper memory notes the same recipe for a whole course:
  `Course._base_manager.filter(pk=...).update(retired_at=now, updated_at=now)` then
  `course_retirement_changed.send(sender=Course, site=..., course=...)` from `content_engine.signals`
  (`.claude/agent-memory/sdd-qa-data-helper/reference_backdated_completion_before_retirement.md`, lines 20-22).
- **Retired course keeps its children's live-ness for the report.** A retired course's children are retired too
  (stamped in the same run). `_retired_before(course, cutoff)` (`reports/indexes.py:283-310`) counts an item as "already
  out" only if its (or its part's) `retired_at` is strictly **less than** the course's `retired_at`. So a seed that
  stamps the course and its children with one identical time keeps all items counted ("2 of 7 items as when retired");
  a topic stamped earlier than the course is excluded. This is why "Progress as of <date>" and item counts work.

## 3. What the educator pages decide "Retired" from

All read `retired_at` / `is_retired` on the row; none uses a seed-specific field.

- Shared badge: `retired_badge(retired_at)` -> `StatusBadge("muted", "Retired")`
  (`educator_interface/panels/common/badges.py:39-43`). Used by `panels/course/data_tables.py:143`,
  `panels/course/instance_view.py:51`, `panels/learner/data_table_panels.py:144` (learner's Courses tab),
  `templatetags/educator_tags.py:92` (`course` badge for Cohorts page, Learners list, Registrations),
  `panels/course/content_preview.py:140-211` (retired parts/topics/questions/options in preview).
  `panels/learner/panels.py:235` hides Restart course when `course.is_retired`.
- Cohort **Report** tab: template `educator_interface/templates/educator_interface/panels/cohort_report_body_region.html:56`
  ("Progress as of <date>" shown when `section.retired_at`). Data from `reports/gather.py`: section `retired`/`retired_at`
  (lines 824-825); topic/quiz "Last item completed" retired flag via `_latest_completion(..., retired_item_ids)`
  (344-369, 735-756); quiz columns (699-714); **Quiz confusions** question/option retired flags
  (`form_engine/queries.py:238-247` option `is_retired`, `question_retired=question.is_retired`; `gather.py:674`).
  Index: `reports/indexes.py` `retired_item_ids_by_course` (356-358), `uncounted_item_ids_by_course` (359-365, section 2).
  Flags on a retired course are suppressed (`gather.py:1688-1690`).
- Learner-facing: `course_access/backends.py:436` refuses a retired course; `:541-542` drops it from lists.

Data each badge needs (the "learners did some work before retirement" rule):

| Badge | Rows needed before the retire step |
| --- | --- |
| Retired topic in Last item completed, "N of M" item drop | `LearnerCourseRegistration`/`CohortCourseRegistration` -> `CourseProgress`; `TopicProgress(course_progress, collection_item, complete_time)` for that topic, saved so the post_save receiver recalculates (`_complete_topic`, retired_content_scenario.py:152-162) |
| Retired course heading + "Progress as of" + Registrations/Courses-tab badge | an active registration; `CourseProgress` with some topics complete (stored percentage survives because `_recalculate_course_records` skips an empty path); then course and all children stamped with the **same** `retired_at`, then `course_retirement_changed` |
| Retired question and options in Quiz confusions | a **completed, served** `FormProgress` of the quiz with `QuestionAnswer` rows (`selected_options`) on the question, sat via the app's `complete()` so `served_paper`, `asked` and scores exist (`_sit_quiz_before_retirement`, 206-257). Wrong answers are what populate Quiz confusions: "Green" on sky question (`6101eb66-...`, options Blue/Green/Purple, `demo_content/functionality_demo_shuffled_quiz/2. quiz/2. the sky.yaml:8-19`). Then the question and its three options stamped `retired_at` |
| Paper "Version 1 · Retired" | the question has a `FormQuestionVersion` (exists after content load) |

The current W12 constants already point at these: `MOON_QUESTION_ID a10c7751-...`, `SKY_QUESTION_ID 6101eb66-...`,
`QUIZ_ID e8106459-...`, `WHAT_TO_EXPECT_ID bf056825-...` (the "What to Expect" topic), course slugs
`functionality-demo-course-parts` and `functionality-demo-shuffled-quiz` (lines 73-82). Retired course candidate:
`functionality-demo-show-end-with-topic` (`demo_content/functionality_demo_end_with_topic/course.md:8`, uuid
`3ff21a03-9d76-4700-bac9-46401a4429d2`, 7 items: topics 1,2,5,6,7,8 plus the survey form "Course Feedback Survey"
`7ed91f7d-...`). In W12 its **title** is now "Receiving Goods Basics" (course.md:10; R8 renamed demo titles, slugs kept).
Do not find anything by title; use slug and uuid (W12 rule R9).

## 4. Does the 12-13 seed retire anything? Exact status

No. `command()` (W12 lines 214-256) creates learners, cohort, registrations, topic completions and sittings, nothing
more. `_sit_quiz_before_retirement` only copes with rows that someone already retired. On a fresh DB, after
`content_save`, no demo row is retired (the content is all present), so none of the three items exists. The idea's
Observed text is correct against W12. The qa-data-helper memory
(`reference_backdated_completion_before_retirement.md:8-13`) confirms the trap: a later `content_save` of the whole demo
tree un-retires anything stamped, because `show-end-with-topic` is still in `demo_content/`. So the retire step must
run in the seed after everything and cannot assume it survives a reload.

Two ways to retire, for the spec to choose:

1. **Direct stamp, like the existing precedent.** `queryset.update(retired_at=t, updated_at=t)` on the course, its
   placed topics/form(s) (stamp children with the course's own `t`, so `_retired_before` keeps them counted), the "What to
   Expect" topic, the sky question and its options; then send `course_retirement_changed` for the two changed courses.
   Idempotent: skip rows whose `retired_at` is already set. Uses only `_base_manager` (retired rows are hidden from
   `objects` only for `.not_retired()` callers, but `Course.objects` still returns them; existing code uses
   `_base_manager` for explicitness).
2. **Run the real `save_content_to_db(retire_missing=True)`** on a copy of demo content with those files removed. Faithful
   but heavy: needs a committed git tree unless `settings.DEBUG` (`check_committed`, content_save.py:2309-2396),
   retires every other course unless `allow_course_retire=True`, and `retire_missing` would sweep the whole site. Not
   recommended for a seed.

Constraint either way: the scored sittings and topic completions must be written before the stamp, because
`course_progress_for` / `viewable_collection_items()` return only live items (memory note lines 20-22). The existing
`_sit_quiz_before_retirement` already handles a form that is part-retired; once the sitting is done and the stamp is
applied, a **second run** must still pass: `_retired_rows` + `complete()` return the existing completed sitting
(`latest_attempt`, lines 215-217) so it is idempotent, but `_placement()` (W12 lines 128-133) uses `_placements`
(`_base_manager`) so it finds retired topics too, which is good.

## 5. Leftover members "Retire A" / "Retire B"

They come only from `qa_create_retired_content_scenario` (`LEARNERS`, lines 98-116: names "Retire" + "A"/"B", emails
`qa.retire.a/b@example.com`; cohort "QA Retire Cohort" in the default org, line 76/260-267). It also registers the cohort
on the retired `show-end-with-topic` course (line 290-293) and says in its docstring the demo content must already have
"some of it already retired", which a fresh DB does not. The W12 walkthrough no longer shares that cohort, so the
walkthrough alone leaves no Retire A/B on a fresh DB. They persist on an old DB, and the qa-data-helper memory
(`reference_retire_walkthrough_scenario_command.md:19-23`) records that the old registration is PROTECTed by the
learners' `CourseProgress`, so it cannot be deleted (it was deactivated instead). Spec options:
(a) make `qa_create_retired_content_scenario` a thin wrapper that reuses the same new retire step and Your Brand people
(the answers file says this spec fixes both commands), or (b) keep it separate and only fix its identity. It is
imported by the walkthrough (so edits to its names/constants break the W12 test imports at
`test_qa_create_retire_walkthrough_scenario.py:53-56`). It is not in `test_seeds_with_persona_map.py` SEEDS (line 46-71).

## 6. The retire-content flow and what each capture needs

`.claude/user-docs/flows.md:144-160` (identical on MAIN and W12): Seed `qa_create_retire_walkthrough_scenario`;
Start `/educator/learners`; personas `author | author | none | none` and `ada | educator | demodev@email.com |
demodev@email.com | DemoDev Admin`; actors `author -> author/retire-course-content.md`, `ada ->
educator/spot-retired-content.md`; Uses `ada | open-a-cohort-report`. No persona-map line is needed for the learners.

- `docs/user_manual/author/retire-course-content.md` has **no browser steps** (`url_paths: []`, no Steps section, two
  images that are the educator page's `educator-spot-retired-content-02/03.png`). The author does not retire anything in the
  browser, so the seed does not need to leave something un-retired for the author.
- `docs/user_manual/educator/spot-retired-content.md` (9 steps, MAIN copy captured at 2faf5ef82) needs on screen:
  step 2 Course Parts table with "What to Expect" Retired and learner at "1 of 6 items"; step 3 retired course table
  with "Progress as of 14 Dec 2026", "2 of the course's 7 items", every Last item Retired; step 4 Quiz confusions with the
  sky question, options Blue and Green Retired, **Green x2** (needs two learners answering Green; W12 has only Yusuf
  Karim wrong, Ingrid all correct, so it shows Green x1); steps 5-6 Learners page with a Retired course badge and a
  learner at 29% progress; step 7 Registrations panel with **three** courses via a cohort, one Retired and Active, two live
  (one above, one below the retired row); step 8-9 Courses tab with Restart course on the live rows and none on the
  retired row. It names the cohort "Intake January 2028" and learner "Noah Jacobs", and `research_ux_patterns.md`
  (this spec dir) asks for 4-6 varied learners with mixed progress (finished, half, not started). W12's data
  (2 cohort learners + 2 individually registered, cohort on 2 courses only) does not give three registered courses or a
  mixed-progress cohort. The page will need re-capturing against whatever names the seed settles on, so name choice is
  a spec decision (rename W12's people, or keep them and let the page follow).

## 7. DemoDev vs Your Brand in the switcher

- Switcher options come from `EDUCATOR_SCOPE.accessible_to = organisations_accessible_to`
  (`educator_interface/scoping.py:68-81`). For a superuser it is `Organisation.objects.all().order_by("name")`
  (`learner_management/queries.py:683-685`). `demodev@email.com` is a superuser (qa-data-helper memory line 24), so
  ada **can** see Your Brand; there is no permission gap.
- The bare `/educator/` root (`educator_interface/views.py:75`, framework `scope_root_view`,
  `.venv/.../panel_framework/views.py:1754-1760`) redirects to the session's remembered slug if reachable, else
  `accessible[0]`, which is the first by name. "DemoDev" sorts before "Harbour College", "Northwind Logistics" and
  "Your Brand", so a **fresh session lands in DemoDev** even though the seed's data is in Your Brand. That is
  exactly the observed symptom; with W12's seed the cohort is in Your Brand but the switcher label would still read DemoDev
  until ada picks Your Brand or the Start URL names it.
- The label and tile come from `organisation_mark_url` (`scoping.py:41-49`): `profile_logo`, else `logo`, else initials.
  `ensure_your_brand_organisation` (`qa_helpers/your_brand.py:22-35`) sets all logos from
  `qa_helpers/fixtures/your-brand-*.png` only when empty, slug pinned to `your-brand`, so the tile is the logo once ada is in it.
- Fix options for the spec: set Start to `/educator/organisations/your-brand/learners` (other flows already use
  `/educator/organisations/<slug>/...` starts, e.g. flows.md lines 228, 244; many use the bare `/educator/learners`, line 149, 167,
  182, which has the same landing-in-DemoDev issue and relies on whatever remembered-session state the run has);
  or have the seed/after-seed make ada's remembered organisation Your Brand (session is per browser, so not seedable);
  or go through the switcher in the first step. That is a user-docs concern, not seed code. The config's `Example
  organisation` line is `.claude/user-docs/config.md:109-110` ("Your Brand | a flow's seed calls
  `ensure_your_brand_organisation` ...").
- Other detail: ada's display name comes from the persona map (`demodev@email.com | ... | Amara Okafor`,
  personas.md line 8), applied by `qa_apply_persona_map` (After seed, config.md:106-107). The manual page's example-data rule
  is `/home/sheena/workspace/control_plane_plugins/plugins/user-docs/resources/page_standard.md:259-279` (realistic names, no
  "QA"/"Test"/numbered placeholders, example organisation with logo).

## 8. Reusable pieces and tests

Reuse (all on W12 or MAIN already):
- `ensure_your_brand_organisation(site)` (`qa_helpers/your_brand.py`), `ensure_organisation` (`organisations/utils.py:42-63`).
- Multiselect helpers in `qa_create_multiselect_quiz_scoring.py`: `_get_site` (127), `_get_or_create_user` (137, password =
  email), `_register(..., organisation=)` (264, kwarg added by W12), `_record_for` (293), `_complete_quiz_attempt` (306),
  `_register_cohort` (367), `_add_member` (374, uses `cohort.organisation`). Shared by up to ~19 importers: never change
  a default (W12 plan lines 854-857).
- From retired_content_scenario: `_complete_topic`, `_placements`, `_course`, `_sit_quiz_before_retirement`.
- `qa_set_item_completion` (retire-aware docs at its line 17, `--completed-at`, `--course-progress`) and the memory script
  `.claude/agent-memory/sdd-qa-data-helper/qa_backdate_completions_on_retired_course_script.py` show how to back-date and
  re-stamp. To make "retired 14 Dec 2026" a plausible date the seed can pass its own `t` to the stamp.
- Seed option: `seed_site_name_option` (`qa_helpers/seed_defaults.py`), `seed_organisation(site, slug)` (51-59).

Tests / conventions (W12):
- Per-seed test `qa_helpers/tests/management/commands/test_<seed>.py`, `pytestmark = pytest.mark.dev_tooling`, skip
  if `freedom_ls.qa_helpers` not installed, `qa_site` fixture renames the current Site to "DemoDev", factories build a
  minimal demo tree by the constants' uuids (`_build_course_content`, test file lines 90-116), `@pytest.mark.django_db(transaction=True)`
  because `complete()` uses commit hooks (line 127), runs the seed **twice** (`seeded_site`, 119-124). Asserts: one
  row per person/cohort/sitting; data in Your Brand (`YOUR_BRAND_SLUG`); `identities_that_read_as_test_data(users, cohorts)
  == []` from `qa_helpers/tests/seed_identity.py` (pattern `QA|qa\.test|qa_|qa-`).
- A fixture-built test course must also add what the new retire step needs: the retired course (slug
  `functionality-demo-show-end-with-topic`, items by uuid), the survey/quiz with the sky question's options, a
  `FormQuestionVersion` if the version badge is asserted, and assertions that after the second run `retired_at` is
  set on the course, topic, question and options and the CourseProgress percentage did not reset to 0.
- `test_seeds_with_persona_map.py` runs every seed twice over `loaded_demo_content` and the persona map, `fls_internal`
  marker; it already lists `qa_create_retire_walkthrough_scenario` (line 56). It would now also exercise the retire step on
  real demo content, so retirement of `show-end-with-topic` must not break other seeds that run after it in the same list
  (`SEEDS` order, lines 46-71: deadlines, audit log, force delete, content preview, structure variants, question access).
  `qa_create_course_content_preview` and `qa_create_course_structure_variants` read demo courses by slug, check them for
  `show-end-with-topic` use before retiring it.
- No test exists on MAIN for the retire seeds; adding one is part of rebasing onto W12 (its test file already exists there).

## 9. Conflicts and rebase notes

- File-level conflicts: this spec edits `qa_create_retire_walkthrough_scenario.py` and `qa_create_retired_content_scenario.py`,
  both rewritten in W12 (the first) or shared with it (the second, unchanged there). Expect a conflict on the first file if
  work starts on MAIN's copy; start from W12's version (rebase or cherry-pick after W12 lands on main).
- `.claude/user-docs/personas.md` and `flows.md` also changed on W12; any new persona line here must be added on top of W12's.
- Spec 12-13 drops this seed from its item 8 list (answers.md), so no overlap in `spec_dd`. W12's `todo.md:42` still has
  an open item "Decide whether retire-content needs /user-docs:document_flow" that this spec overtakes.
- Constants shared with W12's test (`COHORT_LEARNERS`, `COHORT_NAME`, `FRESH_LEARNERS`, ids) are imported by name in
  its test: keep or update them together.
- `docs/user_manual/educator/spot-retired-content.md` on MAIN still names "Intake January 2028", "Noah Jacobs", "Functionality
  Demo - show end with Topic" (the pre-R8 title; W12 renamed the course "Receiving Goods Basics"); its images show DemoDev
  and `qa-cohort-1@example.com`. Rebuilding the page is out of scope for the seed work but sets the data the seed must produce.

status: ok
