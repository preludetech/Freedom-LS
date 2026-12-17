# Research: how reference implementations solve it

Question: how do products and libraries draw initials for an organisation/workspace/team switcher when there is no logo, and how does the host override the initials?

## Findings

| System | Initials rule | Host override | Fallback when nothing |
| --- | --- | --- | --- |
| Filament (Laravel) tenant switcher | Generated from the name by ui-avatars.com | Tenant model implements `HasAvatar::getFilamentAvatarUrl(): ?string`. A custom avatar provider can replace the ui-avatars service. | `null` from the hook falls back to the default generated avatar |
| react-avatar (Sitebase) | Default `defaultInitials` in `src/utils.js` (rule not read). `maxInitials` caps the length: with 2, "Foo Bar Var" gives "FB". | `initials` prop takes a string or a function `fn(name, props)`. It can be set per component or globally on `ConfigProvider`. | Not read |
| MUI Avatar | None built in. Letters are passed as `children`. The docs' `stringAvatar()` helper builds the letters and colour from a name (code not shown). | The host passes any `children`. | Failed image: `children`, then the first letter of `alt`, then a generic icon |
| Radix Avatar | None. `Fallback` takes any children, and `delayMs` avoids a flash. | The host renders whatever it wants inside `Fallback`. | The fallback is the only thing shown when the image is missing |
| shadcn/ui team switcher | Not confirmed. The fetched page did not include `team-switcher.tsx`. The block takes a logo component per team (unverified). | Not confirmed | Not confirmed |

Not researched: Slack, Linear, Vercel, GitHub, Django admin, django-unfold and Laravel Jetstream. Nothing was fetched for them.

## What this means for the chosen design

- The user's chosen design is a host-supplied callable on the framework config that returns the initials, with an icon when it returns nothing. It matches the shape of the two closest precedents.
  - Filament's `HasAvatar` is a host hook on the tenant. Its `null` return means "use the default".
  - react-avatar's `initials` is a function the host supplies, with a built-in default as the fallback.
- The framework keeps its own default rule (the `initials` filter) for hosts that set no hook. Both precedents keep a default and let the host replace it.
- MUI's chain (children, then the first letter of `alt`, then an icon) is a precedent for ending in a generic icon when no letters can be derived. That matches FLS's "a name with no letters shows the icon".
- Libraries that let the host choose the length (`maxInitials`) or the whole function leave the rule to the host. This supports FLS pointing the hook at `Organisation.initials` and not copying the rule into the framework.

## Sources

- https://filamentphp.com/docs/3.x/panels/tenancy
- https://github.com/Sitebase/react-avatar
- https://mui.com/material-ui/react-avatar/
- https://www.radix-ui.com/primitives/docs/components/avatar
- https://ui.shadcn.com/blocks/sidebar (no team-switcher source found on the fetched page)

status: ok
