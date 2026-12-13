# Best practices research: user-manual bugs, render run 2026-12-13

Sources are well-known standards and guidance pages, cited from knowledge. I did not re-fetch them in this run.

## 1. Horizontally scrolling tab rows on narrow screens (idea A1)

- **Prefer making every tab visible.** If the labels fit, shorten them, use icons plus short labels, or wrap the row. Scrolling is the fallback. Material Design says scrollable tabs suit many tabs, and fixed tabs suit few. Five or fewer short labels usually fit at 375px if padding shrinks.
- **If the row scrolls, show that it does.**
  - Fade or gradient edge: a pseudo-element or mask on the clipped edge. Show the right fade only when there is more to scroll, and the left fade only after scrolling. Pure CSS can do this with `background-attachment: local` shadows, or with scroll-driven animations. Alpine can toggle classes from a scroll handler that compares `scrollLeft`, `clientWidth` and `scrollWidth`.
  - Peek: let the next tab get cut off mid-label. This is a natural cue, and it fails when a tab happens to end flush with the edge.
  - Chevron buttons: useful on desktop with a mouse. On touch, swipe is enough, and chevrons are optional.
- **Scroll the active tab into view on load and on change.** Call `el.scrollIntoView({inline: "nearest", block: "nearest"})`, or set `scrollLeft` by hand. Use `inline: "center"` if you want it centred. Avoid `block` movement, because it scrolls the page.
- **Useful CSS:** `overflow-x: auto`, `scrollbar-width: none` (hide the scrollbar only when a fade cue exists), `scroll-snap-type: x proximity`, `-webkit-overflow-scrolling: touch`, `white-space: nowrap`, `flex-shrink: 0` on each tab.
- **Accessibility (WAI-ARIA APG tabs pattern).**
  - Use `role="tablist"` on the container, `role="tab"` on each tab, `aria-selected`, and `aria-controls` pointing at a `role="tabpanel"`.
  - Keyboard: Left and Right arrows move between tabs, Home and End jump to the ends, and Tab moves into the panel. Use a roving `tabindex` (`0` on the active tab, `-1` on the rest).
  - Moving focus to an off-screen tab must scroll it into view. Browsers do this on focus, but check it.
  - If the tabs are really page links (separate URLs, as in a server-rendered Django page), APG tabs are the wrong model. Use a `<nav aria-label>` with links and `aria-current="page"`. This avoids the need for tablist keyboard handling.
  - WCAG 1.4.10 Reflow: content must be usable at 320 CSS px without two-dimensional scrolling. A horizontally scrolling single control is an accepted exception for components that need it, but the cue still matters for discoverability.
  - WCAG 2.5.8 Target Size (Minimum): at least 24px targets. Aim for 44px on touch.
- References:
  - https://www.w3.org/WAI/ARIA/apg/patterns/tabs/
  - https://m3.material.io/components/tabs/guidelines
  - https://www.w3.org/WAI/WCAG22/Understanding/reflow.html
  - https://developer.mozilla.org/en-US/docs/Web/API/Element/scrollIntoView

## 2. Clearing inline validation errors (idea A2)

- **Common guidance:** validate on submit first. After an error is shown for a field, re-validate that field as the user corrects it ("reward early, punish late"). Clear the error as soon as the value becomes valid. Never show a new error while the user is mid-typing, and show it on blur or submit instead.
- **Clear on `input`, or on `change` for checkboxes, radios and selects.** For the declaration box, use `change` on the checkbox. For the name, use `input` and clear when the trimmed value is non-empty. In Alpine, a per-field `touched` and `valid` pair works. In HTMX, a small `hx-trigger="input changed delay:300ms"` validation endpoint can return the field's fragment.
- **If the check needs the server** (uniqueness, for example), clear on the next successful response. For a purely client-checkable rule, clear locally.
- **GOV.UK:** show errors after submit in an error summary at the top of the page (linked to each field) and also inline above each field. It says to validate on submit and does not recommend validating on blur or while typing. It does not require live clearing, so clearing on correction is an enhancement. Whichever you do, keep the error summary consistent with the inline errors. If you clear inline errors live, also update or remove the matching summary item.
- **WCAG:**
  - 3.3.1 Error Identification: describe the error in text.
  - 3.3.3 Error Suggestion: say how to fix it.
  - 4.1.3 Status Messages: use `role="alert"` or `aria-live` for newly shown errors. Clearing does not need an announcement.
  - Link the message to the field with `aria-describedby`. Set `aria-invalid="true"` while invalid and remove it when cleared. Clear both together with the message, or a stale `aria-invalid` stays behind.
