# Research: known complaints (panel-framework-shell-adoption)

Scope note: this was a quick pass, with three web searches and the idea file. Items marked "from knowledge" are not backed by a fetched source. The searches did not reach Wagtail, allauth, unfold or crispy-forms issue trackers, so those are not covered.

## 1. Reusable-app base templates

Developer complaints that recur in this area (mostly from knowledge, consistent with the idea's own list):
- Forced full documents. A package shell that emits `<!DOCTYPE>` and `<html>` leaves the host no place for its own header, footer, analytics or toasts. This is the exact problem in the idea. The usual fix is a host-configurable parent template or a thin "content only" layer.
- Block name collisions and mismatches. Two templates use different names for the same slot (`extra_head` vs `head_extra`). A block the child defines but the parent lacks is silently dropped.
- Duplicate CSS/JS. When the host and the package each load their own stylesheet or script, the page ships both. HTMX, for example, may be initialised twice.
- Overriding by path. Copying a package template into the project to override it freezes the copy. After an upgrade it drifts from the package and nobody sees the divergence. The idea describes this: "The package and FLS can drift apart."

## 2. `{% extends %}` with a variable and template caching

- Django ticket #28825: `{% extends parent_name %}` does not re-resolve the parent when the variable changes. The reporter's workaround was to reset the loaders. https://code.djangoproject.com/ticket/28825
- Django ticket #26603: lazy objects stopped working as template names with the cached loader. A host-configurable parent set from a lazy setting is a candidate for this. https://code.djangoproject.com/ticket/26603
- Django ticket #13573: the cached loader's key ignores `template_dirs`, so the wrong template can be returned. https://code.djangoproject.com/ticket/13573
- Django ticket #24555: wrong content in inclusion tags when the parent template is a variable. https://groups.google.com/g/django-updates/c/apWWoS5Uigc/m/AnZpOQlx0pYJ
- Django ticket #15053: a variable `extends` name makes recursion hard to detect. https://code.djangoproject.com/ticket/15053

Implication: resolve the parent from a plain string setting or context value per request, and test it under the cached loader (the default when `DEBUG=False`). Do not use lazy objects or per-request values that change the parent.

## 3. Block renames breaking downstream templates silently

From knowledge: Django ignores a `{% block %}` in a child that the parent does not define. The content vanishes with no error, so a rename produces a blank region. Typical symptoms are a missing sidebar, missing scripts or missing page title. Mitigations in use are a test that renders each layout and asserts on expected markers, a template linter such as djlint or a custom check for block names, and keeping the old block names as aliases for one release.

For this spec: three layouts (`educator_interface/_shell.html`, `accounts/_account_shell.html`, `learner_interface/_course_base.html`) plus their child pages all rename blocks (`extra_head` to `head_extra`, `sidebar_content` to `navigation`). Grep every `{% block %}` in children of those three layouts, not only the three layouts themselves.

## 4. Tailwind class purging when classes move

- Tailwind scans only text files for complete class strings. Classes that arrive from a database are not detected. https://forum.djangoproject.com/t/wagtail-with-django-tailwind/12309
- django-tailwind needs explicit paths for Python files (v3 `content` globs, v4 `@source`). https://django-tailwind.readthedocs.io/en/latest/installation.html and https://django-tailwind-4.readthedocs.io/en/stable/installation.html
- Related reports: https://www.github.com/timonweb/django-tailwind/issues/190 and https://forum.djangoproject.com/t/forms-py-isnt-applying-tailwind-styles/36014
- General rules: https://tailwindcss.com/docs/detecting-classes-in-source-files
- Unverified: whether a package installed under `site-packages` is covered by the scan. The search found no confirming source. Test it.

Implication for this spec: class hooks work by the host passing class strings (context variables or settings) into the package shell. Those strings live in FLS files, which Tailwind scans if the file type is in its sources. A string built from fragments (`"p-" + n`) is not found. The package's own default classes live in site-packages. FLS's Tailwind build must have an `@source` entry for the package's templates, or the defaults get purged, which is the likeliest cause of a layout regression. The educator layout's flush-left, no-padding classes are the ones to check.

## 5. Side panels and drawers on mobile

- Body `overflow: hidden` does not lock scroll on iOS Safari (WebKit bug 153852). The `position: fixed` workaround loses the scroll position. The `body-scroll-lock` library reportedly broke on iOS 15 and later. Summary: https://dev.to/wdsega/component-deep-dive-38-drawer-focus-trap-inert-and-body-scroll-lock-4p8b
- `overscroll-behavior: contain` on the panel fixes scroll chaining in Safari 16 and later only.
- `100vh` on iOS Safari is the maximum viewport height, so the bottom of a panel is clipped behind the toolbar. `dvh`, `svh` and `lvh` need iOS 15.4 or later, so declare a `100vh` fallback first. Chrome's guidance prefers `svh` for drawer height so the sheet does not jump while the address bar resizes. https://developer.chrome.com/docs/modern-web-guidance/guides/ui-components/navigation-drawer.md.txt and https://medium.com/@tharunbalaji110/understanding-mobile-viewport-units-a-complete-guide-to-svh-lvh-and-dvh-0c905d96e21a
- iOS 26 report: a cart drawer still showed the page under the bottom bar and scrolled the background despite `dvh`/`svh`, `overscroll-behavior` and a scroll lock. https://community.shopify.dev/t/cart-drawer-shows-page-under-bottom-bar-background-scroll-how-to-fix-ios-safari-iphone-ios-26/22737
- Focus: focus escapes to the page behind. Recommended fixes are `inert` on the background and restoring focus on close. Focus restoration fails if the trigger was removed (the same dev.to piece).
- The idea's navigation uses `<dialog>`. From knowledge: `showModal()` gives focus trapping and Escape, but body scroll still needs handling. A `<dialog>` can leave a double scrollbar on desktop when the docked panel and the page both scroll. Also check `env(safe-area-inset-bottom)` padding on the bottom sheet, which needs `viewport-fit=cover` in the viewport meta tag.

## 6. Layout regressions after shell refactors

From knowledge, the typical regressions are:
- Doubled or lost padding or margin when a wrapper moves from the child to the parent, which is the educator flush-left case.
- `h-screen` or `min-h-screen` on both the host body and the package body, giving a double scrollbar or a page taller than the viewport once a site header and footer sit around a full-height panel. The fix is a flex column with `min-h-0` on the main region.
- Sticky and fixed positioning that breaks when an ancestor gets `overflow` or `transform`.
- z-index order between the site header, dialog and toasts.
- A duplicate element id, such as two `#interface-main`, once both shells render.
- HTMX targets that use `#interface-main` stop matching after the rename.

Mitigation: the idea's plan of before and after screenshots at 375, 768 and 1920 on three layouts fits. Add a screenshot of the open mobile panel and one with long content (scroll behaviour), since static pages hide scroll bugs.

## Gaps
Not searched: Wagtail, allauth, unfold and crispy-forms issues. Django admin's `extrastyle` and `base_site.html` override pattern was not checked.

status: ok
