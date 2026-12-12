# Research: best practices for a show/hide password toggle

Note: findings come from prior knowledge of the cited sources. The pages were not re-fetched in this run, so check details against the URLs before quoting them.

## 1. Pattern and wording

- Use a real `<button type="button">` placed beside or inside the password input. Never use a bare icon, `<span>` or `<a>`.
  - GOV.UK Design System, Password input component: https://design-system.service.gov.uk/components/password-input/
  - The GOV.UK button is a text button labelled "Show" / "Hide". It sits beside the field and is not an icon only.
  - It starts hidden, and JS makes it visible. This is progressive enhancement.
- NN/g recommends showing the password, or offering a reveal toggle, because masking hurts usability, especially on mobile.
  - https://www.nngroup.com/articles/hide-password/ (older: https://www.nngroup.com/articles/stop-password-masking/)
  - The toggle should be discoverable and labelled clearly.
- An eye icon is a common convention, but an icon alone is ambiguous: an "eye" and an "eye-slash" can be read as either the current state or the action.
  - Mitigate this with an accessible name and a tooltip or visible text where space allows.
  - The GOV.UK pattern leans on a visible word.

## 2. Accessibility

Relevant WCAG 2.2 criteria:
- 1.1.1 Non-text Content: the icon needs a text alternative.
- 1.3.1 Info and Relationships.
- 1.4.11 Non-text Contrast (3:1): the icon against its background.
- 2.1.1 Keyboard.
- 2.4.7 Focus Visible.
- 2.5.8 Target Size (Minimum): at least 24x24 CSS px.
- 4.1.2 Name, Role, Value.
- 4.1.3 Status Messages.

Sources:
- https://www.w3.org/TR/WCAG22/
- https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
- ARIA APG button pattern: https://www.w3.org/WAI/ARIA/apg/patterns/button/ (toggle button section)
- MDN, `aria-pressed`: https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-pressed
- MDN, `aria-controls`: https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-controls
- MDN, `aria-label`: https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-label

Recommendations:
- **Name and state.** Use one of two patterns, and do not mix them.
  - Pattern A, a stable label plus `aria-pressed`: the label is "Show password" and it never changes. `aria-pressed="true|false"` carries the state.
  - Pattern B, a changing label: the label flips between "Show password" and "Hide password", with no `aria-pressed`.
  - Combining a changing label with `aria-pressed` produces double or contradictory announcements, such as "Hide password, pressed".
  - APG guidance for toggle buttons is a stable label plus `aria-pressed`.
  - GOV.UK uses Pattern B, flipping its text.
  - Either is acceptable. Pick one deliberately.
- **`aria-controls`.** It points at the input id. Support is patchy (mostly JAWS), so it is harmless but not load-bearing. Do not rely on it.
- **Icon.** Mark the SVG `aria-hidden="true"` and `focusable="false"`, and let the button carry the name.
- **Focus.**
  - The toggle must be keyboard reachable, ideally right after the input in tab order, with a visible focus ring.
  - Clicking or activating it must not move focus out of the input.
  - If the user clicked with a mouse, it is fine for focus to stay on the button.
  - Preserve the caret and selection. Setting `input.type` generally keeps them. Verify in Safari and Firefox.
  - Avoid `mousedown` `preventDefault` tricks unless needed to keep focus in the input on touch.
- **Announcing the change.**
  - GOV.UK adds a visually hidden `aria-live="polite"` status element. It says "Your password is visible" / "Your password is hidden" and is updated on toggle.
  - With Pattern A, `aria-pressed` alone is announced by most screen readers. A live region is a belt-and-braces addition.
  - Do not put `aria-live` on the input itself. That would read the password aloud.
  - Do not announce the password value.
- **Touch target.** At least 24x24 px is the WCAG 2.2 AA minimum. Aim for 44x44 px (Apple HIG, WCAG 2.5.5 AAA). Use padding on the button, not a tiny icon, and place it inside the input with right padding on the input (for example `pr-12`) so text does not run under it.
- **Contrast and forced colors.**
  - The icon needs 3:1 contrast.
  - Use `currentColor` so Windows High Contrast mode works.
  - Do not signal state by colour alone.
