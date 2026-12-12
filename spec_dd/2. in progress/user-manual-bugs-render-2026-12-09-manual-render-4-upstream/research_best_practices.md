# Research: best practices (manual-render-4 bugs)

Source note: written from established Django/HTML practice and the docs named below. I did not fetch the URLs in this run, so check exact wording against them before quoting. Points about FLS code are inferences from the idea file and have not been verified against the repo.

## 1. Object-level permission checks for scoped roles (bug 1)

- Check against the most specific object the action touches, not a broad parent. Django's `user.has_perm(perm, obj)` contract is that `obj` is the thing being acted on. The permission backend then decides how roles on parent scopes (cohort, organisation) apply.
- With roles held at several scopes, the scope walk belongs in one place, in the backend or helper. It resolves the object to its chain (registration -> cohort -> organisation) and grants if any scope grants. Callers should not each pick a scope. Bug 1 is the symptom of a caller picking the broadest scope (organisation). A cohort-scoped role can never match an organisation object, so it fails closed.
- Reuse the permission the product already uses for the same decision. The idea says "may change this learner's course registration". That is a single existing permission already evaluated correctly against the learner, so the action should delegate to it instead of inventing a second scope.
- The button's visibility and the view that performs the action must share one check. Hiding a button is not authorisation. OWASP says to enforce server-side on every request and deny by default. So the fix should cover the POST/handler path as well as `permission_object`. Test both: a cohort admin of the learner's cohort passes, a cohort admin of another cohort fails, an organisation admin passes, and a user with no role fails.
- Negative test matters most: a cohort role on a different cohort must not pass.
- References:
  - https://docs.djangoproject.com/en/stable/topics/auth/customizing/#handling-object-permissions
  - https://django-guardian.readthedocs.io/ (per-object permissions)
  - https://github.com/dfunckt/django-rules (predicate-based, composable object checks)
  - https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html

## 2. Renaming a third-party app's admin group via a subclassed AppConfig (bug 4)

- The admin groups models by app and titles the group with the `AppConfig.verbose_name`. Changing it affects only display.
- Pattern: subclass the vendor's config in the project and point `INSTALLED_APPS` at the subclass.
  ```python
  from allauth.account.apps import AccountConfig

  class EmailAddressesConfig(AccountConfig):
      verbose_name = "Email addresses"
  ```
  and use `"freedom_ls.<app>.apps.EmailAddressesConfig"` in `INSTALLED_APPS`, in place of `"allauth.account"`.
- Keep `name` as `allauth.account` and do not set `label`. `label` is the app label, which is the first part of table names, migration `app_label`, content types, permissions and `ForeignKey("account.X")` strings. Changing it would break migrations and data. A subclass that sets neither inherits both.
- `default_auto_field` is inherited from the parent class. Do not redeclare it differently. A different value would change implicit primary-key types and generate migrations. Run `makemigrations --check --dry-run` after the change to prove none appear.
- A `verbose_name` change on an AppConfig creates no migration, because app config is not part of model state.
- Pitfall: if the vendor's `apps.py` has more than one config class, or the project's `apps.py` holds the subclass, give the full dotted path to the class. Django 3.2+ only auto-picks a config when exactly one exists in `apps.py` (or one has `default = True`). Put the subclass in the project's own module, not in site-packages.
- Downside: the group name is a bare string. If it is user-facing, wrap it in `gettext_lazy` for consistency with the rest.
- Alternative (not chosen, noted only): override `AdminSite.get_app_list` to merge or rename groups. That is heavier and fights the framework.
- References:
  - https://docs.djangoproject.com/en/stable/ref/applications/#configuring-applications
  - https://docs.djangoproject.com/en/stable/ref/applications/#django.apps.AppConfig.verbose_name
  - https://docs.djangoproject.com/en/stable/ref/applications/#application-configuration (label, default_auto_field)

## 3. verbose_name_plural and migrations (bug 5)

- Django's default plural is `verbose_name + "s"`, so "site signup policy" becomes "site signup policys". Any model whose name ends in y, s, x or similar, or is irregular, needs an explicit `verbose_name_plural` in `Meta`. The fix is `verbose_name_plural = "site signup policies"`. The admin capitalises the first letter.
- Do not change the class name to fix the label. That would rename the table and content type.
- Changing `verbose_name` or `verbose_name_plural` does generate a migration. The autodetector tracks them as `AlterModelOptions`. It is a state-only operation with no SQL. Commit that migration. Do not edit existing migrations (project rule). Run `makemigrations` and check that the new file contains only `AlterModelOptions`.
- Applies only to FLS's own model. For a vendor model, override through the admin instead (a `ModelAdmin` cannot change the plural, so a proxy model or the vendor's own setting would be needed). That is out of scope here.
- Also search for other models with the same default-plural flaw, since "-y" names recur. Keep this to a quick check, not a sweep.
- References:
  - https://docs.djangoproject.com/en/stable/ref/models/options/#verbose-name-plural
  - https://docs.djangoproject.com/en/stable/ref/migration-operations/#altermodeloptions

## 4. Human labels instead of code names (bug 6)

