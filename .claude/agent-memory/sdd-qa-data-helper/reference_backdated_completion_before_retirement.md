---
name: reference-backdated-completion-before-retirement
description: Recording a learner's completions dated BEFORE a course's retired_at; qa_set_item_completion --completed-at; the show-end-with-topic course gets un-retired by any content_save
metadata:
  type: reference
---

Asked Dec 2026 (user-manual-bugs-render-...-upstream, retired-course "N of M" report QA).
Caller said "Functionality Demo - show end with Topic" (DemoDev pk 3, slug
functionality-demo-show-end-with-topic) was retired; it was NOT (retired_at None) because the
course is still in `demo_content/functionality_demo_end_with_topic/`, so any `content_save`
of the whole tree after `qa_create_retired_content_scenario` un-retires it. Always check
`retired_at` first.

Recipe used:
1. `qa_set_item_completion --learner E --course-slug S --item T --action complete
   --completed-at 2026-12-12T09:00:00+00:00` (option added this run; re-dates start_time
   to 10 min earlier; forms still go through complete() then get re-dated). Completions
   can also be added after retiring (see below).
2. Retire like content_save does: `Course._base_manager.filter(pk=...).update(retired_at=now,
   updated_at=now)` then `course_retirement_changed.send(sender=Course, site=..., course=...)`
   (content_engine.signals) so records recalculate.

Course has 7 flat items (6 topics + Course Feedback Survey form), no CourseParts. Survey
scores 0 (no correct options) but still counts as complete.

**Individual LCR on a retired course with NO progress** (Dec 2026, qa.retire.b pk 78, LCR
028b6a03-...): no model guard refuses a retired course, but `save()`/factory `create()` fires
`ensure_course_progress_on_learner_registration` and mints a CourseProgress. Use
`LearnerCourseRegistrationFactory.build(site=..., ...)` + `_base_manager.bulk_create([obj])` to skip
the signal. qa.retire.b is also in QA Retire Cohort, whose active CCR on the same course already
gave it a 0% cohort-grant CourseProgress; leave that alone and mention it in the report.

**Completions on an ALREADY-retired course, on a chosen run**: run
`qa_set_item_completion ... --completed-at <before retired_at> --course-progress <pk>` directly.
On a retired course it matches items among the retired ones and measures the record's percentage
against them (the progress signals alone would write 0%). `--course-progress` picks the run when
the learner has two (e.g. qa.retire.a: Intake January 2028 a7b58458 and QA Retire Cohort
43434220). `qa_backdate_completions_on_retired_course_script.py` is no longer needed.