- **Disabled and readonly.** Hide or disable the toggle consistently.

## 3. Security

- **Keep `autocomplete`.**
  - Use `autocomplete="current-password"` on login and on the "old password" field.
  - Use `autocomplete="new-password"` on set, reset and confirm fields.
  - MDN: https://developer.mozilla.org/en-US/docs/Web/HTML/Attributes/autocomplete
  - web.dev, sign-in form best practices: https://web.dev/articles/sign-in-form-best-practices
  - Never switch to `autocomplete="off"`, and never rename or reorder the fields.
- **Switching `type` between `password` and `text`.** This is the standard technique, and it does not break password managers when the input element is kept and only its type changes.
  - Do not clone or replace the input node. Replacing it loses the autofill association and the user's typed value.
- **Revert to `type=password` on submit.**
  - Some browsers can offer to save a password from a field that is `type=text` at submit time, or fail to detect the form as a login form.
  - GOV.UK re-hides the password on form submit. It also does this on `pageshow` / back-forward navigation, so the bfcache does not restore a visible password.
  - Implement a `submit` listener that sets the type back to `password`, and a `pageshow` handler (`event.persisted`) that does the same.
  - Consider re-hiding on `visibilitychange` or after an inactivity timeout. GOV.UK does not require this, but it is a nice shoulder-surfing guard.
- **Shoulder-surfing and screen sharing.**
  - Default state must be hidden.
  - The reveal is user-initiated, per field, and is not persisted in localStorage or a cookie.
  - Revealing is a user choice. NN/g's guidance is that the benefit outweighs the risk, and that the toggle should be opt-in.
- **Do not log or send the value, and do not put the visible value into the DOM as text content or an attribute.** Only change the input's `type`.
- **Confirm-password fields.**
  - Debate: a visible field makes the confirm field redundant (NN/g suggests dropping confirmation when a toggle exists).
  - If both fields stay, toggle each independently, or have one toggle control both. Decide this explicitly in the spec.
  - GOV.UK: one toggle per field.
- **Content Security Policy.** Alpine's standard build uses `eval`-like expression evaluation. If the project's CSP forbids it, use `@alpinejs/csp`. Check this against the existing setup.

## 4. Progressive enhancement (no JS)

- Without JS the field stays a normal masked `type=password` input.
- The toggle button should be absent or hidden until JS runs.
  - GOV.UK renders the button `hidden` and unhides it from JS.
  - In Alpine, the `x-cloak` attribute or `x-show` achieves the same.
  - Alternatively, render the button only inside `<template x-if>`.
- Make sure there is no dead, non-functional control for no-JS users.
- The form must submit and validate without the toggle.

## 5. Browser-native reveal and password-manager overlays

- **Edge and IE.** Chromium Edge shows a native reveal button, `::-ms-reveal`, in `type=password` inputs. It would duplicate the custom eye icon.
  - Hide it with:
    ```css
    input::-ms-reveal, input::-ms-clear { display: none; }
    ```
  - Microsoft docs: https://learn.microsoft.com/en-us/microsoft-edge/web-platform/password-reveal
  - The docs describe the `::-ms-reveal` pseudo-element and say it can be disabled for custom UI.
  - Scope the rule to the toggled inputs if some forms do not get the custom toggle. Otherwise those forms lose their only reveal control.
- **Safari.** Safari autofill shows a key or credentials button inside password fields via `-webkit-credentials-auto-fill-button`. This cannot be hidden reliably, and hiding it is not advised.
- **Password managers (1Password, LastPass, Bitwarden, Dashlane).**
  - These inject icons or buttons, usually at the right edge of the input, and overlap an in-input eye icon.
  - Mitigations:
    - Leave extra right padding in the input.
    - Position the toggle in a wrapper, not through input background images.
    - Test with real extensions.
  - Some managers honour `data-lpignore`, `data-1p-ignore` and `data-bwignore`. Do not use them on real login or reset forms, because they break autofill.
  - If the overlap is unavoidable, GOV.UK's choice of placing the button outside or beside the input, below it on narrow screens, avoids the clash entirely. A text button next to the field is the lowest-risk option.
  - Do not rely on the position of the icon being free.
