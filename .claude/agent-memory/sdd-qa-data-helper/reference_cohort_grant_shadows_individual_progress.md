---
name: cohort-grant-shadows-individual-progress
description: Adding a cohort registration on a course a learner self-enrolled on hides their progress (cohort grant wins in learner_for_course); fix by re-pointing the existing CourseProgress to the cohort registration
metadata:
  type: reference
---

`learner_management.queries.learner_for_course` (and so `course_progress_for`) prefers an
access-granting CohortCourseRegistration over a LearnerCourseRegistration. When a helper puts a
self-enrolled learner into a cohort registered on the same course, the cohort fan-out mints a
NEW empty CourseProgress (cohort_registration set) and the player reads that one: detail page
says "Start course"/"Not started", deep item URLs 302 to /detail/ (sequential unlock).
Deleting the empty record does not help: it is re-minted (fan-out is idempotent per registration).

Fix that keeps cohort + progress (Dec 2026, disturbance QA, demodev@ on
functionality-demo-presence-rule, CP ffd9db21, CCR e07a39f2, LCR 862969b9):
1. delete the empty cohort-granted CP (assert pct 0, started_at None, no children);
2. `CourseProgress._base_manager.filter(pk=KEEP).update(learner_registration=None,
   cohort_registration_id=CCR)` -- check constraint needs exactly one grant FK; unique
   (cohort_registration, learner) is why step 1 comes first. Same Learner row required.
3. Verify with Client(HTTP_HOST="127.0.0.1:8000") + force_login inside atomic+raise.
The LCR stays active with no record; harmless (cohort wins). Better: helpers that add a cohort
for an already-enrolled learner should do this re-point themselves.
