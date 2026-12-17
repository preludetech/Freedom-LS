---
name: reference-educator-deadlines-scenario-command
description: qa_create_educator_deadlines_scenario (deadlines-6 educator deadline management QA): Your Brand Night/Day/Weekend Shift Induction cohorts on the parts course, L1-L7, self-pauser, cohort_admin/viewer/mark_moderator staff, staff-learner
metadata:
  type: reference
---

`uv run python manage.py qa_create_educator_deadlines_scenario [--site-name DemoDev]` (committed fdfdab16b,
dev_tooling test alongside). Re-run = reset: wipes the seeded learners' records/registrations/memberships/sittings
(so pauses, extensions, overrides go), cohort overrides/configs, stray cohort memberships; record pks change each run.
- Course = parts course (title in DB "Warehouse Induction Programme"); records dated now-5d -> Welcome overdue, 4 items + time limit future.
- Educator URLs: learner tabs are `/learners/<learner pk>/__tabs/courses`, cohort tabs `/cohorts/<pk>/__tabs/courses`,
  learner course page `/learner-courses/<CourseProgress pk>` (NOT `/learners/<pk>/courses` -> 404).
- "Staff with no deadline role who can still see learners" = `mark_moderator` on the organisation (organisation_staff_viewer
  has no view_learner). Seen Dec 2026: that user still gets an (empty) "Deadlines" column header on the cohort Courses tab.
- Self-pause needs learners_may_pause=on AND max_pauses != 0 (settings default max_pauses=0).
- Cohort A has 6 members (5 learners + staff-learner mandla.zwane), so "Affects N learners" reads 6.