- References:
  - https://design-system.service.gov.uk/components/error-message/
  - https://design-system.service.gov.uk/components/error-summary/
  - https://design-system.service.gov.uk/patterns/validation/
  - https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html
  - https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html

## 3. Showing "in progress" in a course outline (idea A3)

- LMSs (Moodle activity completion, Canvas module progress, Coursera, LinkedIn Learning) show a three-state marker per item: not started, in progress, complete. A half-filled circle, a "Resume" label or a partial ring is the common idiom. The state is meaningful where an item is resumable and multi-step, such as forms, quizzes and videos.
- Do not rely on colour or icon alone. Add text ("In progress") or an `aria-label` / visually hidden text (WCAG 1.4.1 Use of Color).
- Pair the state with a clear action: "Continue" or "Resume" on the outline entry, and a course-level "Continue where you left off".
- The state must come from the same source of truth as the resume behaviour. If the form attempt exists and is unsubmitted, the outline reads "In progress". Avoid a separate flag that can drift.
- It is a product decision, as the idea says. The cheaper option is to show state only for items with a persisted partial attempt, with no new model.
- References:
  - https://docs.moodle.org/en/Activity_completion
  - https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html

## 4. 403 vs 404 for authenticated users without access (idea A4)

- **Rule of thumb (OWASP, RFC 9110):** return 404 when revealing that a resource exists is itself a leak, such as private records in another tenant, or objects addressed by guessable ID. RFC 9110 §15.5.4 explicitly allows 404 in place of 403 to hide existence. Return 403 when the page or area is known to exist and the user is simply not allowed. The `/educator/` area is a public URL for all staff, so there is nothing to hide.
- **Hide existence only for the specific object**, not the whole area. A learner asking for another organisation's cohort by ID gets 404. A staff member asking for the `/educator/` landing page gets either the page or a 403 that explains.
- **Helpful 403 messaging:**
  - say what is missing ("Your role in this organisation can't open the educator interface"), without leaking other tenants' data;
  - name what the user can do (switch organisation, ask an admin), and link to somewhere useful (the learner home, or the organisation switcher);
  - use a custom `403.html` through Django's `handler403`, and raise `PermissionDenied("message")` so the reason reaches the template;
  - keep the template free of private details, and keep the status code correct (do not return 200 with an error body).
- Mismatched tenancy (role in org A, staff record in org B) is a data-consistency fault. Consider surfacing a clear message and fixing the role check, so it is not a bare 404 from site-scoped querysets.
- References:
  - https://www.rfc-editor.org/rfc/rfc9110.html#name-403-forbidden
  - https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
  - https://docs.djangoproject.com/en/stable/topics/http/views/#the-403-http-forbidden-view
  - https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/403

## 5. Logo fallbacks and seed data (idea A5)

- Initials fallback is the accepted pattern when no logo exists (GitHub, Google, Slack). Keep it: deterministic colour from a hash of the name, 1 to 2 letters, the same shape as the logo slot, and `aria-hidden` when the name is printed beside it or an `alt` of the organisation name otherwise.
- Also handle a broken image: `onerror` (or Alpine `@error`) swaps to the fallback, and check `ImageField` truthiness (`if org.logo`), because a set name pointing at a missing file still renders a broken `<img>`.
- If Northwind is meant to look like the others, that is a seed gap. Give every demo organisation artwork in the seed (a small static SVG or PNG committed in the repo), or consciously keep one organisation without a logo so the manual shows the fallback. Decide which, and document it.
- References:
  - https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img#handling_broken_images
  - https://docs.djangoproject.com/en/stable/ref/models/fields/#imagefield

