---
requires_migrations: true
requires_template_review: true
changed_template_paths:
  - freedom_ls/learner_interface/templates/learner_interface/course_form_page.html
requires_settings_change: true
changed_settings:
  - AUTH_PASSWORD_VALIDATORS  # optional: only for projects that define their own validator list
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: user-manual-bugs-resume-a-form-2026-12-09

## Breaking changes

**Leave and save is now a POST.** In a save-on-exit form, **Leave and save** submits the open
page's answers to the new URL `learner_interface:form_save_and_exit`
(`courses/<course_slug>/<index>/save-and-exit`), which accepts POST only. The runner page's
`save_and_exit_url` context value now points at that URL instead of `view_course_item`. A project
that overrides `learner_interface/course_form_page.html` and still renders **Leave and save** as a
link (`href="{{ save_and_exit_url }}"`) will get a 405 when a learner selects it. Render it as a
submit button on the runner page form instead, as the FLS template does:
`type="submit" form="runner-page-form" formaction="{{ save_and_exit_url }}" formnovalidate`.

**`User.email` has a verbose name.** It is now `"email address"`, so labels Django builds from the
field (admin, model forms) read "Email address". Tests in a downstream project that assert the old
"Email" label need updating.

## Manual steps

- Run `manage.py migrate` to apply `freedom_ls/accounts/migrations/0007_alter_user_email.py`
  (changes only the field's verbose name; no data changes).
- If you override `learner_interface/course_form_page.html`, re-apply your customisations on top
  of the new **Leave and save** button described above.
- Optional: if your project defines its own `AUTH_PASSWORD_VALIDATORS` rather than using
  `config/settings_base.py`, set `"user_attributes": ("email", "first_name", "last_name")` in the
  `UserAttributeSimilarityValidator` options. With it, a password too close to the email address
  is reported as "The password is too similar to the email address." rather than naming the
  username.
