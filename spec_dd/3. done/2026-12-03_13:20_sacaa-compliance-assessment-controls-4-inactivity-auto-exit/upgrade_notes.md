---
requires_migrations: true
requires_template_review: true
changed_template_paths:
  - freedom_ls/base/templates/account/login.html
  - freedom_ls/base/templates/partials/messages.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_page.html
  - freedom_ls/learner_interface/templates/learner_interface/course_topic.html
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
  - freedom_ls/learner_interface/templates/learner_interface/form_declaration.html
requires_settings_change: true
changed_settings:
  - MIDDLEWARE  # hard: add freedom_ls.learner_interface.middleware.PresenceMiddleware; no boot-time check enforces it
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: sacaa-compliance-assessment-controls-4-inactivity-auto-exit

## Breaking changes

None. Content without the new `presence_timeout_seconds`, `presence_warning_seconds` and
`presence_exit` front matter keys behaves as before.

## Manual steps

1. **Add the middleware.** A project that defines its own `MIDDLEWARE` must add
   `"freedom_ls.learner_interface.middleware.PresenceMiddleware"` after
   `django.contrib.auth.middleware.AuthenticationMiddleware`,
   `django.contrib.messages.middleware.MessageMiddleware`,
   `freedom_ls.site_aware_models.middleware.CurrentSiteMiddleware` and
   `allauth.account.middleware.AccountMiddleware`. FLS's own `config/settings_base.py` places it
   directly after `freedom_ls.accounts.middleware.RegistrationCompletionMiddleware`. No system
   check enforces this: without it, the in-page countdown still exits an idle learner, but a
   learner who closes the tab and comes back after the timeout is not exited on the server, and
   enforced pages stay cacheable by the browser's Back button.
2. **Run migrations:** `uv run manage.py migrate`. New migrations:
   - `content_engine` `0019_topic_presence_exit_topic_presence_interval_seconds_and_more`,
     `0020_coursepart_presence_exit_and_more`,
     `0021_rename_presence_interval_seconds_coursepart_presence_timeout_seconds_and_more`
   - `form_engine` `0025_form_presence_exit_form_presence_interval_seconds_and_more`,
     `0026_rename_presence_interval_seconds_form_presence_timeout_seconds`
   - `learner_progress` `0005_lastinteraction`, `0006_autoexit`,
     `0007_rename_interval_seconds_autoexit_timeout_seconds_and_more`
3. **Review overridden templates.** If you shadow any template listed in
   `changed_template_paths`, re-apply the changes: the topic, form, form page and declaration
   templates include `learner_interface/partials/presence_clock.html` (and the topic and form
   templates `learner_interface/partials/presence_notice.html`); `dashboard.html` and
   `account/login.html` include `partials/auto_exit_callout.html`; `partials/messages.html`
   no longer renders messages tagged `auto_exit` as toasts.
4. **Rebuild Tailwind** (`npm run tailwind_build`): the new presence dialog uses classes the
   existing bundle may not contain.
5. **Collect static files** on deploy: `learner_interface/js/alpine-components.js` gains the
   `presenceClock` component.
6. **Re-run `content_save`** on content that sets the new presence keys, so the rule reaches the
   database.
