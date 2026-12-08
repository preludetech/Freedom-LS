---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: sacaa-compliance-content-versions-and-access-5-answered-version-review

## Breaking changes

None.

## Manual steps

- If your project overrides
  `freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html`,
  re-apply your changes on top of the new version. It now includes the new partial
  `educator_interface/partials/quiz_attempt_version.html` above each question, which shows the
  answered question version, its status (Current, Superseded or Retired), the saved date and the
  short commit. The partial reads a `question_versions` context variable that
  `quiz_attempt_paper_context()` in `freedom_ls/educator_interface/panels/learner/quiz_attempt.py`
  now supplies.
- No migration, setting, package or Tailwind rebuild is needed.
