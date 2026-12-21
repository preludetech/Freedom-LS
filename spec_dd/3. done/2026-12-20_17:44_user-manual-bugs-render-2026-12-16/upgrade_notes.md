---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/accounts/templates/emails/base_email.html
  - freedom_ls/accounts/templates/emails/base_email.txt
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_who.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/attempt_status_lines.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_row_detail.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/quiz_attempt_version.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/quiz_attempt.html
  - freedom_ls/form_engine/templates/form_engine/answers/question.html
requires_settings_change: true
changed_settings:
  - AUTH_PASSWORD_VALIDATORS  # optional, development settings only: clear it under TESTING, not for every run
requires_package_upgrade: true
changed_packages:
  - django-panel-framework  # the release cut from commit 6b749e8 when this branch lands
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: user-manual-bugs-render-2026-12-16

## Breaking changes

None for a project that does not override the templates listed above. A project that overrides
any of them must make the same change in its copy:

- `audit_who.html` and `audit_row_detail.html` read `actor_name` instead of `actor_label`.
  `actor_name` is the actor's current name while the account exists, and the stored label once it
  is deleted. An override that keeps `actor_label` still renders, but shows the name as it was
  when the entry was written.
- `attempt_status_lines.html`, `quiz_attempt_version.html` and `quick_views/quiz_attempt.html`
  show times with `{% local_time %}` from `time_tags` in place of `<c-datetime>`, so quiz attempt
  times show in the viewer's time zone. The quick view's "Completed" row shows `-` when the
  attempt has no completed time.
- `quiz_attempt_paper_region.html` gains `<div x-data="questionLinkScroll"></div>` at the top of
  `loaded_body`. Without it, a link to a question in the attempt paper does not scroll to that
  question once the paper loads.
- `form_engine/answers/question.html` no longer shows the question id under the question text.
- `emails/base_email.html` and `emails/base_email.txt` show `email_host` in the footer, falling
  back to `current_site.domain`. The account adapter now puts `email_host`, the request's host,
  into the email context.

django-panel-framework moves to a release that shares row expansion and row selection between a
table and its card layout. A project that overrides the package's `cotton/data-table.html`,
`cotton/data-table-card.html` or `panel_framework/partials/child_rows_toggle.html` follows that
release's changelog entry.

## Manual steps

- Run `uv sync` to pick up the new django-panel-framework release.
- Review and re-apply your customisations to any template listed above that you override.
- Optional, development settings only. FLS's `config/settings_dev.py` now clears
  `AUTH_PASSWORD_VALIDATORS` only under `TESTING`, so the dev server checks passwords on signup
  and password reset the way production does. A project whose dev settings copied the old
  unconditional `AUTH_PASSWORD_VALIDATORS = []` accepts any password on its dev server. To match,
  move that line under the project's `if TESTING:`. The test suite still runs without validators.
