# Reference implementations: organisation switcher with logos

Scope: how other products and libraries carry a logo to a switcher tile, with initials fallback. Web findings are limited to what I could verify; Slack, Linear, Vercel, GitHub and Notion were not fetched, so nothing is claimed about them.

## Verified findings

### shadcn/ui sidebar TeamSwitcher
- Data shape: a `teams` array of objects `{ name, logo, plan }`. `logo` is a component (a lucide-style icon), not a URL. Sample teams are Acme Inc (Enterprise), Acme Corp. (Startup), Evil Corp. (Free).
- The component keeps the active team in state, defaulting to the first. Each list option shows logo, name and a keyboard shortcut. The trigger shows the same logo and name.
- No fallback is built in. The sample data always has a logo. A third-party variant (shadcn.io) shows a coloured avatar with initials instead.
- I could not confirm the exact data in the `sidebar-02` block source.
- The pattern is: the same tile on the trigger and on every option, and the data object carries the logo.
- URLs: https://ui.shadcn.com/docs/components/radix/sidebar.md · https://www.mintlify.com/ephraimduncan/blocks/components/sidebar/sidebar-02 · https://www.shadcn.io/blocks/sidebar-team-switcher

### Radix Avatar (and shadcn Avatar, which wraps it)
- Parts are `Avatar.Root`, `Avatar.Image` and `Avatar.Fallback`. The fallback shows while the image loads or if it fails, and takes any children, so it holds initials.
- `delayMs` on the fallback avoids a flash of initials on fast loads. `onLoadingStatusChange` on the image reports the loading state.
- Lesson: the fallback covers a broken image URL as well as a missing logo. A server-rendered Django tile only decides on "has a logo"; a dead file would show a broken image unless an `onerror` handler is added.
- URL: https://www.radix-ui.com/primitives/docs/components/avatar

### django-unfold
- `SITE_DROPDOWN` is a list of `{icon, title, link}` dicts. The icon is an icon name, so it has no logo images.
- `SITE_ICON` and `SITE_LOGO` are each `{"light": callable(request) -> static path, "dark": callable(request) -> static path}`. A single callable can replace the dict for both modes, with the advice to "optimise for 32px height".
- Lesson: light and dark variants are separate values resolved per request, and a single value is accepted as the simple case.
- URL: https://unfoldadmin.com/docs/configuration/settings/

## In-repo prior: First Class LMS
Files: `/home/sheena/workspace/first_class/First-Class-LMS.git/main/templates/panel_framework/partials/scope_switcher.html` and `.../apps/project_setup/templatetags/scope_logos.py`.
- The project shadows the framework partial and keeps the same markup. It adds a `{% scope_logo request [option.url] as logo_url %}` tag call on the trigger, on each option, and in the single-scope static variant.
- A `scope_tile` `partialdef` draws the tile. With a logo it is a `size-6 rounded-md bg-surface ring-1 ring-border` span holding `<img alt="" class="size-full object-contain p-px">`. Without one it is a `bg-surface-2` initials span (`label|initials`, `text-[0.625rem] font-bold`). Both are `aria-hidden`, since the label is beside them. The tile is `data-scope-logo` or `data-scope-initials`, which helps tests.
- The tag works around `ScopeOption` having no logo. It takes `request.panel_scope_config` and `request.panel_accessible_scopes`, then matches each scope to the option by rebuilding `scope_url(...)` and comparing it to `option.url`. With no URL it matches the current slug. The result is the scope's `profile_logo` URL, else `logo` URL, else `""`. That order matches FLS's organisation chip on course cards.
- It ignores the dark-background logo. The tile has a surface background and ring, not a dark-mode switch.
- Weak point: matching by rebuilt URL is a workaround. The cleaner fix is a `logo_url` on `ScopeOption`, which is what the idea proposes.

## Takeaways for the spec
1. Every reference puts the logo on the option data (shadcn `teams[].logo`, unfold per-mode callables). FLS should add an optional `logo_url` (string, empty when none) to `ScopeOption` and have the scope config supply it.
2. Use the same tile on trigger, each option and the single-scope static state. FLS's `scope_tile` partialdef does this.
3. Fallback is initials in the same-size tile. Decide whether to handle a broken image URL (Radix does, FLS's override does not).
4. Dark mode: unfold models light and dark as separate values; shadcn does nothing. FLS organisations have a dark-background logo. The spec must decide whether to use it or keep the neutral `bg-surface` tile with `profile_logo` first. The First Class override takes the second route.
5. Size: a small square tile (shadcn about 32px, unfold advises 32px height, First Class `size-6`), `object-contain`, rounded, `alt=""` with `aria-hidden`.
6. Once the framework carries the logo, First Class's override and `scope_logo` tag can be deleted.

status: ok
