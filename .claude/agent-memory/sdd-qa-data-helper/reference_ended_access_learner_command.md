---
name: reference-ended-access-learner-command
description: qa_create_ended_access_learner - learner whose access ENDED under after_access_ended=nothing so the player hides the outline (hide_outline_panel); plus the full empty-DB "shell QA" baseline recipe
metadata:
  type: reference
---

`uv run python manage.py qa_create_ended_access_learner [SITE_NAME]` (panel-framework-shell-adoption,
Dec 2026). Mirrors playwright test_a_page_with_no_outline_takes_no_desktop_column_and_does_not_overflow:
factory course `qa-ended-access-course` (time_limit_days=30, CourseDeadlineConfig end_course_access=on,
after_access_ended=nothing), one Form, learner qa.ended@email.com / testpass123, CourseProgress.created_at
a year back (access window counts from record created_at; queryset .update() to beat auto_now_add),
completed attempt a year back. Outline-hidden page: /courses/qa-ended-access-course/1/complete
(hide_outline_panel is only set in course_form_complete; check `data-mobile-only="true"` in the HTML).
Idempotent, deletes nothing.

Whole "shell adoption QA" baseline on an empty DB (only example.com):
create_demo_data --yes -> content_save demo_content DemoDev -> qa_create_deadline_outline_scenario DemoDev
-> qa_create_dev_org_baseline --site-name DemoDev -> qa_create_ended_access_learner.
Deactivate target: qa.aaron (Learner detail Settings tab > account panel > Deactivate); re-running
qa_create_dev_org_baseline reactivates him (the seed makes its learners active).
Dev server port is irrelevant: settings_dev FORCE_SITE_NAME=DemoDev. Verify with curl login (csrf GET+POST).
MISTAKE repeated: curl GET /courses/deadline-outline-course/2/ started that topic; undo per
reference_deadline_outline_scenario_command.
