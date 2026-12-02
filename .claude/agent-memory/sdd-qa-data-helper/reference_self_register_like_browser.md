---
name: self-register-like-browser
description: Register an existing user on a course exactly as the browser's self-registration does (Learner + LearnerCourseRegistration + CourseProgress)
metadata:
  type: reference
---

When asked to register a user "the way a learner gets access normally", mirror
`learner_interface/views.py` self-registration: in `manage.py shell`,
`self_register(user, get_default_organisation(site), course)` from
`learner_management.learner_actions` / `organisations.utils`. It creates the Learner
row (demodev@email.com had NONE on DemoDev in the inactivity-auto-exit worktree DB),
the LearnerCourseRegistration, and the registration signal creates CourseProgress
(pct 0) immediately in shell (autocommit). Verify with
`learner_progress.queries.course_progress_for(user, course)` and a Client GET of
`/courses/<slug>/1/` inside `transaction.atomic()` + raise (HTTP_HOST 127.0.0.1:8000).
Used for `functionality-demo-presence-rule` (presence/inactivity QA).
