---
requires_migrations: true
requires_template_review: true
changed_template_paths:
  - freedom_ls/learner_interface/templates/learner_interface/course_topic.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/presence_clock.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/attempt_decision.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_course_figures.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/learner_course.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: sacaa-compliance-assessment-controls-6-minimum-learning-time

Content can now require a minimum learning time: active time on a topic, counted by the presence
clock, before Next opens, the course finishes, or a quiz starts. No settings change.

## Breaking changes

None. Content that sets none of the new front matter keys behaves as before. Learning time is
recorded only on courses that set a minimum somewhere.

One behaviour change for projects that rely on the presence clock: `PresenceMiddleware` and the
logout receiver now stop the clock whenever the learner leaves a page that keeps one, whether that
page had a presence rule or only records learning time. Before, only pages with a presence rule
stopped it.

## Manual steps

1. **Run migrations:** `uv run manage.py migrate`. New migrations:
   - `content_engine` `0022_coursepart_minimum_learning_estimated_and_more` (adds
     `minimum_learning_minutes`, `minimum_learning_estimated` and `estimated_learning_seconds`
     on `Topic`, and the first two on `CoursePart`)
   - `form_engine` `0027_form_minimum_course_learning_minutes`
   - `learner_progress` `0008_topicprogress_learning_seconds`

   Existing `TopicProgress` rows get a null `learning_seconds`, which the educator interface shows
   as "Not recorded".
2. **Review overridden templates.** If you shadow any template in `changed_template_paths`,
   re-apply your changes on top of the new versions:
   - `course_topic.html` now includes `learner_interface/partials/presence_clock.html` just above
     the footer (with `subject` and `shortfall_class`) instead of at the top, and renders Next or
     Finish Course disabled, with `id="learning-time-next"`, while a learning-time shortfall
     remains.
   - `course_form.html` includes the new `learner_interface/partials/learning_time_shortfall.html`
     and renders Start or Try Again through the `attempt-retry-button` partial of
     `attempt_decision.html` while the course is short of the quiz minimum. That partial now takes
     optional `button_id`, `describedby` and `icon`.
   - `presence_clock.html` now renders on pages that record learning time even without a presence
     rule, and carries the countdown attributes.
   - The educator learner Courses tab (`panels/learner_courses.html`), the learner course page's
     figures (`panels/learner_course_figures.html`) and its quick view
     (`quick_views/learner_course.html`) gain a Learning time column, tile or row through the new
     `educator_interface/partials/learning_time_against_minimum.html`. The learner course page
     also gains a Learning time panel
     (`educator_interface/panels/learner_course_learning_time.html`).
3. **Rebuild Tailwind** (`npm run tailwind_build`): the new templates use classes an existing
   bundle may not contain.
4. **Collect static files** on deploy: `learner_interface/js/alpine-components.js` changes the
   `presenceClock` component. If you override that file, carry the changes over.
5. **Re-run `content_save`** on content that sets the new keys (`minimum_learning_minutes` or
   `minimum_learning_estimated` on a topic or part, `minimum_course_learning_minutes` on a quiz).
   `content_save` also computes each topic's estimate on every save, so content using
   `minimum_learning_estimated` needs a fresh save for the estimate to exist.
