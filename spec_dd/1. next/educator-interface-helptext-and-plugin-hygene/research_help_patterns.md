# Research: contextual help patterns (toggletip, hover, popover) and help-text writing

Unit for the helptext spec. Context: an optional help icon on panels, tab headings, data table column
headers, fields and buttons. Owner wants tap on mobile, hover on larger devices, and content that is
mostly text but may later hold diagrams, animations and non-clickable illustrations of buttons.
The earlier decisions in `../educator-interface-contextual-help/idea.md` stand (real `<button>` with an
accessible name, opens on click/tap/keyboard, Esc closes and returns focus, help never holds the only
copy of a consequence, tooltips only label icon-only buttons). I did not re-read that idea file in
full; the settled points are taken from the brief.

Caveat: `research_comparable_systems.md` section 2 does not exist at the path given. The nearest file,
`../educator-interface-full-polish/comparable-systems-learner-management.md`, covers learner-admin
actions and nothing on help placement, so it adds nothing here.

## 1. Patterns

### Tooltip vs toggletip vs popover

| Pattern | Trigger | Content | Use |
| --- | --- | --- | --- |
| Tooltip | hover + focus | short, non-interactive, supplementary | label an icon-only button |
| Toggletip | click / Enter / tap | text, may be richer | supplementary "what is this" help behind an "i" button |
| Popover / dialog | click | interactive content (links, buttons) | anything the user must act on |

- Inclusive Components: a tooltip is "a last resort"; a toggletip is a small "i" `<button type="button">`
  with an accessible name, plus an empty `role="status"` live region beside it that is filled on click.
  Do not use `aria-describedby` on the toggle button (the text would be read before the user asks for
  it). Close on Esc, outside click or blur. Never put links or buttons in either. Tooltips fail on touch
  because focus and active coincide. Do not use `title`. https://inclusive-components.design/tooltips-toggletips/
- Carbon draws the same line: tooltip = hover/focus, non-interactive, non-essential, Esc dismisses;
  toggletip = click/Enter, can hold interactive content, built on the disclosure pattern. Vital info
  goes in always-visible helper text. https://carbondesignsystem.com/components/tooltip/usage/
- Primer: tooltips only on interactive elements, only for icon-only controls (`label`) or short
  supporting `description`; prefers persistent content, modal for long content, or a summary
  disclosure. https://primer.style/product/components/tooltip/guidelines/
- Polaris (via Shopify docs and a search extract): tooltips are for brief, non-essential text, not
  available on touch, no links or buttons; richer or interactive content moves to a popover or visible
  content. https://shopify.dev/docs/apps/build/app-home/migrate-from-polaris-react/tooltip
- Adobe Spectrum separates "contextual help" (info icon plus popover) from tooltips; advises against
  making disabled controls hoverable to explain why they are disabled. https://spectrum.adobe.com/page/contextual-help
- Microsoft: tooltip text must be supplemental, never essential; no interactive controls and no images
  that look interactive inside a tooltip; errors/warnings/status belong elsewhere (flyout). This
  matters for the owner's "non-clickable illustrations of buttons": they are allowed only if they
  do not look clickable. https://learn.microsoft.com/en-us/windows/apps/design/controls/tooltips
- GOV.UK `details`: use for content only some users need, never for what most users need; link text
  short and descriptive. This is the fallback for long help: an inline disclosure, not an overlay.
  https://design-system.service.gov.uk/components/details/

### WCAG 1.4.13 (Content on Hover or Focus, AA)

Any content that appears on hover or focus must be: dismissible without moving pointer or focus (Esc),
hoverable (pointer can move onto the content without it vanishing), persistent (stays until hover or
focus leaves, or it is dismissed). A click-opened toggletip is not hover content, but any hover
preview we add is, so the preview must meet all three. https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus.html

### Popover API and browser support (as of Dec 2026)

- `popover` attribute (`auto`, `manual`) and `popovertarget`: Baseline Widely available (since April
  2024). Gives top layer, light dismiss, Esc close, and focus return to the invoker for `auto`.
  https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/popover
  https://developer.mozilla.org/en-US/docs/Web/API/Popover_API
