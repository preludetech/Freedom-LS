# Research: UX patterns for an app-shell refactor (panel-framework-shell-adoption)

Scope: patterns the refactor must preserve or reproduce. Drawn from established guidance (WAI-ARIA APG, MDN, GOV.UK, Material, Carbon) and common practice. URLs were cited from knowledge and not re-fetched in this run, so check them before quoting.

## 1. App-shell layout patterns

- Canonical shell: site header (top), side navigation (left), `<main>` (content), footer (bottom). Variants:
  - Docked sidebar beside a scrolling main, with the header spanning the full width above both. Carbon's UI shell is the reference: https://carbondesignsystem.com/components/UI-shell-header/usage/ and https://carbondesignsystem.com/components/UI-shell-left-panel/usage/
  - Material navigation drawer (standard/docked, modal on small screens), rail and bottom sheet: https://m3.material.io/components/navigation-drawer/overview and https://m3.material.io/components/bottom-sheets/overview
- Full-height vs padded:
  - A "full-bleed" app layout (educator: flush-left, full height, no outer padding) puts spacing on the inner regions (the panel and main), not on an outer container. A padded "page" layout (account, learner course) centres content in a max-width container with outer gutters.
  - The shell needs two things to support both: a wrapper class hook (container width and padding) and a body class hook (flex or grid direction, min-height). This is why the package needs class hooks and not a flag. Fixed classes force one look.
  - Use `min-height: 100dvh` rather than `100vh` for full-height layouts. Mobile browser chrome makes `100vh` taller than the visible area. MDN: https://developer.mozilla.org/en-US/docs/Web/CSS/length#viewport-percentage_lengths
- Sticky header with sidebar:
  - Common approach: `position: sticky; top: 0` on the header. The sidebar is `position: sticky; top: <header height>; height: calc(100dvh - header height)`, or a grid column that scrolls itself. Sticky only works if no ancestor sets `overflow` other than `visible`. A wrapper-class change can silently break sticky.
  - Anchor targets under a sticky header need `scroll-margin-top`. A skip-link target must not hide under the header.
- Footer placement: a flex column on body with `main { flex: 1 }` keeps the footer at the viewport bottom on short pages. Check that footer position is unchanged on short pages, since that is where a wrapper-class change most often regresses.
- Header and footer slots: put them in the host document (the configurable parent) and keep the shell for region layout only. This matches the chosen design: `_base.html` owns header, footer, analytics and toasts, and the shell lives inside it. Template composition guidance: https://docs.djangoproject.com/en/stable/ref/templates/language/#template-inheritance

## 2. Accessibility that must survive the move

