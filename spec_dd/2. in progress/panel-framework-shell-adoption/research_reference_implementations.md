# Research: reference implementations for nesting a package shell in a host base document

Method note: written from knowledge of the packages' documented template structure. No page was fetched or re-verified in this run. Block lists are from memory and should be spot-checked before they are copied into the spec. The URLs are the canonical docs or source locations.

## Summary table

| Package | Mechanism | Host extension point | Standard blocks | Class hooks |
|---|---|---|---|---|
| Django admin | Override by path, plus per-`AdminSite` template attributes | `admin/base_site.html` (extends `admin/base.html`) | `title`, `extrastyle`, `extrahead`, `bodyclass`, `branding`, `usertools`, `nav-global`, `content`, `footer`, `breadcrumbs` | `{% block bodyclass %}`, `{% block coltype %}` |
| Wagtail admin | Override by path, plus hooks | `wagtailadmin/skeleton.html`, `base.html`, `admin_base.html` | `furniture`, `content`, `extra_css`, `extra_js`, `branding_*`, `titletag`, `body_class` | `body_class` block |
| django-allauth | Override by path of a layout template | `allauth/layouts/base.html` | `head_title`, `body`, `content` | `{% element %}` tag with overridable element templates |
| django-unfold | Settings dict, plus override by path | `UNFOLD` setting, `unfold/layouts/base.html` | `extrahead`, `extrastyle`, `footer`, and others | Config callables |
| django-cms | Setting listing page templates, plus sekizai | `CMS_TEMPLATES` | `{% placeholder %}`, sekizai `css`/`js` blocks | Not a class concern |
| django-oscar | Override by path | `oscar/base.html` and `oscar/layout.html` | `tracking`, `extrastyles`, `extrahead`, `content`, `scripts`, `onbodyload` | `body_class`-style block |
| crispy-forms | Setting selects a template pack | `CRISPY_TEMPLATE_PACK` | Not a page shell | `FormHelper` attributes |
| two-factor-auth | Package base extends the host's `base.html` | `two_factor/_base.html` | `content` | None |
| Pinax | Fixed-name host contract | `site_base.html` | Many | `body_class` block |
| debug-toolbar | No template nesting; response injection | Middleware and a config dict | n/a | `ROOT_TAG_EXTRA_ATTRS` |

## Per-package detail

### Django admin
- Mechanism: two layers. `admin/base.html` is the full document. `admin/base_site.html` extends it and sets only `title` and `branding`. Hosts override either by path, because host `DIRS` and earlier apps win in template lookup.
- `AdminSite` also exposes class attributes such as `index_template`, `login_template`, `app_index_template` and `logout_template`. This is a per-site, Python-level override, with no global setting.
- Block vocabulary: `title`, `extrastyle`, `extrahead`, `responsive`, `blockbots`, `bodyclass`, `coltype`, `branding`, `usertools`, `userlinks`, `nav-global`, `nav-sidebar`, `breadcrumbs`, `messages`, `pretitle`, `content_title`, `content`, `sidebar`, `footer`.
- Class hooks are blocks (`bodyclass`, `coltype`). There is no Python-level class setting.
- Lesson: a thin "site" template sitting between the document and the pages is the idiomatic place for host branding. The admin has no setting for the parent. The host has to replace the file.
- Refs:
  - https://docs.djangoproject.com/en/stable/ref/contrib/admin/#overriding-admin-templates
  - https://docs.djangoproject.com/en/stable/ref/contrib/admin/#adminsite-attributes
  - https://github.com/django/django/blob/main/django/contrib/admin/templates/admin/base.html

### Wagtail admin
- Mechanism: layered. `wagtailadmin/skeleton.html` is the bare HTML document. `admin_base.html` extends it, and `base.html` adds the sidebar and main furniture. All of them are overridable by path.
- Extra seams that avoid replacing templates: hooks such as `insert_global_admin_css`, `insert_global_admin_js`, and `construct_main_menu`. The docs also list branding overrides (`branding_logo`, `branding_title`, `branding_favicon`).
- Blocks include `furniture`, `content`, `extra_css`, `extra_js`, `titletag`, `body_class`, `main_content`.
- Lesson: separating a document skeleton from the furniture is exactly the split FLS needs. The skeleton owns `<html>`, `<head>` and `<body>`. The furniture owns the nav and main area. Hooks, which are not templates, handle small asset injection.
- Refs:
  - https://docs.wagtail.org/en/stable/advanced_topics/customization/admin_templates.html
  - https://docs.wagtail.org/en/stable/reference/hooks.html
  - https://github.com/wagtail/wagtail/blob/main/wagtail/admin/templates/wagtailadmin/skeleton.html