- `popover="hint"` and interest invokers (`interestfor`, which shows on hover, focus or long-press and
  is cancelled by Esc): shipped in Chrome 142 (Oct 2025). Firefox and Safari desktop support I could not
  confirm; caniuse entries are inconsistent and MDN says it is not standardized. A polyfill exists.
  Treat as progressive enhancement only, not a dependency.
  https://developer.mozilla.org/en-US/docs/Web/API/Popover_API/Using_interest_invokers
  https://web.dev/blog/web-platform-10-2025
  https://caniuse.com/mdn-html_elements_button_interestfor
- Not checked: CSS anchor positioning support. Check caniuse before dropping a JS positioner
  (Alpine anchor plugin or Floating UI) for the bubble.

### Combining hover-to-preview with click-to-pin

Recommended model (my synthesis from the sources above; nothing cited documents this exact combination):

1. The trigger is always a real `<button>` (accessible name like "Help: <topic>") with `aria-expanded`
   and `aria-controls`. Click, tap, Enter and Space toggle a pinned state. This is the baseline and the
   only path touch and keyboard users need.
2. On devices with `@media (hover: hover) and (pointer: fine)`, `mouseenter` (with a short open delay,
   about 150 to 300 ms, and a close grace period) shows the same bubble as a preview; `mouseleave` hides
   it unless pinned. Touch devices never see a hover state, so tap is just the click.
3. Preview satisfies 1.4.13: Esc dismisses, the bubble is inside the same wrapper as the button so the
   pointer can travel onto it, and it persists until the pointer leaves both. Focus alone also opens it
   only if we want parity with tooltips; the settled rule is click/keyboard, so keep focus non-opening.
4. Click while previewing pins it (does not close it). Pinned closes on Esc (focus back to the
   button), second click, outside click, or opening another help bubble. Only one open at a time.
5. Announcement: either the `role="status"` live-region pattern (Inclusive Components) or, simpler
   for text-only, plain disclosure (`aria-expanded` plus the bubble placed right after the button in
   DOM order so it is reached by Tab/reading order). Pick one; do not do both.
6. Rich content: if the bubble contains only text and non-interactive images/animation, a toggletip
   suffices (give images `alt` or `aria-hidden` for pure decoration; animations need a pause control or
   `prefers-reduced-motion` respect, WCAG 2.2.2). If it ever contains links or buttons, hover preview
   must be off (the pointer cannot be allowed to wander out) and the bubble becomes a non-modal
   popover/dialog with `role="dialog"`, focus moved in, and Esc/return-focus. Illustrations of
   buttons need a visibly non-button style (no hover state, no cursor pointer, a caption) and `aria-hidden`.
7. Native route: a `popover="auto"` element plus `popovertarget` gives top layer (no clipping inside
   table headers, overflow-hidden panels, sticky headers), light dismiss and Esc for free, so it is
   the best base for the pinned state. Hover preview is added by script (not `hint`/`interestfor`).
   Top layer matters for column headers inside scrolling tables.
8. Mobile: the bubble must fit narrow screens (max width about 90vw, flip/shift placement); consider a
   bottom sheet for rich content. Touch target of the icon at least 24x24 CSS px (WCAG 2.5.8), ideally 44.

## 2. Where comparable products place contextual help

Evidence is thin; first-party guidance on column-header help is largely absent.

- Moodle: form-field help is a "?" icon beside the label, opening a short popup from a `<name>_help`
  language string, with an optional "More help" link (`_link`). Guidance: short and simple, no headings,
  links, bold or tables. Not used in table headers. https://docs.moodle.org/dev/Help_strings
- Carbon: definition tooltips suit compact spaces like data tables where extra icons clutter; its page does
  not discuss column headers specifically. https://carbondesignsystem.com/components/tooltip/usage/
- Atlassian: search found no current Atlassian Design System guidance on info icons or column
  headers (only legacy AUI "in-product help patterns"; help text is dismissible only if reachable
  again). https://aui.atlassian.com/aui/9.9/docs/in-product-help.html
