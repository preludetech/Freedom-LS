---
name: reference-form-course-scenario-command
description: qa_create_form_course_scenario: QA Form Course (topic "Form Lead-in" then QUIZ "QA Quick Form", 1 required MC question) + qa.outline@ registered with no progress; reuses outline command helpers
metadata:
  type: reference
---

Dec 2026, render-3-upstream worktree. `uv run python manage.py qa_create_form_course_scenario`
(test: `pytest -m dev_tooling .../test_qa_create_form_course_scenario.py`, covers `reset_form_attempts`).

- Sibling of [[reference_outline_render_scenario_command]]; imports its `_ensure_course`, `_place`
  (widened to `Topic | Form`), `reset_record`, `OUTLINE_EMAIL`.
- Each re-run deletes qa.outline's FormProgress at qa-quick-form (CourseFormAttempt cascades) and
  resets the qa-form-course record only. Course/topic/form pks stable (keyed on slug).
- URLs: /courses/qa-form-course/1/ (topic), /2/ (form; 302 until the topic is completed, sequential unlock).
- Gotcha: verifying item 1 with a test Client GET writes a TopicProgress row; re-run the seed afterwards.
