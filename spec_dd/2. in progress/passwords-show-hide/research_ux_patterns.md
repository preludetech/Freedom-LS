# Research: UX patterns for a show/hide password toggle

Note on provenance: written from background knowledge of the cited sources. I did not re-fetch the pages in this run, so check the exact wording of quotes against the URLs before relying on it. Items marked (judgement) are my recommendation, not a sourced claim.

## Summary of recommendations

- Icon-only button inside the right edge of the input, with an accessible name that changes with state. Add a `title` as a sighted-user tooltip.
- Project decision stands: open eye while the password is hidden (click to show), eye-slash while it is visible. Note that the field is "state-labelled" and the icon shows the action. This is the less common convention, so the accessible name must say the action ("Show password" / "Hide password") and use `aria-pressed` carefully (see below).
- Default is always hidden on every page load and after a failed-submit re-render. The toggle never persists.
- Per-field toggles (decided). Each toggle controls only its own input.
- Make the toggle a real `<button type="button">`, at least 44x44 CSS px tap target (visual icon 20-24 px), reachable by keyboard after the input in tab order.
- Reserve right padding on the input so text never runs under the button, and keep the button clear of the error state border, help text and the browser's own reveal/autofill icons.

## 1. Icon-only vs text vs icon + text

- GOV.UK Design System password input: uses a text button, "Show" / "Hide", placed beside/on the right of the field, rather than an icon. Its reasoning is that text is unambiguous and works for all users, including those who do not recognise the eye icon. It is a component with a `govuk-password-input__toggle` button, `aria-controls` the input, and a visually hidden live region that announces "Your password is visible" / "Your password is hidden". https://design-system.service.gov.uk/components/password-input/
- Material Design (text fields, trailing icon): a trailing icon button inside the field is the standard pattern; Material uses `visibility` / `visibility_off` icons. https://m3.material.io/components/text-fields/overview and https://m3.material.io/components/text-fields/specs
- Apple HIG: iOS/macOS password fields rely on the system's own behaviour. HIG guidance on text fields says to use a clear, familiar control and to avoid ambiguous icons; for custom controls, provide labels and a minimum 44x44 pt hit region. https://developer.apple.com/design/human-interface-guidelines/text-fields and https://developer.apple.com/design/human-interface-guidelines/accessibility
- NN/g, "Password Creation / Masking": Jakob Nielsen's "Stop Password Masking" argued masked entry hurts usability, especially on mobile, and recommends showing passwords by default or offering a clear option. Later NN/g material ("Password Masking and Show Password" style guidance) recommends a visible "Show password" checkbox or toggle. https://www.nngroup.com/articles/stop-password-masking/ and https://www.nngroup.com/articles/password-creation/
- Baymard: reports show-password options reduce typing errors and abandoned checkouts/sign-ins; recommends offering an option to unmask. https://baymard.com/blog/password-masking (verify URL, may redirect)
- LukeW: documented "Show password" patterns in mobile form design; a single unmask control per field avoids retyping on small keyboards. https://www.lukew.com/ff/entry.asp?1653 (verify URL)

Trade-offs:
| Variant | Pros | Cons |
|---|---|---|
| Icon only | Compact, no layout shift, no translation needed, common (Material, Google, GitHub) | Eye icon meaning is ambiguous: open eye can mean "is visible" or "click to show". Needs accessible name. |
| Text "Show"/"Hide" | Unambiguous, best for accessibility (GOV.UK) | Needs translation, wider, label changes width so it can shift layout unless a fixed width is reserved |
| Icon + text | Clearest | Takes more width inside a narrow input; usually moves outside the input |

(judgement) Given the decided open-eye/eye-slash scheme, the ambiguity risk is real: add a `title` and an accessible name that states the action. Keep icon-only to fit inside the field.

## 2. Placement and sizing