- Single source of labels: define the setting names once, as a `TextChoices` or enum with labels, or one mapping. Both the deadline config forms and the admin read it. Do not retype labels in the admin. Duplicated strings drift.
- For model fields with `choices`, use `get_FOO_display()`, and `list_display` and `readonly_fields` show it automatically.
- Effective deadline policy looks like a computed dict or JSON, so its keys are not field choices and `get_FOO_display` does not apply. Established approach is a display method on the `ModelAdmin` (`@admin.display(description=...)`), or a template/format helper that maps each key to its label and falls back to the raw key for unknown ones. Escape output with `format_html` and `format_html_join`.
- Reuse the label source the forms already use, such as form field labels or the choices class, instead of a new translation table. If the forms hold the labels only as form field labels, hoist them to a shared constant that both use.
- Values need the same treatment if they are also codes (for example `after_access_ended`). Decide whether to label them or only the names, to match what the forms show.
- Wrap labels in `gettext_lazy` where the forms do.
- References:
  - https://docs.djangoproject.com/en/stable/ref/models/instances/#django.db.models.Model.get_FOO_display
  - https://docs.djangoproject.com/en/stable/ref/contrib/admin/#django.contrib.admin.display
  - https://docs.djangoproject.com/en/stable/ref/models/fields/#enumeration-types

## 5. Rendering null values in tables (bug 3)

- Recorded decision: show a dash.
- Convention: one placeholder for "no value" (an em dash or en dash), used consistently. Django's own admin does this with `empty_value_display` (default `-`), so a dash fits the product's admin.
- Accessibility: screen readers handle a lone dash unreliably. Some announce "dash", some skip it. An empty-looking cell in a data table also leaves the user unsure whether data is missing. Practice is to keep the visible glyph and add text for assistive tech:
  ```html
  <span aria-hidden="true">&mdash;</span><span class="sr-only">No pass mark</span>
  ```
  This also matches the quick view wording ("No pass mark"), so the same words appear in both places. Avoid `aria-label` on a bare `<span>`, because it is not reliably announced on elements with no role.
- Test the rendered text for both cases (no pass mark shows the dash, a real pass mark such as 0 still shows). Check explicitly that a pass mark of `0` is not treated as missing. Test `is None`, not falsiness. This is the most likely regression.
- References:
  - https://docs.djangoproject.com/en/stable/ref/contrib/admin/#django.contrib.admin.ModelAdmin.empty_value_display
  - https://tailwindcss.com/docs/screen-readers (sr-only)
  - https://www.w3.org/WAI/tutorials/tables/ (data table guidance)

## 6. Modal dialog disturbing the page layout (bug 2)

Facts about `<dialog>`:
- `showModal()` puts the dialog in the top layer, with an `::backdrop`, makes the rest of the document inert, and gives it `position: fixed`, `inset: 0` and `margin: auto` from the user-agent styles. It should not affect layout of the content beneath. Layout changes mean something outside the default behaviour is at work.

Common causes, in rough order of likelihood given "outline stretches full width, content hidden":
1. Author CSS overriding the UA `display`. A class such as `flex` or `grid` on a closed `<dialog>` beats the UA `dialog:not([open]) { display: none }`, so the dialog stays in normal flow, even when closed. Check the closed page for a visible empty box. Fix: apply `display` only under `dialog[open]` (Tailwind: `open:flex`), and keep it off the base element.
2. Dialog placed as a child of a grid or flex container. When the dialog is not in the top layer (opened with `show()`, or with the `open` attribute set, or `x-show` toggling `display`), it becomes a grid item and takes a cell or auto-places. That would push the outline column wide. Fix: use `showModal()`, and place the dialog at the end of `<body>` (or outside the layout container).
3. Utility classes overriding `position`, `inset` or `margin`. A `relative`, `static`, `w-full` or `m-0` on the dialog breaks the fixed, centred default. Also check that Tailwind Preflight does not reset these, since Preflight sets `dialog` margin/padding.
4. Scroll lock. Setting `overflow: hidden` on `html`/`body` removes the scrollbar, and the page width grows by the scrollbar width. That is a small shift, not a stretch, but it is common. Fix: `html { scrollbar-gutter: stable; }`, or add padding equal to the scrollbar width. Note: `showModal()` does not lock scroll itself, so any lock is app code (Alpine `x-effect`, a `body:has(dialog[open])` rule, or a class toggle).
5. A framework toggling the dialog. Alpine `x-show` sets inline `display`, which conflicts with the dialog's own display state. HTMX swaps that replace the dialog node while open can also leave it non-modal. Prefer calling `showModal()`/`close()` from Alpine and leaving `display` to the UA.
6. Ancestor `transform`, `filter`, `contain` or `overflow` affect fixed-position descendants only for non-top-layer content. They do not affect a real modal, so if they matter, the dialog is not truly in the top layer. That points back to causes 1 and 2.

Diagnosis order for the spec: (a) open the page, inspect whether the dialog is in `#top-layer` in devtools; (b) check the closed state for stray boxes; (c) read the dialog's classes and the container it sits in; (d) look for the scroll-lock code. Add a Playwright regression check that the outline's bounding box width is identical before and after the warning opens. That covers the exact symptom and any of the causes above.

References:
- https://developer.mozilla.org/en-US/docs/Web/HTML/Element/dialog
- https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/showModal
- https://developer.mozilla.org/en-US/docs/Glossary/Top_layer
- https://developer.mozilla.org/en-US/docs/Web/CSS/scrollbar-gutter
- https://tailwindcss.com/docs/hover-focus-and-other-states#open-closed-state

## Cross-cutting

- Bugs 3, 5 and 6 are display fixes, so each should come with a small test of the rendered text. Bug 1 needs permission tests, including the negative case. Bug 2 needs a browser check.
- After the bug 4 and 5 changes, run `makemigrations --check`. Expect one `AlterModelOptions` migration (bug 5) and none for bug 4.

status: ok