Landmarks (https://www.w3.org/WAI/ARIA/apg/practices/landmark-regions/ and https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/landmark_role):
- Exactly one `<main>` per page, not nested in `<article>`, `<aside>`, `<header>`, `<footer>` or `<nav>`. Check that the new shell and `_base.html` do not both emit `<main>` after the header and footer slots are added.
- `<header>` and `<footer>` are `banner` and `contentinfo` only when they are not descendants of `article`, `aside`, `main`, `nav` or `section`. If the site header slot ends up rendered inside the `<main>` or a wrapper section, the landmark role is lost. This is a real risk when slots are added.
- Each `<nav>` needs a distinct accessible name when there is more than one (`aria-label="Primary"`, `aria-label="Course"`). The side panel nav and any header nav must stay distinguishable.
- Side panel as `<aside>` (complementary) or `<nav>`: keep whichever role it has today. Do not change it in a refactor.

Skip links (https://www.w3.org/WAI/WCAG22/Techniques/general/G1.html, https://webaim.org/techniques/skipnav/, GOV.UK https://design-system.service.gov.uk/components/skip-link/):
- The skip link is the first focusable element in the body, targets `#interface-main`, and is visible on focus. GOV.UK puts it before the header. If the header moves into a slot below the shell wrapper, the skip link could end up after the header's links. Keep DOM order: skip link, header, nav, main.
- The target needs `tabindex="-1"` if it is not natively focusable, so focus actually moves in all browsers. Keep `id="interface-main"` exactly. Tests, skip links and possibly JS reference it.

Dialog focus handling (https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/ and https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog):
- With `<dialog>` and `showModal()`: focus moves into the dialog, the rest of the page becomes inert, Esc closes, and focus returns to the invoking element. Check these survive.
- On desktop the same content is docked, not modal. The common trap is a `<dialog open>` that is not modal (no focus trap, no inert background), or content that is a `<dialog>` at every width. Check both modes.
- The opener button needs `aria-expanded` and `aria-controls`, an accessible name, and must be hidden at desktop widths. A close button inside the dialog needs a name.
- HTMX swaps: if the navigation or main is swapped by HTMX, focus and `aria-current` state must be restored. Keep `hx-` target ids stable.
- Respect `prefers-reduced-motion` for the sheet and drawer transitions: https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion

## 3. How responsive side navigation typically behaves

- Desktop (large): docked, always visible, takes a fixed or resizable column. No toggle.
- Tablet (medium): either docked and collapsible (rail) or modal drawer. Material guidance: modal drawer below the expanded window-size class, standard drawer at expanded and larger: https://m3.material.io/foundations/layout/applying-layout/window-size-classes
- Mobile: modal drawer (side, over content with scrim) or bottom sheet. Scrim click and Esc dismiss. Body scroll is locked while open (`<dialog>` modal handles it via inert, but scroll lock may need `overscroll-behavior` or a class).
- The FLS panel uses a bottom sheet for some content and a side drawer for others on mobile. The breakpoint at which the dialog becomes a docked column is a critical value. It must remain the same Tailwind breakpoint in the shell CSS. A breakpoint off by one at 768 changes the layout exactly at a test viewport. Verify the 768 viewport carefully because it sits on the usual `md` boundary (`min-width: 768px`).
- A resize across the breakpoint while the dialog is open should close the modal or re-dock it without leaving the page inert. Test this once.
- Pattern references: GOV.UK has no sidebar shell but covers the "mobile navigation as disclosure" pattern https://design-system.service.gov.uk/components/header/ ; Carbon side-nav https://carbondesignsystem.com/components/UI-shell-left-panel/usage/ ; Adrian Roselli on dialog vs disclosure for nav https://adrianroselli.com/2020/05/disclosure-widgets.html

## 4. How teams verify "looks the same"

- Before/after screenshots at fixed viewports. Take the "before" on the old commit and the "after" on the branch with the same data, same fonts, same time (freeze clock, seed data) and animations disabled. Tools: Playwright `toHaveScreenshot` (https://playwright.dev/docs/test-snapshots) with `maxDiffPixels` or `threshold`, `animations: "disabled"`, `fullPage: true` and masks for dynamic regions; also Percy, Chromatic, or BackstopJS (https://github.com/garris/BackstopJS). For a one-off, diff PNGs with ImageMagick `compare -metric AE` or pixelmatch.
- Matrix for this spec: 3 layouts (educator, account, learner course) x 3 widths (375, 768, 1920) = 9 pairs. Add states that screenshots of the resting page miss: mobile dialog open (sheet and drawer), a short page (footer position), a long page scrolled (sticky header and sidebar), and keyboard focus on the skip link.
- Complement pixels with structure, which is cheaper and more precise to fail on:
  - DOM landmark assertions in Playwright: `page.get_by_role("main")` count equals 1; `banner`, `contentinfo` and `navigation` counts and names equal before and after; `#interface-main` exists. An accessibility-tree snapshot (`locator.aria_snapshot()` / `toMatchAriaSnapshot`, https://playwright.dev/docs/aria-snapshots) before and after is a strong check.
  - Computed-style or bounding-box comparison for key elements (wrapper, side panel, main, footer): `getBoundingClientRect` at each viewport. Catches padding and full-height drift that a small pixel threshold hides.
  - Normalised HTML diff of the rendered output (strip whitespace, compare element tree and class lists). Class-hook changes show as intended diffs, and anything else is a regression.
  - axe-core automated scan before and after (https://github.com/dequelabs/axe-core, `@axe-core/playwright`). It flags duplicate landmarks and missing names.
- Keep the "before" captures in the scratchpad or spec folder, not in the repo test suite, unless the project wants permanent visual regression tests.
- Expect and document intentional diffs (for example class order, block rename). Review each remaining pixel diff manually. Anti-aliasing noise is below about 0.1 percent.

## 5. Implications for the spec

1. Class hooks are the right design. They let the educator layout stay flush-left and full height while account and course layouts stay padded. Defaults in the package should reproduce the current package look so other hosts see no change.
2. Place the header slot and footer slot outside `<main>` and outside any sectioning element, so `banner` and `contentinfo` roles stay. Put the skip link first in the DOM.
3. Keep `id="interface-main"`, the dialog id, the open and close control ids and the `hx-` targets unchanged. Add a test that fails if any is missing.
4. Keep the mobile-to-desktop breakpoint identical. Verify at 768 specifically.
5. Verification plan: 9 screenshot pairs, plus dialog-open states at 375 and 768, plus per-layout landmark and aria-snapshot comparison, plus an axe scan. Run before on the pre-change commit.
6. Renaming blocks (`extra_head` to `head_extra`, `sidebar_content` to `navigation`) is invisible to users but silent when missed: a block that no longer exists in the parent is dropped without error. Grep for old names and compare rendered output (for example the page `<title>` and head scripts) to catch silent drops.

status: ok
