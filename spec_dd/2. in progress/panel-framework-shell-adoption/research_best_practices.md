# Best practices: a reusable package shell that extends a host-configurable parent

Topic: `best_practices` for spec `panel-framework-shell-adoption`.
Method note: written from the Django documentation and established practice. I did not re-fetch the URLs in this session, so check the exact anchors before quoting them in the spec.

## 1. Base templates in reusable Django apps

- **Variable `{% extends %}` is supported.** `{% extends variable %}` accepts a template name string or a `Template` object. The tag must be the first tag in the template. (https://docs.djangoproject.com/en/stable/ref/templates/builtins/#extends)
- **Settings-driven parent name.** The two common ways to get a setting into `{% extends %}`:
  1. A context processor that exposes `PANEL_FRAMEWORK_PARENT_TEMPLATE`. It works, but it forces every host to register the processor. If the host forgets, `{% extends "" %}` fails or gives an empty parent.
  2. A wrapper template or view-side context variable with a fallback: `{% extends panel_parent|default:"panel_framework/document.html" %}`. This degrades safely.
  - Prefer an app-level helper (`panel_framework.conf.get_parent_template()`) read in the package's view mixin or context. A context processor is optional, not required. Settings are read lazily through `getattr(settings, "PANEL_FRAMEWORK_...", default)`, never at import time. (https://docs.djangoproject.com/en/stable/topics/settings/#using-settings-in-python-code)
  - Namespace the setting with the package prefix and document it in the install docs.
- **Alternative that needs no setting: template override.** Django resolves templates in `DIRS` and then app order. A host can already shadow `panel_framework/document.html` (the package-owned parent) in its own `templates/`. This is the standard "override a package template" route. The setting is only needed when the host wants a differently named parent. Keep both: the default parent is overridable by path, and the setting points at any other name. (https://docs.djangoproject.com/en/stable/howto/overriding-templates/)
- **Block naming.** Established conventions come from `django.contrib.admin` (`admin/base.html`) and from django-allauth, crispy-forms and django-tables2:
  - lowercase, snake_case or single-word names: `title`, `content`, `extrahead`, `extrastyle`, `footer`, `nav-sidebar`.
  - admin uses `extrahead`, `extrastyle`, `bodyclass`, `content`, `footer`, `sidebar`. Names describe the slot's role, not the markup.
  - Pick one spelling (`extra_head`, not both `extra_head` and `head_extra`) and keep it stable. The block name is public API.
  - Document every block in a table: name, where it sits, what the default holds.
  - Allauth and admin wrap each logical region in its own block, so a host overrides one region without copying the whole file.
  (https://github.com/django/django/blob/main/django/contrib/admin/templates/admin/base.html, https://docs.allauth.org/en/latest/common/templates.html)
- **`{{ block.super }}`.** Use it when a child adds to the parent's content (extra CSS, extra scripts, extra body classes). Do not use it where the child replaces the content. Rules:
  - Put additive things (head assets, `bodyclass`) in blocks whose default content is useful, and tell hosts to call `{{ block.super }}`.
  - Put replace-style things (header, footer) in blocks that default to empty or to a minimal default. (https://docs.djangoproject.com/en/stable/ref/templates/language/#template-inheritance)
- **Chain depth.** host document → package shell → page layout → page. Blocks defined in the host document and re-declared in the package shell (e.g. `{% block content %}` containing the shell and its own inner `{% block main %}`) must use distinct names for the inner and outer block. A block name can appear only once per template, and a child's block overrides the nearest ancestor's block of the same name. Reusing `content` at two levels makes the inner definition replace the shell. Use `shell_main` or similar for the inner slot.
- **Loading order.** Child blocks only render inside blocks the parent defines. Anything the package shell wants to inject must go into a block the host's parent declares. This is the real contract the host takes on, and it should be a short, documented list: `title`, `head`, `body_class`, `body` (the content region), `scripts`. The package's default document defines the same list, so the contract is testable against two parents.

## 2. Class hooks: blocks versus context variables

- **Blocks for structure and for markup the host owns.** Header and footer slots should be blocks (they hold HTML).
- **Blocks for short class strings are legitimate.** Admin does this with `{% block bodyclass %}`. Both work. A block placed inside the attribute (`class="side-panel {% block wrapper_class %}{% endblock %}"`) is simple and needs no view or context code, and a child layout can append with `{{ block.super }}`. It also keeps template-only changes in templates.
- **Context variables or `{% include ... with class=... %}`** suit values that vary per view or per request (for example, a flag that the page is flush-left). They fail quietly when unset, so give them `|default:`.
- **Recommendation for this spec.** Use blocks with a non-empty default for the three class hooks: the package's default classes live in the block, and a layout either overrides the whole block or calls `{{ block.super }} extra`. Document that overriding without `block.super` drops the default styling. Alternative: split into a fixed base class on the element plus an additive modifier block, so hosts cannot remove structural classes by accident. This is the safer pattern and matches BEM-style modifiers.
- Hooks become public API too, so list them in the package docs and the changelog.

## 3. Avoiding double-loaded CSS and JS

- Give the single owner of each asset one place in the chain. If the host document already loads the site stylesheet, scripts, HTMX and analytics, the package shell must not load them as well. The shell's head content goes into the host's `head` block and holds only the package's own assets.
- Make the shell's own assets conditional. The package default document loads the package's assets. When extended onto a host parent, the shell adds only the side-panel CSS and JS in a `{% block panel_assets %}`, which the host can empty.
- Deduplicate by owner, not by name: one block for "framework dependencies" (HTMX, Alpine, etc.) that the package default document fills and a host parent can suppress. Do not rely on the browser to dedupe. A second `<script src>` runs again. A second `<link rel=stylesheet>` is cheap but doubles the cascade and can reorder rules.
- Django's `forms.Media` offers real deduplication (same-path assets merge, with ordering warnings) for form widgets. It does not cover page shells. (https://docs.djangoproject.com/en/stable/topics/forms/media/)
- Initialisation scripts must be idempotent (guard with `if (!window.__panelInit)`), and HTMX attach points should use event delegation, so a double include does not double-bind handlers.
- Check: a test that renders the shell on the host parent and asserts each `<script src>` and `<link href>` appears once (parse with `html.parser` or BeautifulSoup and count).
- Cache-bust the same way in both chains (`{% static %}` with manifest storage) so the same file is not loaded under two URLs.
- Check duplicate element ids too: toasts, overlays and the nav `<dialog>` appear in both the host document and the package shell today. Keep one owner and make the other conditional.

## 4. Renaming or deprecating template blocks for downstream projects

Django itself offers no template deprecation machinery, so the practice is manual and layered:

1. **Release the new names first, keep the old ones as aliases for one minor version.** In the package shell, render the new block and, inside it, an empty old-named block that carries the old content: `{% block head_extra %}{% block extra_head %}{% endblock %}{% endblock %}`. A child that overrides either name still works. Nested blocks with distinct names are legal in Django.
2. **Announce in the changelog and release notes**, with a rename table (old name, new name, removal version). Follow Django's own policy: deprecate for at least two releases, then remove. (https://docs.djangoproject.com/en/stable/internals/release-process/#deprecation-policy)
3. **Optional runtime warning.** A system check or `{% if %}` guard cannot detect an overridden block. A test helper that renders a host layout and greps for the old names, or a management check that scans templates for `{% block old_name %}`, can flag them. Keep it a development aid.
4. **Semantic versioning.** A block rename is a breaking change for hosts. Tag a minor version with aliases (pre-1.0) or a major version if no aliases exist. The spec's pin bump should cite the tag that holds the final names.
5. **Atomic host migration.** When the host and the package are both under your control (FLS), skip aliases: rename the three layouts and the shared base in one commit with the pin bump, then delete the host copy. Aliases matter only for third-party hosts. Decide whether the package has any. If it does not, document that blocks changed at that tag and do not carry aliases.

## 5. Visual regression for "looks the same afterwards"

- **Method.** Capture before and after screenshots of identical pages at identical viewports, then diff them. Pixel diff with a small tolerance is the standard. (https://playwright.dev/python/docs/test-snapshots, https://playwright.dev/docs/test-snapshots)
- **Playwright specifics** (the project already uses Playwright):
  - `page.set_viewport_size({"width": 375, "height": 812})`, and 768 and 1920 wide; use a fixed height or `full_page=True` consistently.
  - `page.screenshot(path=..., full_page=True, animations="disabled", caret="hide")` freezes CSS animations.
  - Mask or hide dynamic regions (timestamps, CSRF-bearing hidden elements, progress dates) with `mask=[...]` or by seeding fixed data.
  - Use the same seeded database, the same logged-in user, the same locale and timezone, and the same browser build for both runs.
  - Wait for `networkidle` or for a known selector, and for fonts (`document.fonts.ready`), before capture.
- **Baseline first.** Capture the "before" set from the current branch commit (baseline) before touching anything. Store them in the scratchpad or an untracked folder, not the repo, unless the spec wants committed baselines. Then run the same script after the change.
- **Diff.** Playwright's `expect(page).to_have_screenshot()` can compare against baselines with `max_diff_pixel_ratio`. Alternative: Pillow `ImageChops.difference` or `pixelmatch`. Report the diff ratio per page and viewport and save the diff image.
- **DOM check as a cheap second signal.** Compare the computed bounding boxes of `.side-panel-grid`, `main`, header and footer, and compare computed styles (padding, margin, height) of the three class-hook elements. This catches layout changes the pixel diff would hide under tolerance, and it names which element moved.
- **Matrix.** 3 pages (educator, account, learner course) × 3 viewports (375, 768, 1920) = 9 pairs. Add the open state of the mobile navigation `<dialog>` at 375, since it is the part most likely to differ. Add one logged-out account page if it has a different shell path.
- **Expected differences.** Accept and record changes that are deliberate (for example the markup that now comes from the package default). Everything else is a regression. Write the verdict per pair in the QA notes.
- Tools of the same kind for CI: Percy, Chromatic, BackstopJS (https://github.com/garris/BackstopJS), reg-suit. These are heavier than this one-off needs; a script over Playwright is enough.

## 6. Suggested contract for the spec

- Package parent setting with a default (`panel_framework/document.html`), documented override-by-path as the alternative; no required context processor.
- A short, documented list of blocks the parent must define; the package's own default document implements the same list and is tested.
- Distinct names for outer and inner blocks; never reuse a name across the chain.
- Class hooks as additive-modifier blocks with a fixed structural base class; header and footer as empty-by-default blocks.
- One owner for each asset, id and toast container; a test counts assets in the rendered output.
- For FLS: rename blocks in one commit with the pin bump; aliases in the package only if a third-party host exists.
- Screenshot matrix of 9 pairs plus the open nav dialog at 375, with a DOM geometry comparison as a second check.

## References

- https://docs.djangoproject.com/en/stable/ref/templates/builtins/#extends
- https://docs.djangoproject.com/en/stable/ref/templates/language/#template-inheritance
- https://docs.djangoproject.com/en/stable/howto/overriding-templates/
- https://docs.djangoproject.com/en/stable/topics/settings/#using-settings-in-python-code
- https://docs.djangoproject.com/en/stable/topics/forms/media/
- https://docs.djangoproject.com/en/stable/internals/release-process/#deprecation-policy
- https://github.com/django/django/blob/main/django/contrib/admin/templates/admin/base.html
- https://docs.allauth.org/en/latest/common/templates.html
- https://playwright.dev/python/docs/test-snapshots
- https://github.com/garris/BackstopJS

status: ok
