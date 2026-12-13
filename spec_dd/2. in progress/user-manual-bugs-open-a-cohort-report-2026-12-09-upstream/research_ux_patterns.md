# UX patterns: organisation logo in the scope switcher

## FLS rules found (claude_plugins)

- No brand-guidelines skill exists (glob for `*brand*` found nothing). No rule on avatars or initials beyond the mockup shell.
- `claude_plugins/fls-dev/resources/mockup_shells.md` line 60: sidebar item 1 is the overline "ORGANISATION", then a bordered box with a **24px initials tile**, the organisation name and a chevron. The header avatar is a 40px circle with white initials (line 43). So the tile is 24px and the mockup says "initials tile"; the spec should decide whether the mockup text changes to "logo, initials when none".
- `fls-dev/skills/panel-framework/SKILL.md` line 110: a stored image shows the current image, or "No image uploaded". Lines 138-140: person avatars use `<c-panel-avatar-chip>` (people, not scopes).
- `fls-dev/skills/educator-interface/SKILL.md` line 35: the Organisation settings page has Logos (main, dark-background, profile) that can be changed or removed.
- `fls-dev/skills/file-storage/SKILL.md`: logos are public files under `organisations/`, so they are cached and need no signed URL.

## Common patterns (switchers: shadcn sidebar team switcher, Stack Auth, Slack, Linear, Notion)

1. **Tile shape and size.** A fixed square with rounded corners (about 6px radius, `rounded-md` or `rounded-lg`). Size is 24px in a dense trigger, 20 to 24px in dropdown rows, 32px in roomier headers. The shadcn header tile is `aspect-square size-8 rounded-lg`. Rounded square for organisations and circle for people is the usual split. It keeps organisations visually distinct from the circular user avatar. Keep the 24px tile and the existing initials tile footprint so rows do not shift.
2. **contain vs cover.** Use `object-contain` for logos, never cover. Cover crops wordmarks and marks. A profile (square) logo can fill the tile, but contain is still safe if the file is not exactly square. Add 1 to 2px padding inside the tile and a hairline border or neutral light background (`surface-2`) so white or transparent logos do not vanish. Initials tiles keep their current coloured fill.
3. **Which variant in a small tile.** Use the **profile (square) logo** first. A wide wordmark at 24px is unreadable. Fallback order to propose: profile logo, then main logo (contain, letterboxed), then initials. The dark-background logo is not a candidate for the tile unless the surface is dark.
4. **Dark mode and light/dark swapping.** The sidebar is white in the mockup, so the main/profile logo applies. Swap to the dark-background logo only if the sidebar or page gets a dark theme. If a theme switch is added, the usual approach is two `<img>` elements toggled by `dark:` classes, or `<picture>` with `prefers-color-scheme`. Do not build this now (no dark theme in the shells); record it as an open point.
5. **Mixed lists.** Initials and logos must share identical tile size, radius and alignment, so names line up. The initials tile is a same-size tile with a tinted background. Give both a thin border so the logo tile has the same visual weight. Do not stretch initials into the logo slot or leave a blank gap.
6. **Current item marker.** Common patterns are a check icon right-aligned on the current row, or bold/tinted row. Marking with the logo tile alone is not enough. Keep whatever the existing partial does (the trigger shows the current one, the list marks it), and do not add a second mechanism.
7. **Collapsed sidebar.** The collapsed state shows only the tile, usually with a tooltip carrying the name. This is why the tile must be recognisable alone: the logo tile helps here. FLS's sidebar is a fixed 256px, so collapse is probably not applicable. Check whether the educator interface collapses on narrow widths.
8. **Mobile.** The tile stays 24px (touch target is the whole trigger row, at least 44px high). The dropdown rows keep the same tile. Ensure images have `alt=""` (the name is beside it) and `loading="lazy"` is unneeded for a handful of options. Set explicit width and height to avoid layout shift.
9. **Failed image.** Pattern: fall back to initials when the image errors (`onerror`), as Radix and shadcn `AvatarFallback` do. Server-side the choice is "has logo file", so a missing file still shows a broken image; consider an `onerror` fallback only if cheap.

## Suggested spec decisions

- Square rounded 24px tile, `object-contain`, 1-2px padding, hairline border; same footprint as the initials tile.
- Order: profile logo, main logo, initials. Dark-background logo not used on the current white sidebar.
- Same tile in trigger and every option; initials fallback only when no logo.
- Update `mockup_shells.md` line 60 and the educator-interface skill to say "logo tile (initials when none)".

## Sources

- https://ui.shadcn.com/docs/components/radix/sidebar.md (team switcher, square rounded tile)
- https://www.shadcn.io/blocks/sidebar-workspace-switcher
- https://www.shadcn.io/examples/avatar-with-placeholder-initials-square
- https://mintlify.com/stack-auth/stack-auth/components/team-switcher (initials fallback)

Points on Slack, Linear and Notion come from general knowledge, not fetched pages.

status: ok · reason: complete