- Inside the input, right-aligned, vertically centred, is the dominant pattern (Material trailing icon, most auth UIs).
- Hit target: WCAG 2.2 SC 2.5.8 requires at least 24x24 CSS px; SC 2.5.5 (AAA) and Apple/Material recommend 44-48 px. https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
- Visible icon 20-24 px (Tailwind `size-5`/`size-6`), button padded to about 40-44 px, positioned `absolute inset-y-0 right-0`. Input gets `pr-10` to `pr-12` so text never goes under the icon.
- If the input is in a wrapper with a label above and help text below, position relative to a wrapper around the input only, not the whole field group, otherwise the icon drifts when help or error text is added.

## 3. Which icon in which state

- Industry is split. Material: `visibility` (open eye) shown while the password is hidden, `visibility_off` (slashed) while shown, which is the project's decision (icon = the action). GitHub/Google use the same. Some products show the state instead. The action convention is the more widely used one on the web.
- (judgement) Pair it with `aria-label` that names the action ("Show password" while hidden, "Hide password" while visible) and update it on toggle. Do not also set `aria-pressed`, since a changing label plus pressed state reads twice ("Hide password, pressed"). GOV.UK's pattern also announces state in a polite live region.
- Icon is decorative: `aria-hidden="true"` on the SVG.

## 4. Tooltip / title

- `title` gives a free native tooltip for mouse users, but is not available on touch or reliably to keyboard/screen-reader users, so it supplements and never replaces the accessible name. Keep `title` identical to the aria-label and update both on toggle.
- WCAG 1.4.13 applies only to custom tooltips (dismissible, hoverable, persistent); native `title` is exempt in practice. https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus.html

## 5. Reset behaviour

- Default masked on every load. This is a security stance: shoulder-surfing risk, shared screens, bfcache restores. GOV.UK always renders masked on load.
- After a failed submit the server re-renders the page, which resets to masked. Django normally does not re-render password values (`PasswordInput` has `render_value=False`), so the field is empty anyway; resetting toggle state to match is consistent.
- bfcache/back navigation: the browser may restore a page with the type left at `text`. (judgement) Handle `pageshow` with `event.persisted` and reset to `password`, or reset on `submit`. Also reset on form submit so a submitted-but-cached page is masked.
- With HTMX partial swaps (422 re-render of a form), a swapped-in field arrives fresh and masked; a toggle script must work for swapped-in content (event delegation or `htmx:load`/Alpine) and not depend on `DOMContentLoaded` only.
- Do not store the preference (localStorage/cookies).

## 6. Per-field vs shared (decided: per-field)

