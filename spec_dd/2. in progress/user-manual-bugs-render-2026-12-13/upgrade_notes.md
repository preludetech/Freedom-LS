---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_minimal_toc.html
  - freedom_ls/learner_interface/templates/learner_interface/course_detail.html
  - freedom_ls/learner_interface/templates/learner_interface/form_declaration.html
  - freedom_ls/content_engine/templates/cotton/youtube.html
  - panel_framework/panels/_tab_nav.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: true
changed_packages:
  - django-panel-framework @ git+https://github.com/preludetech/django-panel-framework.git@23b78797b4b175e7b87faa2833929426378e3fd4
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: user-manual-bugs-render-2026-12-13

## Breaking changes

- **`course_minimal_toc.html` renames `hide_paused` to `hide_status_chips`.** The `due-date`
  partial in `learner_interface/partials/course_minimal_toc.html` no longer reads `hide_paused`.
  `hide_status_chips` hides every status chip on the outline: the Paused chip and the new
  In progress chip on a started form. A project that shadows
  `learner_interface/course_detail.html`, or includes `course_minimal_toc.html#course-children`
  from its own template, passes the new name. An include that still passes `hide_paused=True`
  shows both chips.
- **A course's slug no longer follows its title.** `content_save` used to set a course's slug from
  its title on every run. It now reads an optional `slug` from the front matter of `course.md`.
  A course file with no `slug` keeps the slug the course already has, or gets one from the title
  when the course is new, and `content_save` writes that slug back into the file. Retitling a
  course no longer changes its URL. To change the URL, edit `slug` in the file. `content_save`
  refuses a `slug` that another course on the site already holds, a retired course included.
- **A role without staff membership gets a 403 with a reason, not a 404.** A user who holds an
  educator role in an organisation, or on a cohort inside it, but has no active `StaffMember`
  there now gets `freedom_ls.base.exceptions.RoleWithoutStaffMember` (a `PermissionDenied`) from
  the educator pages. `freedom_ls.base.views.permission_denied` renders it with
  `403_role_without_staff_member.html`. Everyone else still gets the 404. A project test that
  expects a 404 for such a user fails until it expects a 403.

## Manual steps

1. `uv sync` to pick up django-panel-framework at commit
   `23b78797b4b175e7b87faa2833929426378e3fd4`. It adds `ScopeConfig.refuse`, fades the edge of a
   tab row that has tabs past it and scrolls a keyboard-focused tab into view.
2. Rebuild Tailwind (`npm run tailwind_build`): the outline row in `course_minimal_toc.html` uses
   utility classes your bundle may not hold yet.
3. Run `content_save` on your content, then commit the course files it changed. Each `course.md`
   without a `slug` gains one, holding the slug the course already has.
4. If you shadow `learner_interface/partials/course_minimal_toc.html`, re-apply your changes to
   the new version. The `due-date` partial now renders inside the row's title span, so the chip
   and the date wrap under the title on a narrow row, and it draws the In progress chip
   (`data-testid="outline-row-in-progress"`) on a form whose status is `IN_PROGRESS`.
5. If you shadow `learner_interface/form_declaration.html`, re-apply your changes to the new
   version. The form now carries `x-data="declarationErrors"`, the two inputs call
   `clearAgreedError` and `clearTypedNameError`, and the error paragraphs keep the ids
   `agreed-error` and `typed_name-error`. An override without these keeps a fixed field's error on
   screen until the next submit.
6. If you shadow `cotton/youtube.html`, add `compute-pressure` to the iframe's `allow` list.
   Without it the embed logs a console error.
7. If you shadow `panel_framework/panels/_tab_nav.html`, diff your override against the new
   version. The `<ul>` gains the `panel-tab-strip` class and the `x-on:scroll.passive="updateOverflow"`
   and `x-on:focusin="showFocusedTab"` handlers. An override without them shows no edge fade.
8. If your project builds its own `ScopeConfig` for the educator interface, set
   `refuse=refuse_role_without_staff_member` (from `freedom_ls.educator_interface.scoping`) to get
   the 403 above. Without it those users keep getting the 404.
9. The new page needs `handler403 = "freedom_ls.base.views.permission_denied"` in your root
   URLconf, as FLS's `config/urls.py` has it. A project with its own `handler403` handles
   `RoleWithoutStaffMember` there, or gets Django's plain 403 for these users. The template
   `403_role_without_staff_member.html` receives `organisation_name` and `role_names`, and a
   project may shadow it.

No migrations and no settings changes.
