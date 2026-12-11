# Known complaints about password show/hide toggles

Scope: what goes wrong with an eye toggle inside a password input. Two web searches were run. Items marked (general knowledge) come from well-known browser behaviour and were not re-verified against a source in this run. Treat them as checks for the spec to test, not as cited fact.

## Complaints, with evidence and the mitigation each implies

| # | Complaint | Evidence | Mitigation for the spec |
|---|-----------|----------|-------------------------|
| 1 | Doubled eye icons: Edge/IE draw a native reveal control (`::-ms-reveal`) next to the custom one. | Keen-UI #488 notes that Edge adds its own toggle, so a custom one overlaps it. Microsoft documents the reveal button and how to customise it. | Hide it with `input::-ms-reveal, input::-ms-clear { display: none; }` on inputs that carry our toggle. Test in Edge. |
| 2 | Password-manager overlay icons (1Password, Bitwarden, LastPass) sit on top of the eye and block it. | 1Password community threads (links below), a Bitwarden community thread, WordPress Trac #48222 (LastPass), Okta dev forum. 1Password staff say the icon position can't be changed per field. | Give the input enough right padding for both icons. Don't hide the manager, because users want autofill. Note that `data-lpignore` or `data-1p-ignore` is a blunt opt-out of the manager icon, so don't use it on login fields. Test with Bitwarden and 1Password. |
| 3 | The toggle is skipped, or trapped, in tab order. | (general knowledge) Using `tabindex="-1"` removes keyboard access. A `div` or `span` with a click handler isn't focusable at all. | Use a real `<button>` in the natural tab order, right after the input. Never `tabindex="-1"`. |
| 4 | Screen readers don't announce the state, or the label flips and confuses users. | Adrian Roselli, "Under-Engineered Toggles Too". The Bitwarden PR adds `aria-pressed`. GOV.UK Frontend issue #4857 and the GDS blog show the team debating `aria-pressed` against a changing label. W3C WAI-IG thread 2022 on the same question. | Choose one pattern and test with a screen reader. Either a fixed label ("Show password") plus `aria-pressed`, or a label that changes with no `aria-pressed`. Don't do both, because it reads as "Hide password, pressed". Consider a polite live region as GOV.UK does. |
| 5 | The button submits the form, because `type="button"` is missing. | GDS blog recommends `type="button"`. (general knowledge) A bare `<button>` in a form defaults to submit, so the first Enter or click posts the form. | Always set `type="button"`. Add a test that clicking the toggle doesn't submit. |
| 6 | The input loses focus or caret position on toggle. | (general knowledge) Changing `type` or re-rendering the input resets the selection in some browsers. Clicking the button moves focus off the input. | Save `selectionStart` and `selectionEnd`, flip `type`, refocus the input and restore them. Don't swap the DOM node. This matters if HTMX swaps the field. |
| 7 | The password is saved or autofilled as plain text, because `type="text"` is left in place on submit. | (general knowledge) Managers and browsers key on `type=password`. A field left as `text` can be offered for saving as a username, or the value is stored visibly. Also, the shoulder-surfing risk persists after navigating back (bfcache). | Reset the field to `type="password"` on `submit`, on `pagehide` and on bfcache restore (`pageshow` with `persisted`). Keep `autocomplete` as `current-password` or `new-password`. |
| 8 | The toggle disappears or is hidden on autofill. | 1Password and Edge docs: the native reveal isn't available when a manager autofilled the field. (general knowledge) Autofill styling can recolour the field, and `:-webkit-autofill` hides the icon background in some themes. | Keep the toggle an independent element, not a background image. Test with Chrome autofill. |
| 9 | Layout shift when the icon loads, or the input's text runs under the icon. | (general knowledge) | Reserve space with fixed icon size and right padding on the input. Use an inline SVG, not an icon font that loads late. |
| 10 | Tiny touch targets on mobile. | (general knowledge) WCAG 2.2 target size minimum is 24x24 CSS px, with 44x44 recommended. | Make the button at least 44x44 px, or 24 px plus spacing. |
| 11 | Other: an icon that shows the current state rather than the action is ambiguous (eye vs struck-through eye). | Roselli and GOV.UK discuss it. | Use a text label or a clear icon plus accessible name. Pick one convention and document it. |
| 12 | Other: HTMX swaps or 422 re-renders reset the toggle state, or leave the input as `text`. | (general knowledge, relevant to this stack) | Re-render the field in the `password` state, and keep the toggle in a shared component. |
| 13 | Other: several password fields on one page (confirm password) toggle independently, or one button controls both. | (general knowledge) | Decide in the spec: each field gets its own toggle with a unique `aria-controls` id. |
| 14 | Other: WordPress "Show password" toggle clashes with the LastPass icon; Chrome and Safari have their own behaviours. | WordPress Trac #48222, #42888, #62147. | Same as item 2. |

## Key takeaways for the spec

- Use a real button with `type="button"`, in tab order, with a clear accessible name and state.
- Hide the native Edge reveal control.
- Reserve right padding for the manager icon plus the eye.
- Reset to `type=password` on submit and on bfcache restore.
- Preserve focus and caret on toggle.
- Make the touch target at least 44 px.
- Test: Edge, Chrome autofill, Bitwarden/1Password, VoiceOver/NVDA, mobile.

## References

- GDS blog, "Simple things are complicated: making a show password": https://technology.blog.gov.uk/2021/04/19/simple-things-are-complicated-making-a-show-password-
- GOV.UK Frontend issue #4857 (aria-pressed vs switch): https://github.com/alphagov/govuk-frontend/issues/4857
- Adrian Roselli, Under-Engineered Toggles Too: https://adrianroselli.com/2019/08/under-engineered-toggles-too.html
- Bitwarden clients PR #2232 (aria-pressed): https://github.com/bitwarden/clients/pull/2232
- Incl.ca, Show/Hide password accessibility tutorial: https://incl.ca/show-hide-password-accessibility-and-password-hints-tutorial/
- W3C WAI-IG thread 2022: https://lists.w3.org/Archives/Public/w3c-wai-ig/2022JulSep/0022.html
- Radix Password Toggle Field: https://www.mintlify.com/radix-ui/primitives/components/password-toggle-field
- Microsoft Edge, Customize the password reveal button: https://learn.microsoft.com/nb-no/microsoft-edge/web-platform/password-reveal
- Keen-UI issue #488: https://www.github.com/JosephusPaye/Keen-UI/issues/488
- WordPress Trac #48222 (LastPass clash): https://core.trac.wordpress.org/ticket/48222
- WordPress Trac #42888: https://core.trac.wordpress.org/ticket/42888
- WordPress Trac #62147: https://core.trac.wordpress.org/ticket/62147
- 1Password community, overlap with show/hide: https://1password.community/discussion/142300/1password-button-overlaps-with-show-hide-button
- 1Password community, Edge reveal button obscured: https://www.1password.community/1password-at-home-31/change-autofill-icon-location-to-not-obscure-show-password-button-in-microsoft-edge-21436
- Bitwarden community, autofill icon overlaps eye: https://community.bitwarden.com/t/inline-autofill-icon-overlaps-password-eye-reveal-button/91943
- Okta dev forum: https://devforum.okta.com/t/show-hide-password-in-sign-in-widget/6332

Gaps: no Stack Overflow questions were fetched, and items 3, 6 to 10, 12 and 13 rest on general knowledge. Verify them in the browser during QA.

status: ok · reason: two searches, partly general-knowledge items flagged
