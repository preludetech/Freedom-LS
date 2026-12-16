---
name: reference-moving-a-learner-between-organisations
description: To show an existing learner (with progress/learning time) under another organisation's educator pages, MOVE the Learner row's organisation with queryset.update; a second Learner row would mint an empty CourseProgress
metadata:
  type: reference
---

LearnerCourseRegistration, CourseProgress (learner FK, PROTECT) and TopicProgress all hang off the
Learner pk, and `registrations_with_progress_for_learner` / the educator Courses tab
(`LearnerCoursesPanel`) are keyed on the Learner row. So "make learner X appear in org Y with the
same progress" = `Learner._base_manager.filter(pk=...).update(organisation=Y)` (check first that no
(site, user, Y) Learner exists: unique_learner_per_organisation). queryset.update skips the
course_recommendations / registration_rules post_save receivers, so no rule-driven registrations
get added. No domain function exists for an org move (learner_actions only moves between cohorts).

A course with no `organisations` is available to every org's educators
(`available_to_organisation_expression`), so no shares are needed.

Educator list is paginated 10/page (`?learners-page=N`); learner page URL is
`/educator/organisations/<slug>/learners/<learner_pk>/`, Courses tab `.../__tabs/courses`.
Verify with a rolled-back `transaction.atomic()` + Client.force_login, HTTP_HOST='127.0.0.1'.

Used Dec 2026: Mina Park (Learner a2e3bf75...) DemoDev -> Your Brand for the user-manual run.
