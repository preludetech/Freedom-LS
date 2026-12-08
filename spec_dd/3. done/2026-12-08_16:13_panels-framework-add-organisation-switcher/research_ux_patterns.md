# Research: UX patterns for an organisation switcher with a create option

Scope: the panel framework's organisation switcher, a dropdown in the sidebar shell. It has a "Create organisation" item for permitted users. That item opens the framework's standard dialog with a host-supplied form, and the user is switched into the new organisation afterwards.

Evidence note. Web sources were thin. I fetched the Filament, Jetstream, W3C APG and SaaS UI articles directly. I could not fetch documentation for Slack, Linear, Vercel, GitHub or Notion in this run. Statements about those products below are general-knowledge convention, marked "(unverified)", and the spec should not rely on them.

## Existing FLS switcher (baseline)

File: `freedom_ls/educator_interface/templates/educator_interface/partials/organisation_switcher.html`.

- It has an "Organisation" label above the control.
- Each organisation gets an initials tile, on the trigger and on every option.
- The trigger is a full-width bordered button with the name truncated and a caret that rotates.
- The menu uses `role="menuitemradio"` with `aria-checked`, and a check icon sits in a fixed-width slot so names stay aligned.
- Below `lg`, the list opens in flow under the trigger inside the navigation sheet. From `lg` it is a popover.
- With one organisation, it renders the same shell as static text with no caret. A second organisation granted later therefore makes the existing label clickable instead of adding an element.
- A switch is an `hx-get` to the same `path_string` under the new slug. The request carries an `X-Organisation-Switch` header. It swaps `#main-content` with `hx-push-url`, and the switcher is also updated out of band (`oob`).
- Gaps against the new requirements:
  - There is no create item.
  - There is no separator or footer region.
  - There is no search.
  - There is no empty state, because `request.organisation` is assumed to exist.
  - A single-organisation user who may create must now get a dropdown (decided in `answers.md`).

## Findings

### 1. Placement of the create item

