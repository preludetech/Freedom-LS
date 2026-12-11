# Prior art: panel-framework-shell-adoption

Limits: this worker had no shell tool, so `git log` on the shell templates was not run. The history below comes from the done specs, the comments in `_base_interface.html` and the installed package. No CHANGELOG ships in the installed package, only `CUSTOMISING.md`.

## Here: has FLS tried to adopt the package shell before?

No. It was considered and deferred twice.

- `extract_panels_framework-5-package-and-install` spec (`spec_dd/3. done/2026-12-06_10:06_extract_panels_framework-5-package-and-install/1. spec.md` line 45) says "Keeps its own shell templates and its own Tailwind build. No FLS template changes." The package's default shell, compiled CSS and vendored scripts are "unused here", per `claude_plugins/fls-dev/skills/panel-framework/SKILL.md` lines 44-47.
- The same spec's `todo.md` line 37 has a user decision item: "Decide whether FLS's educator and account shells should later be rebuilt on the package's `panel_framework/shell/base.html`. They still carry their own copy." This idea is that decision's outcome.
- Spec 5's QA report (B1 to B12) is about panels, dialogs and the toolbar. None of the bugs is about the shell. Its test 1.2 gives the shell behaviour to preserve: the side panel rises as a bottom sheet with no header and no close control, a backdrop tap closes it, and Esc closes it. Desktop keeps the sidebar static.
- `extract_panels_framework-4-template-contract` (done) copied the side-panel layout from FLS's two inline `<style>` blocks (`_base_interface.html` lines 16-136 and 155-184) into the package. Its plan says `_base_interface.html` "is not" changed. Its spec says the FLS `page_title.html` became "a single include of the framework's", so `_base_interface.html`, `cotton/content-header.html`, `educator_interface/_shell.html` and the learner templates stayed unchanged. The package shell was therefore built as a copy of FLS's shell with the FLS header, footer and `c-content-header` stripped out. That is the drift risk this idea names.
- Spec 4 also records a finding: "Shell layout CSS never reaches a host". A side-panel layout that lives only in the package's own build does not reach a host's Tailwind build. Check that the package shell's `.side-panel-grid` and `.side-panel-dialog` rules reach FLS after adoption. FLS compiles the package CSS into its own build (see the skill, "Shells, scripts and CSS"). A change to the package's CSS sources needs `npm run panel_framework_css` in the package.

## Here: why `_base_interface.html` is the way it is (regression history, from its own comments)

These are fixes already paid for. A move onto the package shell must not undo them.

1. **Cascade layers.** The side-panel rules are in `@layer components` rather than utilities. The file says that written as utilities they "landed in the wrong layer twice — see the grid-columns and max-height comments — and silently broke the layout."
   - Grid columns: `.side-panel-grid` owns `grid-template-columns` so the desktop two-column rule wins. A utility-layer `grid-cols-*` would override it whatever the specificity.
   - Max-height: the UA caps on a modal `<dialog>` are cleared in the `<style>` block (`max-height: none; max-width: 100vw`), not by `max-h-none` or `max-w-none` utilities. As utilities they beat the bottom sheet's 85vh and the drawer's 24rem caps. The sheet then grew off the top of the screen and the drawer ignored its width.