### django-allauth
- Mechanism: recent versions use layout templates (`allauth/layouts/base.html`, `entrance.html`, `manage.html`). Every page extends one of those. The documented way to integrate is to override `allauth/layouts/base.html` so it extends the host's own base. Older versions had `account/base.html` extend the host's `base.html` directly.
- `ACCOUNT_TEMPLATE_EXTENSION` only changes the file extension (default `html`). It is not a parent-template setting.
- UI atoms go through the `{% element "button" %}` tag, and each element template can be overridden by path (`allauth/elements/…`). This gives class and markup hooks without CSS-class settings.
- Blocks: `head_title`, `body`, `content`.
- Lesson: one single, documented override point (the base layout) is much easier for hosts than many. The package also handles the "host wraps me" case by expecting the host to extend a layout. It does not offer a setting.
- Refs:
  - https://docs.allauth.org/en/latest/common/templates.html
  - https://docs.allauth.org/en/latest/account/configuration.html

### django-unfold
- Mechanism: a single `UNFOLD = {...}` settings dict. Keys include `SITE_TITLE`, `SITE_LOGO`, `SITE_ICON`, `STYLES` and `SCRIPTS` (lists of callables or URLs), `COLORS`, `SIDEBAR` and `TABS`. Values can be dotted-path callables, evaluated per request.
- Templates (`unfold/layouts/base.html`, `base_simple.html`) are also overridable by path, with the usual admin-style blocks.
- Lesson: declarative settings for assets and branding avoid forcing hosts to replace templates. Settings values that are callables of `request` let the host decide at render time.
- Refs:
  - https://unfoldadmin.com/docs/configuration/settings/
  - https://github.com/unfoldadmin/django-unfold

### django-cms
- Mechanism: `CMS_TEMPLATES` is a setting listing `(template_path, label)` pairs. Each host template extends the host's own `base.html` and places `{% placeholder %}` tags. The CMS does not ship a shell. It requires the host's base to include `{% cms_toolbar %}` and sekizai `{% render_block "css" %}` and `{% render_block "js" %}`.
- Sekizai lets fragments from any template push assets (`{% addtoblock "js" %}`) into the host document's head or body without block inheritance.
- Lesson: when the host owns the document, the package asks for a small set of required tags in the host base. A setting names the templates in use. Sekizai-style asset registration is an alternative to blocks for injected CSS and JS.
- Refs:
  - https://docs.django-cms.org/en/latest/reference/configuration.html#cms-templates
  - https://docs.django-cms.org/en/latest/how_to/install.html
  - https://django-sekizai.readthedocs.io/

### django-oscar
- Mechanism: override by path. `oscar/base.html` is the document. `oscar/layout.html` and `oscar/page.html` extend it. Page templates extend `oscar/layout.html`. Hosts fork the tree with `OSCAR_MAIN_TEMPLATE_DIR` or by placing `templates/oscar/...` ahead of the package in `DIRS`. Oscar ships a `fork_app` management command to copy templates and apps.
- Blocks include `tracking` (a dedicated analytics slot), `extrastyles`, `extrahead`, `mainstyles`, `navigation`, `header`, `content_wrapper`, `content`, `footer`, `scripts`, `extrascripts`, `onbodyload`.
- Lesson: a dedicated `tracking` block is a precedent for the analytics slot FLS wants. Header and footer slots as blocks are normal.
- Refs:
  - https://django-oscar.readthedocs.io/en/latest/howto/how_to_customise_templates.html (Oscar docs, "Customising templates" section)
  - https://github.com/django-oscar/django-oscar/blob/master/src/oscar/templates/oscar/base.html

### django-crispy-forms
- Mechanism: `CRISPY_TEMPLATE_PACK` selects a directory of templates (`bootstrap5/`, `tailwind/`), and `CRISPY_ALLOWED_TEMPLATE_PACKS` whitelists them. Per-form overrides come from `FormHelper` attributes.
- Class hooks are Python attributes: `form_class`, `label_class`, `field_class`, `html5_required`, `form_tag`. Packs are separate packages (`crispy-bootstrap5`, `crispy-tailwind`).
- Lesson: a setting naming a template namespace, plus per-use class attributes in Python, is the clearest model for class hooks. It does not cover a document shell.
- Refs:
  - https://django-crispy-forms.readthedocs.io/en/latest/install.html
  - https://django-crispy-forms.readthedocs.io/en/latest/form_helper.html