- Red Hat: very short, link-free text suits a tooltip; longer text, headings, images or links go in a
  popover. https://ux.redhat.com/elements/popover/guidelines
- SAP and JetBrains: inline help in a compact popover beside an icon, must not cover its trigger;
  warns against too many help icons, and prefers inline help text for rarely used settings.
  https://www.sap.com/design-system/cx-ux-best-practice-guide/components/inline-help/general
  https://plugins.jetbrains.com/docs/intellij/context-help.html
- Not verified (no sources found): Material 3 (page fetch returned only a stub), GitHub (Primer
  covers only icon-button tooltips, above), Stripe dashboard, Canvas. Do not claim their patterns.
- Column header vs per row (inference from the above, not a cited rule): help that explains what a
  column means belongs once, on the header, because per-row icons repeat the same text and clutter.
  Per-row help is only for row-specific states (why this row is disabled), and Spectrum says that
  should be visible text, not hover on a disabled control. A sortable header already has a button
  (sort), so the help icon must be a separate sibling button, not nested inside the sort button.

## 3. Writing rules for contextual help text

Seeds for a portable helptext-authoring skill. Each rule has its source.

1. Say only what the label cannot. Do not repeat visible text. (Microsoft tooltips page; Primer says
   remove tooltips duplicating visible content.)
2. Keep it supplementary: if the user needs it to finish the task or avoid harm, put it in the page,
   field hint, or confirm dialog, not behind an icon. (Microsoft, Carbon, Primer, Polaris.)
3. Length: GOV.UK hint text is one short sentence, no full stop, because screen readers read it whole;
   Intuit caps tooltips at 3 lines (body 130 characters); Michelin at 3 sentences; Moodle "short and
   simple". Suggested house limit: 1 to 3 short sentences, about 200 characters. Longer goes to a
   disclosure or a docs link. https://design-system.service.gov.uk/components/text-input/
   https://contentdesign.intuit.com/product-and-ui/tooltips/ https://designsystem.michelin.com/components/tooltip
4. Plain text first: no headings, bold, tables (Moodle), no links inside tooltips (GOV.UK hint,
   Microsoft, Carbon). Links only if the bubble is a proper popover.
5. Sentence case; complete sentences with punctuation for definitions and instructions, fragments
   only for icon-only labels (Carbon, Dynatrace https://developer.dynatrace.com/design/components/overlays/Tooltip/usage/).
   Icon-only button labels are one or two words naming the action (Carbon).
6. Voice: succinct and directive (Carbon); active, second person, name the action and the outcome
   ("Hides this learner from the cohort list"), not the mechanism.
7. Name things as the UI shows them: use the exact visible label of the button or column, in the same
   case, and the product's own terms (learner, cohort, registration), never a synonym.
8. Explain what and why, not how to operate the control; leave consequences, irreversibility and
   "are you sure" to the confirm dialog, and let help say what the thing is for.
9. Do not use help for errors, warnings or status (Microsoft); do not explain why a control is
   disabled in a hover on that control (Spectrum); show that text inline.
10. Add help sparingly: one icon per panel, tab, column or field only when the label is genuinely
    ambiguous; too many icons clutter (JetBrains). If many fields need help, the labels are the bug.
11. Make help scannable in one glance; screen reader users hear it in full, so front-load the key
    fact and cut filler ("This is where you can...").
12. Do not put the only copy of anything in help (project rule, consistent with all sources).

## Open points for the spec

- Choose live-region toggletip vs `aria-expanded` disclosure for the announcement (section 1, step 5).
- Decide whether to use native `popover="auto"` as the base or an Alpine-only component; the project
  stack (Alpine, HTMX) works with either, and HTMX swaps must not leave orphaned open bubbles.
- Decide the hover delay and whether hover applies to column-header icons inside scroll containers.
- Rich-content tier (diagrams, animations, button illustrations): define later, but the component
  API should leave a slot and a "no hover when interactive" switch now.

status: ok