2. **Animation target.** The animation is on the `<dialog>` itself. Animating `.side-panel-body` made the bottom sheet flash near the centre for a frame, then jump down. The cause was a circular height dependency between `height:100%` and `height:auto`.
3. **Pinning.** Positioning is ungated by `[open]`, so the panel stays pinned through the close transition. `display: flex` is gated on `[open]`, so closed panels stay `display:none`.
4. **Sidebar as a band.** The `:has(> .side-panel-dialog[open])` grid rule comes from an earlier bug in which a JS-maintained attribute went stale and the sidebar rendered as a band above the content.
5. **No-script fallback.** `@media (scripting: none)` shows the navigation dialog docked, and a static block below lg. It uses the scripting media feature, not `<noscript>`, because htmx history restore parses a saved copy with scripting off. That turns a `<noscript>` block's styles live on a scripted page. The dialog needs `data-shell-navigation` and the `.side-panel-grid > .side-panel-dialog[data-shell-navigation]` selector. Check that the package's `shell/navigation.html` emits both. It does include `data-shell-navigation` per spec 4.
6. **`--sidebar-top`.** It is set by the `sidePanel` controller on the `x-data` wrapper. The dialog must not set its own inline value, which would pin the docked panel at `top: 0`.
7. **Flush-left educator layout.** The wrapper comment says the educator interface "overrides `shell_class` and `grid_class` to drop the padding and the gap, gives the sidebar body its own border through `sidebar_body_class`, and lets its content column carry its own padding; `main_class` colours the column." The package shell has none of these hooks. `px-4 sm:px-6 lg:px-8`, `lg:gap-12` and `<main id="interface-main" class="flex-1 min-w-0">` are hard-coded. Templates under the shell use `<c-page flush="true">` so padding is not doubled.
8. **Footer.** FLS overrides `{% block footer %}` with the compact footer bar. Its comment says a full-bleed footer would make a learner scroll a viewport of pinned sidebar. The package shell has no footer slot.

## What FLS's shell has that the idea does not list

`_base_interface.html` is more than the wrapper, grid, dialog and `<main>`:

- It renders `c-content-header` with a mobile toggle button, `breadcrumbs`, `header_extra` and `page_title` blocks. The package's `content_header` block only includes `breadcrumbs.html` and `page_title.html`.
- It has `quick_view_host` and `modal_host` blocks outside `#interface-main`, so overlays survive an htmx swap of `#main-content`. The package has one `overlays` block inside the wrapper.
- It includes `partials/analytics_events.html` inside `#interface-main`.
- Its main region is a `<div id="interface-main">`, while the package uses `<main id="interface-main">`. FLS's footer comment says putting the footer inside `<main>` would lose the landmark. Moving to `<main>` changes the landmark structure, so check the footer stays outside it.
- It has about 20 FLS-only blocks: `shell_class`, `grid_class`, `sidebar_class`, `sidebar_storage_key`, `sidebar_mobile_only_attr`, `sidebar_presentation`, `sidebar_heading_aria`, `sidebar_body_class`, `sidebar_body_top_pad`, `sidebar_content`, `main_class`, `header_width`, `content_header_top`, `panel_toggle`, `panel_toggle_label`, `panel_toggle_icon`, `breadcrumbs`, `header_extra`, `page_title`, `footer`. The answers file renames only the blocks the two shells both have. Plan for the rest explicitly.
- It sets a per-shell `sidebar_storage_key`. The package hard-codes `panel-framework-sidebar`. Two interfaces sharing a storage key would share their open or closed state.
- Package block names are `head_title`, `styles`, `scripts`, `alpine_components`, `head_extra`, `messages`, `navigation`, `content_header`, `content` and `overlays` (installed `panel_framework/shell/base.html` and `CUSTOMISING.md` line 71).

## Here: the package side

- The installed shell (`panel_framework/templates/panel_framework/shell/base.html`) is a whole document: `<!DOCTYPE>`, head, `<body class="min-h-dvh" hx-headers=...>`. `CUSTOMISING.md` documents three ways to customise: override one piece by path, extend and fill a block, or write your own page and include the pieces. The third is a cheaper option for FLS: FLS's `_base_interface.html` could include `shell/navigation.html`, `shell/overlays.html` and the other pieces and keep its own markup. That route needs no package change, but it only removes some of the duplication. The decided plan in `answers.md` is the configurable parent.
- `CUSTOMISING.md` line 82 warns: overriding `shell/sidebar.html` must keep the `scope_switcher.html` include behind `{% if request.panel_scope_config %}`, or the organisation switcher disappears. It also says the block set is keyed to names that the component reference page extends (`panel_framework/reference/base.html`). A new parent-template hook must keep that page working.
- `minimal_shell.html` extends `shell/base.html` "for one release" (spec 5). Check whether it is still shipped before relying on it.
- The package's compiled stylesheet is committed and stale-checked by a test and CI. Adding class hooks to templates changes Tailwind class scanning, so the package's `npm run panel_framework_css` must be re-run and the CSS committed in the same change. FLS's pin is now `v0.5.0` (spec 5 upgrade notes). This work needs a new tag, and the upgrade notes need `changed_packages`, `requires_template_review: true` and `requires_tailwind_rebuild: true`.
- `panel_framework_view` takes no `template_name` by default and renders `shell/base.html`. FLS passes its own shell (`educator_interface/interface.html`, `accounts/account_page.html`). Moving FLS onto the package shell means rewiring these.

