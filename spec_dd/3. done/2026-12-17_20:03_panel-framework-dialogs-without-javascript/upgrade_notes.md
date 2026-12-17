---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/base/templates/partials/footer_bar.html
  - freedom_ls/base/templates/partials/header_bar.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/add_staff_member.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/change_cohorts.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/change_organisation_logo.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/change_role.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/content_preview.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/course_details_preview.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/move_confirmation.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/remove_staff_from_cohort_confirmation.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/cohort_checklist.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/preview_stepping_footer.html
  - cotton/modal-trigger.html  # django-panel-framework
  - panel_framework/modal/confirm.html  # django-panel-framework
  - panel_framework/modal/form.html  # django-panel-framework
  - panel_framework/modal/message.html  # django-panel-framework
  - panel_framework/partials/error_summary.html  # django-panel-framework
  - panel_framework/partials/form.html  # django-panel-framework
  - panel_framework/partials/modal_host.html  # django-panel-framework
  - panel_framework/shell/base.html  # django-panel-framework
requires_settings_change: false
changed_settings: []
requires_package_upgrade: true
changed_packages:
  - django-panel-framework==247e6ba8760f9eaa39a7b2f063d2c700c3c8cf73  # git pin; replaced by the package's release tag when it ships
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: panel-framework-dialogs-without-javascript

Dialogs now work with JavaScript off. A dialog trigger is a link that carries the page it was
rendered on as `next`. Following it without JavaScript renders that page with the dialog open over
it, filters, sort and page kept. Submitting the dialog redirects back to that page on success, or
shows the page again with the dialog and its errors at the response's status. With JavaScript on,
dialogs behave as before.

## Breaking changes

- **Dialog triggers are links.** `<c-modal-trigger>`, and every button that opens a dialog through
  it, renders an `<a href>` with `hx-get`, not a `<button>`, and has no `role="button"`. A project
  test that finds a trigger as a button with `hx-get`, or by `role="button"`, must look for a link.
- **A plain GET of an action URL answers a full page.** Without `HX-Request: true`, a single-record
  action's URL now renders its page with the dialog open over it, not the bare fragment. A project
  test that reads a dialog fragment without that header must send it.
- **Hand-written dialog forms must post plainly.** Every dialog `<form hx-post>` needs
  `method="post"`, `action="{{ action_url }}"` and `{% csrf_token %}`. Without them it cannot be
  submitted with JavaScript off. To keep the person's page, it also carries the return URL:
  `{% load return_url_tags %}{% panel_return_url as return_url %}`, then
  `{% if return_url %}<input type="hidden" name="next" value="{{ return_url }}">{% endif %}`.
  `panel_framework.testing.template_rules.dialog_forms_that_cannot_post_plainly(paths)` reports any
  form missing the three; FLS runs it in
  `freedom_ls/educator_interface/tests/invariants/test_panel_template_rules.py`.
- **The page behind a server-opened dialog is `inert`.** FLS's `partials/header_bar.html` and
  `partials/footer_bar.html` add `inert` when `main.server_modal_html` is set, and the package's
  `shell/base.html` does the same for `<main>` and the navigation dialog. An override of either
  partial, or a shell that does not extend `panel_framework/shell/base.html`, must add
  `{% if main.server_modal_html %}inert{% endif %}` to its `<header>`, `<footer>` and `<main>`.
- **Deactivating or reactivating a registration already in that state is refused in the dialog**
  (status 422, nothing changed) instead of answering 404. A registration outside the educator's
  scope is still a 404.

## Manual steps

1. `uv sync` to install the `django-panel-framework` version FLS pins in `pyproject.toml`.
2. If you override any template in `changed_template_paths`, diff it against the new version and
   re-apply your changes. Hand-written dialog templates of your own need the form changes above;
   run `dialog_forms_that_cannot_post_plainly` over them in a test to find any you missed.
3. A `refresh_on_change` field in a dialog form you render yourself through
   `partials/form.html` gets its JavaScript-off "Show what changes" button only when you pass
   `refresh_fields` (the field names) and `refresh_name` (`panel_framework.actions.REFRESH_SUBMIT_NAME`).
4. Update project tests as the first two breaking changes describe.

No migrations, no settings changes, no Tailwind rebuild.
