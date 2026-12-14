---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/learner_interface/templates/learner_interface/_course_base.html
  - freedom_ls/learner_interface/templates/learner_interface/course_detail.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_complete.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_minimal_toc.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: deadlines-4-learner-self-pause

Learners can now pause and resume a course themselves, from the course player, when the site's
deadline config allows it. The existing "Learners may pause", "Max pauses" and "Max pause days"
fields on `SiteDeadlineConfig` and the other deadline config layers control it. They are not new,
and the defaults in the `DEADLINE_POLICY_DEFAULTS` setting (`learners_may_pause: False`,
`max_pauses: 0`) keep self-pause off. A self-pause counts against the same "Max pauses" limit as a
staff pause.

## Breaking changes

No code-level breaks: no model, setting, URL name or public function was removed or renamed.

The paused learner's experience changed, and templates that override it need a look:

- **The player shows a paused panel in place of every item while a course is paused.** Before,
  a paused learner could still open finished items. Now `learner_interface/course_paused.html`
  (new) renders instead, with the outline unlinked, and lists the learner's completed forms with a
  link to each read-only results page.
- **Course detail no longer shows the "Your educator paused this course" callout.** A paused
  course shows one line under the call to action instead
  (`learner_interface/partials/course_status_label.html` with `status="paused"`). The view still
  passes `paused_at` and `planned_resume_on`.
- New URLs `learner_interface:course_pause` (`courses/<slug>/pause/`) and
  `learner_interface:course_resume` (`courses/<slug>/resume/`).

## Manual steps

- If your project overrides any template in `changed_template_paths`, re-apply your customisations
  on top of the FLS version:
  - `_course_base.html` now includes `learner_interface/partials/course_pause_link.html` at the
    bottom of the outline. Without it, learners have no way to pause.
  - `course_detail.html` drops the paused callout, adds the paused line under the call to action,
    and passes `hide_paused=True` to the `course_minimal_toc.html#course-children` include.
  - `partials/course_minimal_toc.html` accepts `hide_paused`, which hides the Paused chip.
  - `course_form_complete.html` shows a "Back to your paused course" link when `paused` is set.
- Rebuild Tailwind: the new templates (`course_pause.html`, `course_paused.html`,
  `partials/course_pause_form.html`, `partials/course_pause_link.html`) bring utility classes your
  CSS bundle has to include.
- To let learners pause, turn "Learners may pause" on and set "Max pauses" above 0 in the site
  deadline config in the admin, or on a lower layer such as a course. Self-pause stays off until
  both are set.