## Here: QA and feedback precedents about layout

- `spec_dd/3. done/2026-05-05_17:24_layout-spacing-cleanup` and `2026-10-08_06:54_educator-interface-looks-good` (with a `human_qa_report.md`) are the earlier layout and padding passes. They fixed the educator spacing that the flush-left layout now depends on. I did not read them in detail. The spec author should skim them for the padding rules (the "Padding and phones" section of the panel-framework skill) before changing wrapper classes.
- The skill's QA expectations (lines 142-145 and 211-212) are the checks to compare against: the side panel is "shell navigation, not a framework sheet", has no header or close control, and closes by a backdrop tap, Esc or device-back. Set-password and reauthenticate keep the entrance layout with no sidebar. Adopting the package shell must not give the entrance layout a sidebar.
- Earlier shell bugs: `2026-03-16 bugfix-expandable-sidebar` and `bugfix-expandable-sidebar-button-jumps-around`, `2026-04-24 bugfix-cant-expand-toc-on-course-page`, `2026-05-05 fix-fouc-and-empty-sections`. These are regression candidates for the learner course page's sidebar and flash-of-unstyled-content. The learner course layout (`_course_base.html`) has the course outline in the sidebar, so a before and after check there matters.

## Elsewhere: pitfalls when a reusable Django app changes base-template structure

Shallow search only. Findings, with sources:

- A base template shipped inside a reusable app forces every host to supply its own base template with the app's required block names. A django-users thread suggests `include` rather than `extends`, so the host supplies the page layout. This supports the CUSTOMISING.md "include the pieces" route as a fallback. <https://groups.google.com/g/django-users/c/V1yXljn5IyI/m/IifmH0jZrjoJ>
- Hosts have to copy a whole template to change one block, which makes block names a public contract. Renaming a block silently orphans a host's override, because Django does not error on a `{% block %}` that no parent defines. <https://groups.google.com/g/django-developers/c/AlMn1WweDN8/m/-kS2wOThAwAJ>
- Django's override rules: project `DIRS` are searched before `APP_DIRS`. An override can extend a template of the same name. `{{ block.super }}` keeps the parent's content. <https://docs.djangoproject.com/en/stable/howto/overriding-templates/>
- `{% extends %}` accepts a variable, so a configurable parent is supported. The parent must define every block the child fills, and a child's blocks outside any block of the parent are dropped silently.

Implications for this spec:

- Add a test that no FLS template fills a block name that the new parent does not define. The block rename in `answers.md` is the biggest silent-breakage risk.
- Downstream projects that override FLS's `_base_interface.html` blocks need an upgrade note. This is already planned.

## Summary for the spec author

1. No earlier attempt exists. Spec 5 chose "No FLS template changes" on purpose, and spec 4 copied the shell from FLS.
2. The idea lists fewer differences than there are. Add the content header and toggle, `quick_view_host` and `modal_host`, analytics events, per-interface storage key, the footer override and the `<div>` versus `<main>` landmark.
3. The cascade-layer, max-height and grid-columns fixes in `_base_interface.html` are the regression hotspots. The before and after screenshots at 375, 768 and 1920 should also cover the bottom sheet open, the drawer open, an entrance-layout page and a no-script render.

status: ok
