---
name: reference-outline-render-scenario-command
description: qa_create_outline_render_scenario: QA Outline Course (5 flat topics) + qa.outline@ (no progress) + qa.paused@ (topic 1 done, open pause) + QA Markdown/Hostile categories with one free course each
metadata:
  type: reference
---

Dec 2026, user-manual-bugs-render-2026-12-09-manual-render-3-upstream (branch DB had demo users but
NO demo content/categories; seed needs none). `uv run python manage.py qa_create_outline_render_scenario`
(test: `pytest -m dev_tooling .../test_qa_create_outline_render_scenario.py`, covers `reset_record`).

- Each re-run resets both learners: deletes their TopicProgress on qa-outline-course and clears
  started/last_accessed/resume pointer, then re-completes Outline One for qa.paused (dated -4d). Open
  pause is kept (stable pk). Category/course pks are stable (keyed on slug).
- Topic slugs are prefixed `qa-outline-course-...` so they never collide with the caller's earlier
  "Outline Course" probe topics (paging command's `_ensure_topic` keys on slugify(title): would share).
- `_link_child` in the paging command places every child at order=0; use an explicit order helper for
  multi-topic outlines.
- Category courses are separate from the outline course on purpose: a registered course drops out of
  the category sections. Verified with Client(HTTP_HOST="127.0.0.1:8000") + ALLOWED_HOSTS=["*"]: GET /
  anon and logged in shows both categories; `<strong>IMPORTANT:</strong>` rendered, raw script absent.
- Registration always creates a CourseProgress row (0%), so "no progress" = 0%, no TopicProgress.