## 6. Placeholder example emails in import templates (idea A6)

- RFC 2606 (and RFC 6761) reserves `example.com`, `example.org`, `example.net` and the `.example`, `.test`, `.invalid` TLDs. Using them in docs and sample rows is safe: mail can never reach a real person.
- The hard-coded `grace@example.com` is acceptable under that rule. It is a problem only if the example should look like the site's own addresses (for example if the import checks domain, or the manual shows a realistic organisation).
- To derive from the site: use `request.site.domain` through `django.contrib.sites` (or the project's site-aware equivalent) and build `grace@<domain>`. Guard against a development domain such as `localhost:8000` or `127.0.0.1`, which gives a malformed address. Fall back to `example.com` when the domain has no dot or contains a port.
- Keep the example in one place (a constant or helper), reused by both the template screen and the CSV download, so they cannot drift.
- References:
  - https://www.rfc-editor.org/rfc/rfc2606
  - https://www.rfc-editor.org/rfc/rfc6761
  - https://docs.djangoproject.com/en/stable/ref/contrib/sites/

## 7. Realistic demo data and idempotent seed commands (idea B7, B8)

- **Demo content is documentation.** Every learner-visible string should read as if a real organisation wrote it. Keep tester notes, "blah", "Page 1" and "Example of a graph" out of the content that ships, and move needed tester text to code comments or a separate QA-only fixture. Use dates relative to now (`today + N days`) so a "Missed deadline" does not appear for every new learner.
- **Separate seeds by purpose:** one realistic demo dataset (the example organisation), and QA scenarios that attach to it. QA seeds should build on the demo organisation's people and content, and not create their own organisations or `@qa.test` users unless the scenario needs a second organisation (tenant isolation tests). Where the second organisation is required, give it a plausible name.
- **Idempotency (Django docs and community practice):**
  - Look up by a stable natural key (slug, email, an explicit `seed_key` or `external_id`), never by display title, because titles get edited and renamed. Add a unique slug or key field where none exists.
  - `get_or_create(natural_key, defaults={...})` or `update_or_create`. Put mutable display fields in `defaults`, so a re-run does not overwrite edits and does not duplicate rows. Choose `update_or_create` only where the seed is meant to own that field.
  - Wrap in `transaction.atomic`. Make a second run a no-op, and test that by running the command twice and asserting row counts do not change.
  - **Never reset a password on re-run.** Set the password only when the user is created (`created` is true), or use `set_unusable_password` or an environment-provided password. Guard seeds against running in production (check `DEBUG` or a setting).
  - Versioned content: when questions need saved versions, create the version in the same code path as the editor (a shared service function), so seeds cannot produce rows that show "Version not recorded".
  - Audit log entries store labels at write time. Either seed them after final names are settled, or have the seed write entries from the current names. Retrofitting renames into history is generally wrong, because audit logs are meant to be immutable.
  - Prefer Django fixtures with natural keys (`natural_key()` and `get_by_natural_key`) or management commands. The management-command route gives more control over relative dates and passwords.
- References:
  - https://docs.djangoproject.com/en/stable/ref/models/querysets/#get-or-create
  - https://docs.djangoproject.com/en/stable/ref/models/querysets/#update-or-create
  - https://docs.djangoproject.com/en/stable/topics/serialization/#natural-keys
  - https://docs.djangoproject.com/en/stable/howto/custom-management-commands/

## Cross-cutting suggestions for the spec

- Group the work in two parts, as the idea does: product (A1 to A6) and seeds (B7, B8). B can ship independently.
- Settle the product decisions up front: A3 (show "In progress" or not), A4 (403 page versus fixing the role and staff mismatch), A5 (add artwork or keep the fallback).
- Add tests for each fix: a phone-width Playwright check for tab visibility, an error-clearing test for the quiz, a 403 content test, and a run-twice seed test.

status: ok
