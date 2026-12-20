---
name: reference-autoexit-answers-course-qa
description: Building AutoExit rows, non-quiz sittings with a file-upload answer, and org-settings personas on the fly (Dec 2026)
metadata:
  type: reference
---

- `AutoExitTrigger` is only `client_countdown` / `server_check`; there is no "inactivity". Callers may name one: map it and say so.
- AutoExit is append-only (queryset update/delete raise). Create with `AutoExitFactory(course_progress=..., collection_item=<placement>)`.
- No demo course places a non-quiz form with a `file_upload` question (only the standalone application form has one).
  Build a course on the spot with the private helpers in `freedom_ls/qa_helpers/seeded_courses.py`
  (`_ensure_topic`, `_ensure_form`, `_ensure_questions` + `QuestionSpec`, `_place`); they save question versions too.
- Sitting on a course run: `CourseFormAttemptFactory(course_progress=cp, form=f, collection_item=item)`, answers via
  `QuestionAnswerFactory(question_version=latest)`, file via `QuestionAnswerFileFactory(file=ContentFile(pdf, name=...))`
  (FileSystemStorage under user_uploads/<user pk>/...), then `form_progress.complete()`.
- Register with `LearnerCourseRegistrationFactory` outside an atomic block; the CourseProgress comes from the on_commit
  receiver -> read it with `course_progress_for(user, course)`.
- `can()` lives in `freedom_ls.learner_management.capabilities`. cohort_admin lacks change_organisation_settings.
- User has `display_name`, not `get_full_name()`.