### django-filer
- Mechanism: it lives inside Django admin. Its templates extend `admin/base_site.html` (or `admin/change_list.html` and similar). A host reskins it by overriding the admin base, not by anything filer-specific. Settings (`FILER_*`) cover storage and thumbnails, not layout.
- Lesson: nothing new. Inheriting an upstream shell the host already customises is the cheapest approach.
- Ref: https://django-filer.readthedocs.io/en/latest/settings.html

### django-debug-toolbar
- Mechanism: no template nesting. A middleware injects the toolbar HTML before `</body>`. Its templates (`debug_toolbar/base.html`) form a self-contained fragment.
- Config via `DEBUG_TOOLBAR_CONFIG`: `SHOW_TOOLBAR_CALLBACK`, `ROOT_TAG_EXTRA_ATTRS`, `INSERT_BEFORE`, and others. Extra attributes on the root tag are the class and attribute hook.
- Lesson: injection suits overlays and toasts that do not need to sit inside the host layout. It cannot place a nav or `<main>`.
- Refs:
  - https://django-debug-toolbar.readthedocs.io/en/latest/configuration.html
  - https://django-debug-toolbar.readthedocs.io/en/latest/installation.html

### django-two-factor-auth
- Mechanism: `two_factor/_base.html` extends the host's `base.html`, so the package nests inside the host document by convention. Its pages extend `_base.html` and fill `content`. A variant `_base_focus.html` exists for a focused layout. Hosts override any template by path.
- There is no setting for the parent. The fixed name `base.html` is the contract.
- Lesson: simplest nesting, with a hard-coded parent name. It breaks when the host's base has a different name or lacks a `content` block. This is the gap a configurable parent closes.
- Ref: https://django-two-factor-auth.readthedocs.io/en/stable/configuration.html and https://github.com/jazzband/django-two-factor-auth/tree/master/two_factor/templates/two_factor

### Saleor
- Not applicable. Saleor's dashboard is a React app over GraphQL, with no Django template shell to nest. It is excluded from the comparison.

### Pinax themes
- Mechanism: fixed-name convention. Pinax apps extend `site_base.html`, which the host project provides. The theme package (`pinax-theme-bootstrap`) ships `theme_base.html`, and the host's `site_base.html` extends it.
- Blocks: `head_title`, `extra_head`, `body_class`, `body`, `content`, `footer`, `scripts`, `extra_body`.
- Lesson: a contract on a host-provided template name with a documented block list. It is the same shape as two-factor but explicit, with a theme layer in between.
- Ref: https://github.com/pinax/pinax-theme-bootstrap

## Patterns across all of them

1. **Override by path is universal, and settings for the parent are rare.** Only crispy (template pack) and Unfold (settings dict) use settings. Admin, Wagtail, Oscar, allauth and two-factor all use path overrides or a fixed parent name. A setting-driven parent template, as FLS decided, is a small, uncommon improvement. It sidesteps forcing the host to shadow a package file.
2. **Split document from furniture.** Wagtail (`skeleton` vs `base`), admin (`base` vs `base_site`), Oscar (`base` vs `layout`) and allauth (`layouts/base`) all put `<html>`/`<head>`/`<body>` in one template and nav and main in another. With a configurable parent, the package's default document template maps to the skeleton, and the shell maps to the furniture.
3. **Standard slots**: `title`, `extra head/css`, `extra scripts`, `body class`, `header`, `footer`, `content`. Oscar has a dedicated `tracking` block for analytics.
4. **Class hooks take three forms**: a `body_class`-style block (admin, Wagtail, Pinax), Python attributes or settings (crispy `FormHelper`, debug-toolbar `ROOT_TAG_EXTRA_ATTRS`), and overridable element templates (allauth `{% element %}`). Blocks are the cheapest in plain Django templates. A setting or context variable gives the host a way to add classes without overriding a template.
5. **Asset injection without block inheritance**: sekizai (CMS), Wagtail hooks, Unfold `STYLES`/`SCRIPTS`, and the debug-toolbar middleware. These suit the toasts and overlays in the shell.

## Implications for the decided approach

- A variable `{% extends %}` is plain Django. The parent name must reach the template context from a context processor or a view mixin, with a package default document template.
- Provide a default document template that exposes the standard slots listed above, so hosts can copy it, or extend theirs and supply the same block names.
- Document a required-blocks contract, as django-cms does for `cms_toolbar` and sekizai. Say which block names a host parent must define (for example `content`, `extra_head`, `extra_scripts`, `body_class`), and what happens if one is missing. Django silently drops blocks the parent does not define.
- Offer class hooks as blocks, plus an optional context or setting for extra classes on the wrapper, body and main, in line with the crispy and debug-toolbar precedents.
- Keep one documented override point. allauth's move to a single layout template is a good model.

status: ok