- **Chrome Android and iOS.** Some mobile browsers or keyboards have their own reveal affordances. The custom toggle is still fine.

## 6. Mobile

- Make the target at least 44x44 px, with enough spacing from the input's edge.
- Toggling `type` to `text` can cause the on-screen keyboard to apply autocorrect, autocapitalise and spellcheck to the password. Set these attributes on the input:
  - `autocapitalize="none"`
  - `autocorrect="off"`
  - `spellcheck="false"`
  - GOV.UK sets these on its password input.
- Keep focus in the input so the keyboard does not dismiss.
  - Use `@mousedown.prevent` or `@pointerdown.prevent` on the button if focus loss is observed on mobile.
  - Do not break the screen reader activation path when doing so.
- Avoid hover-only tooltips. They are not available on touch.
- Check iOS Safari's bfcache and back navigation, where a revealed password can persist. See section 3.

## 7. Implementation notes for Django, allauth, Alpine and Tailwind

- Allauth renders its forms from Django form widgets. The common ways in are:
  - A custom widget (`PasswordInput` subclass) with a template.
  - A shared include or Cotton component.
  - A template override for the allauth field loop.
  - Reusing one component that wraps a field gives consistent behaviour across login, signup, reset, change, set password and any FLS-specific forms.
- Alpine component sketch:
  ```html
  <div x-data="{ show: false }" class="relative">
    <input :type="show ? 'text' : 'password'" ...>
    <button type="button" x-cloak
            :aria-pressed="show" aria-label="Show password"
            @click="show = !show">...</button>
  </div>
  ```
  - Keep `x-cloak` CSS defined. Without JS the button never appears.
  - Re-hide on submit, on `pageshow`, and when the form is HTMX-swapped. Check for stale state after swaps.
- Tailwind:
  - `pr-12` on the input.
  - `absolute inset-y-0 right-0 w-11` (about 44 px) on the button.
  - `focus-visible:ring`.
  - `text-current` for the icon colour.
  - `forced-colors:` variants where helpful.
- Test with:
  - Keyboard only.
  - NVDA and VoiceOver.
  - Password manager extensions.
  - Edge.
  - Mobile Safari.
  - No JS.

## 8. Checklist for the spec

1. Real `<button type="button">`, with a stable accessible name plus `aria-pressed`, or a changing label without `aria-pressed`.
2. The icon is `aria-hidden`. The target is at least 44 px, and never below 24 px.
3. Focus stays usable, and the caret position is preserved.
4. Reuse the same input element and change only its `type`. Keep `autocomplete` as it was.
5. Re-hide on submit and on `pageshow`.
6. Hide `::-ms-reveal` on toggled inputs.
7. Leave right padding for password-manager icons, and test with extensions.
8. The no-JS form works, and the button does not render without JS.
9. Set `autocapitalize`, `autocorrect` and `spellcheck` off on the input.
10. Decide how confirm-password fields behave.
11. Cover every form where a user types their own password. Do not add the toggle to fields that hold other people's passwords or non-password secrets.

## References

- https://design-system.service.gov.uk/components/password-input/
- https://www.nngroup.com/articles/hide-password/
- https://www.nngroup.com/articles/stop-password-masking/
- https://www.w3.org/TR/WCAG22/
- https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
- https://www.w3.org/WAI/ARIA/apg/patterns/button/
- https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-pressed
- https://developer.mozilla.org/en-US/docs/Web/HTML/Attributes/autocomplete
- https://learn.microsoft.com/en-us/microsoft-edge/web-platform/password-reveal
- https://web.dev/articles/sign-in-form-best-practices

status: ok · reason: written from prior knowledge of the cited sources, which were not re-fetched