- Put "Create organisation" inside the switcher, not buried in settings. SaaS UI calls hiding it deep in settings an anti-pattern. [SaaS UI](https://www.saasui.design/blog/saas-workspace-organization-switcher-ux-patterns)
- Put it at the bottom of the list, separated by a divider. It should be quiet (secondary styling), "tucked in but not loud". It must not look like a selectable organisation. [SaaS UI](https://www.saasui.design/blog/saas-workspace-organization-switcher-ux-patterns), and the web search summary of the same guide.
- Slack, Linear, Vercel, GitHub and Notion all follow the same shape (unverified): a list of organisations, a divider, then actions such as "Create ..." or "Add ...". Vercel and shadcn-style blocks use a "+" icon.
- Keep the switcher separate from the profile and account menu. Mixing them makes users hunt for items. [SaaS UI](https://www.saasui.design/blog/saas-workspace-organization-switcher-ux-patterns)
- Filament puts registration in the tenant menu and lets you relabel it and conditionally show it with `visible()` or `hidden()`. A closure defers the check to render time. [Filament tenancy](https://filamentphp.com/docs/3.x/panels/tenancy)
- Jetstream puts team creation in the user dropdown, with no permission check by default. [Jetstream teams](https://jetstream.laravel.com/features/teams.html)
- Implication for the framework: render the create item only when the host's may-create check passes, and omit the separator too. Do not show a disabled item. The idea says to hide it from users who may not use it.

### 2. Labelling and icons

- Use a verb phrase plus the host's noun: "Create organisation". The framework should let the host rename the noun, because some hosts say "pharmacy" or "team". Filament's `register` key allows a label override.
- Use a plus icon in a tile the same size as the initials tile, so text stays aligned with the organisation rows. This is a convention (unverified), and it fits the existing fixed-width slot approach.
- Use a distinct role. Organisation rows are `menuitemradio`. The create row should be a plain `menuitem`, so assistive technology does not announce it as a selectable option. SaaS UI says a create action must not look like an entry that changes context.
- Keep the "Organisation" label above the trigger. Make the dialog title match the menu label.

### 3. Single-organisation state

- A single organisation with no create option is static identity text: the current organisation is shown but there is no "switch" affordance. [SaaS UI](https://www.saasui.design/blog/saas-workspace-organization-switcher-ux-patterns) This matches today's FLS behaviour.
- One organisation plus a create option is a dropdown. Its one organisation row is checked, followed by the divider and the create item. This matches the answers: a dropdown whenever there is more than one organisation or a create option. Keep the caret visible, since the control is now interactive.
- Filament suggests hiding the tenant menu with `tenantMenu(false)` when each user belongs to only one tenant. That is a host-level opt-out, and the idea also says not all hosts need a switcher, so offer a way to turn it off.

### 4. Long lists

- Treat the list as data. Use a stable order (alphabetical or recent), not one that shifts. Add search or filtering as the count grows, because otherwise it becomes a "scavenger hunt". Grouping ("yours" and "invited") helps heavy users. Each row needs enough identity (initials tile, name, perhaps a role) to tell similar names apart. [SaaS UI](https://www.saasui.design/blog/saas-workspace-organization-switcher-ux-patterns)
- SAP's design system uses a segmented button for two workspaces and a select for three or more. It shows the control should depend on the count. [SAP workspaces usage](https://www.sap.com/design-system/btp/dna-design/layouts/workspaces/usage)
- A practical shape for the framework:
  - Make the list region scrollable with a max height (for example `max-h-72 overflow-y-auto`).
  - Pin the create item and the divider outside the scroll region so the create item is always reachable.
  - Show a filter input only above a threshold (roughly 8 to 10 organisations). A client-side filter is enough, because the accessible list is already fully loaded.
  - Keep ordering deterministic. A host could define it, with a name-ordered default.
- Search is scope-creep risk. Given "don't build what's not requested", the spec might only require the scroll region and note search as a follow-up.
- Wrap long names rather than truncating them in the options, as the existing template does with `wrap-anywhere`. Truncate on the trigger and keep a `title` attribute.

### 5. Empty state (no organisations yet)

- A user with no organisation should land on a screen that guides them to create or join one, not a blank app. [SaaS UI](https://www.saasui.design/blog/saas-workspace-organization-switcher-ux-patterns)
- Filament redirects users with no tenant to a registration page after login. [Filament tenancy](https://filamentphp.com/docs/3.x/panels/tenancy)
- Today's template assumes `request.organisation` is non-null, so this is a new state for the framework to define.
  - If the user may create: show the switcher trigger as a "Create organisation" call to action, or a main-content empty state with a primary create button. It opens the same dialog.
  - If the user may not create: show a plain message, for example "You don't have access to any organisation yet. Ask an administrator." Do not render a dead dropdown.
- The URL carries an organisation slug, so the no-organisation state needs a defined URL. This is a framework scoping decision, not purely UX. Flag it for the design.
- After create, the user lands in the new organisation, which is the same flow as the empty state.

### 6. Confirming the switch

- A switch should feel instant and complete. The identity, data and landing screen change together, so the header never shows one organisation while the content shows another. Persisting the last-used organisation helps returning users. [SaaS UI](https://www.saasui.design/blog/saas-workspace-organization-switcher-ux-patterns)
- No confirmation dialog is needed for a switch. A modal "are you sure" is friction, and the switch is reversible.
- The existing HTMX approach already updates content, URL and the switcher label in one response (out of band). Keep that atomicity.
- Light feedback for slow responses: set `aria-busy` on the main region, or use `htmx-indicator` styling.
- A screen-reader announcement helps. Put the new organisation name in an `aria-live="polite"` region, or move focus to the main heading after the swap.
- After a create, the same switch happens. The user needs to see that the creation worked. A short success message such as "Created X" or an organisation name change in the trigger is enough.
- Keep the same destination logic as a normal switch. Today the switch keeps `path_string` (same page in the new organisation). A freshly created organisation may have no data at that page, so land on the panel's default or home page. This is an open decision.

### 7. Focus management after the dialog closes

- W3C APG dialog guidance:
  - On open, focus goes inside the dialog, usually the first focusable element. For a form, that is the first field.
  - On close, focus returns to the element that invoked the dialog.
  - If the invoker no longer exists, focus goes to another element that supports the logical workflow.
  - Focus may go elsewhere when the task leads into a next step. [APG dialog (modal)](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)
- The menu button pattern: Enter or Space opens the menu and focuses the first item. [APG menu button](https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/) That page does not cover opening a dialog from a menu item. The usual practice (unverified): close the menu first, and then open the dialog.
- Practical consequences for this feature:
  - Create then switch: the swap replaces the switcher, so the trigger element is replaced and "return to invoker" would point at a node that no longer exists. That is APG's fallback case.
  - Recommended outcome: focus the new page's main heading (`tabindex="-1"`) or `#main-content`. Alternatively, focus the new switcher trigger so keyboard users stay in the sidebar.
  - Pick one and apply it to both switch and create.
  - On cancel or Escape: return focus to the switcher trigger. Because the menu closed when the dialog opened, focus goes to the trigger, not to the menu item.
  - On a validation error (HTTP 422 per the project convention): keep the dialog open and re-render the form. Focus the first invalid field or an error summary.
- Do not auto-reopen the menu when the dialog closes.

### 8. Mobile

- The SaaS UI article does not cover mobile. The web search surfaced a mobile-specific article, [screensdesign.com](https://screensdesign.com/articles/mobile-workspace-team-switcher-ux/), but I did not read it. Treat mobile points below as convention.
- The existing FLS pattern already handles it: the list opens in flow inside the navigation sheet below `lg`, and as a popover from `lg`.
- The create item and divider should follow the same rule.
- Tap targets: keep `min-h-11` (44px) for the trigger and each row, including the create row.
- A dialog on a small screen should be full-width or near full-screen with a sticky action bar. It should avoid a tiny centred box. Make sure the on-screen keyboard does not hide the submit button.
- After a successful create on mobile, close the navigation sheet as well. Otherwise the user lands in the new organisation with the sheet still covering the content.
- On mobile, the list's scroll region should not scroll-trap inside the sheet. Prefer in-flow expansion over a floating popover.

## Cross-product notes (well-known conventions; not verified in this run)

- Slack: workspace rail or menu, with an "Add a workspace" item at the end.
- Linear: workspace menu in the sidebar header, with "Create or join a workspace" at the bottom.
- Vercel: team switcher with a search box and a "Create team" button pinned at the bottom of the popover.
- GitHub: context switcher with a "Create organization" link.
- Notion: workspace list at the top of the menu, with "Join or create workspace" below.
- Filament and Jetstream are documented above. Both use the user's accessible tenant list. Filament adds a registration link that can be conditionally hidden. Jetstream has no creation permission check by default.
- The common shape across all of them: an identity trigger, a list with the current item marked, then a divider and the create or join action.

## Recommendations for the spec

1. Layout: trigger, then the scrollable organisation list (`menuitemradio`, check on the current one), then a divider, then "Create organisation" (`menuitem`, plus icon). The create item and the divider render only when the host's may-create check passes.
2. State matrix:
   - One organisation, may not create: static text, no caret.
   - One organisation, may create: dropdown.
   - Two or more organisations: dropdown, with the create item only if permitted.
   - No organisations, may create: create call to action.
   - No organisations, may not create: informative message.
3. The create item opens the framework's standard dialog. Close the menu first. On a 422 the dialog stays open with errors. On success, switch into the new organisation and update the content, URL and switcher in one response.
4. Focus: return to the trigger on cancel. After success, move focus to the main heading or content. Use the same behaviour as a normal switch.
5. Long lists: a max-height scroll region with the create item pinned. Search is optional. Show it only above a threshold, or defer it explicitly.
6. Mobile: reuse the in-flow list in the nav sheet, keep 44px targets, close the sheet after create, and use a mobile-friendly dialog.
7. Make the noun configurable by the host ("Organisation", "Pharmacy", "Team"). Offer a host opt-out of the switcher altogether.
8. Open questions to resolve in the spec:
   - Where is the post-create landing page?
   - What is the no-organisation URL?
   - Should there be a search threshold?
   - Should the dialog be a full-screen sheet on mobile?

## Sources

- https://www.saasui.design/blog/saas-workspace-organization-switcher-ux-patterns
- https://filamentphp.com/docs/3.x/panels/tenancy
- https://jetstream.laravel.com/features/teams.html
- https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/
- https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/
- https://www.sap.com/design-system/btp/dna-design/layouts/workspaces/usage (search result summary only)
- https://screensdesign.com/articles/mobile-workspace-team-switcher-ux/ (search result only, not read)

status: ok