- Matches Material and GOV.UK (one toggle per input). Pros: simple mental model, independent, no cross-field coupling. Con: user wanting to verify a confirm field has to click twice.
- Alternative (not chosen): one shared toggle that unmasks both so the user can compare; Baymard/NN/g sometimes cite visible-confirm as a reason to drop the confirm field altogether (https://www.nngroup.com/articles/password-creation/). Record as a possible later improvement only.

## 7. Hover and focus styles

- Hover: subtle colour change (muted gray to darker text colour), `cursor-pointer`. Not just colour: ensure 3:1 contrast against the input background for the icon (WCAG 1.4.11 non-text contrast). https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html
- Focus: a visible focus ring on the button (`focus-visible:ring-2`), not only on the input. Do not remove outline. WCAG 2.4.7 / 2.4.11.
- Tab order: input then toggle. Using `tabindex="-1"` to skip the toggle is common but hurts keyboard and screen-reader users; avoid.
- Pressing the button must not blur the input or lose caret position. (judgement) After toggling, keep or restore focus on the button, and preserve the input's selection; on touch, `mousedown` `preventDefault` can keep the keyboard open if focus was on the input. Toggling `type` can reset the caret in some browsers, so save/restore `selectionStart/End` if the input was focused.

## 8. Error states and help text

- Error state: input border turns red; the toggle icon keeps its neutral colour (do not turn it red, it is a control, not a status). Keep it vertically centred on the input box only.
- Error message and help text sit below the input, outside the positioned wrapper, so they do not shift the icon. Do not place the error icon (some systems add a trailing alert icon) on top of the toggle; if the design system adds one, put the toggle at the far right and the status icon left of it, or omit the status icon.
- `aria-describedby` on the input continues to reference the help and error elements; the button has its own name and is not part of the description.
- Django/allauth renders password help (validator lists) below the field. Check that the wrapper hugging the input does not include that list.

## 9. Dark mode

- Use theme tokens or `dark:` variants for icon colour: about `text-gray-500` light, `text-gray-400` dark, hover to `text-gray-700` / `text-gray-200`. Check contrast of the icon against the dark input background (3:1).
- Use `currentColor` on the SVG so one colour class drives it. Focus ring needs a dark-mode colour with enough contrast.

## 10. Mobile and touch

- 44x44 px target (Apple HIG, Material 48 dp). Make sure the larger button is only visually the icon but the hit area extends via padding.
- No hover: `title` tooltip not available, so the accessible name and the icon convention carry the meaning.
- Toggling the `type` while the soft keyboard is up can dismiss the keyboard or lose autocorrect state; mobile browsers may also enable autocorrect/autocapitalise on `type=text`. (judgement) Set `autocapitalize="none"`, `autocorrect="off"`, `spellcheck="false"` on the input so that the unmasked state does not capitalise, correct or spell-check the password.
- NN/g notes masking is least useful on mobile, where typos are likelier and shoulder-surfing less so; this is the main benefit of the feature.

## 11. Browser features and autofill

- Edge and older IE show their own built-in reveal (eye) icon in `type=password` inputs, producing a double icon. Hide with CSS: `input::-ms-reveal, input::-ms-clear { display: none; }`. Safari shows a credential-autofill key button on some inputs; Chrome and Safari may show a "strong password" button. Keep padding right large enough for both. https://developer.mozilla.org/en-US/docs/Web/CSS/::-ms-reveal (verify URL; non-standard)
- Autofill styling: Chrome/Safari paint autofilled inputs with a yellow/blue background via `:-webkit-autofill`, which can clash in dark mode and with the toggle's contrast. Either override with an `inset box-shadow` trick plus `-webkit-text-fill-color`, or accept the browser style and check the icon contrast on it. Autofill does not change the toggle's behaviour.
- Keep `autocomplete` attributes correct (`current-password` for login/reauth, `new-password` for signup/set/change/reset) so password managers still work after the `type` swap. Toggling `type` to `text` may cause some password managers to treat the field as non-password and offer to save/fill the plain text value; keep `name` and `autocomplete` unchanged, and do not recreate the element.
- Prefer toggling the `type` attribute on the existing element over swapping elements, so autofill and manager state stay attached.

## 12. Accessibility checklist

1. `<button type="button">` with `aria-label` that names the action, `title` the same, `aria-controls` pointing at the input id.
2. Optional polite live region announcing "Password shown"/"Password hidden" (GOV.UK style). (judgement) Note a live region announcing the password state is helpful but never read the password aloud.
3. Visible focus ring; 3:1 icon contrast; 24 px minimum target, aim for 44.
4. Works without JS: button hidden or absent when JS is unavailable (progressive enhancement; GOV.UK renders the button only with JS).
5. Works for HTMX-swapped content.

## Open questions for the spec

- Where the toggle markup lives (a shared widget/Cotton component vs. django-allauth template overrides), covered by other research topics.
- Whether to add the live-region announcement (GOV.UK) or rely on label change alone.
- Whether to reset on `pageshow` (bfcache) and on submit.
- Whether `-ms-reveal` hiding is needed given the browser targets.

## References

- GOV.UK password input: https://design-system.service.gov.uk/components/password-input/
- Material Design 3 text fields: https://m3.material.io/components/text-fields/overview
- Apple HIG text fields: https://developer.apple.com/design/human-interface-guidelines/text-fields
- Apple HIG accessibility (hit targets): https://developer.apple.com/design/human-interface-guidelines/accessibility
- NN/g Stop Password Masking: https://www.nngroup.com/articles/stop-password-masking/
- NN/g Password creation: https://www.nngroup.com/articles/password-creation/
- Baymard (password masking, verify URL): https://baymard.com/blog/password-masking
- LukeW (verify URL): https://www.lukew.com/ff/entry.asp?1653
- WCAG 2.2 target size: https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
- WCAG 2.2 non-text contrast: https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html
- WCAG 2.2 content on hover or focus: https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus.html

status: ok
