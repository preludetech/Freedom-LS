# Research: ux_patterns

## Findings

1. **One entity, one monogram across surfaces.** The switcher and `<c-organisation-mark>` both stand for the same organisation, so they should draw the same glyph. The idea's table shows they do not (Northside is N vs NO). Matching them is the pattern. The fix is to have the switcher call `Organisation.initials` (via a `ScopeConfig` hook) so the mark and the switcher cannot drift.
2. **Initials tile vs generic icon in a 24px tile.** The repo already uses a fallback chain of profile logo, then logo, then initials, then a generic `unknown` icon. The switcher's chain is image, then initials, and has no icon step. For a name with no letters (e.g. "123"), the framework filter renders "1". The mark shows the icon. The hook should follow the mark: when it returns nothing, show the icon.
3. **One vs two letters at small size.** The sources give no accessibility rule. Backstage UI uses one initial at small sizes and two at larger ones ([Backstage avatar](https://ui.backstage.io/components/avatar)). Shopify and Mintlify show two initials as typical, capped at two ([Shopify avatar](https://shopify.dev/docs/api/app-home/latest/web-components/media-and-visuals/avatar), [Mintlify avatar](https://www.mintlify.com/saugatxyz/softui/api/avatar)). Letter count is a density choice. The decision here is consistency over per-size optimisation: the mark's two letters (`two_or_one`) at 24px. The switcher tile is `text-[0.625rem]` (10px) in a `size-6` box. Two bold capitals fit, but a visual check is worth doing. The mark's `size-8` / `text-sm` is the closest comparison.
4. **Screen readers.** GitLab says to hide an avatar with `aria-hidden="true"` when adjacent text names the entity, so only the text is read ([GitLab avatar a11y](https://gitlab.com/groups/gitlab-org/-/epics/6953)). Backstage does the same through a "decoration" purpose. Shopify differs: it leaves initials visible to screen readers ([Shopify avatar](https://shopify.dev/docs/api/app-home/latest/web-components/media-and-visuals/avatar)). Both the mark and the switcher tile already follow the first pattern. The initials span has `aria-hidden="true"` and the image has `alt=""`. The org name sits beside the tile as visible text. Keep this. The icon fallback needs the same `aria-hidden` treatment, as the mark's does.

## Repo rules checked

- **Brand-guidelines skill:** none found under `claude_plugins`. No brand rule on monograms.
- **Cotton component** `freedom_ls/content_engine/templates/cotton/organisation-mark.html`:
  - Chain: `profile_logo`, then `logo`, then `organisation.initials`, then `<c-icon name="unknown">`.
  - Docs: "The mark never carries the accessible name"; the initials and icon spans are `aria-hidden`.
  - Icon size is `size-[1.25em]`, so it scales with the circle's font size.
  - Shape: circle (`rounded-full`), initials on `bg-surface-2`, `font-semibold text-on-surface`.
- **Framework switcher** `panel_framework/partials/scope_switcher.html`:
  - The `scope_tile` partial is rendered in three places: trigger, each option, and the static single-scope label.
  - Image (`data-scope-image`, `alt=""`), else `<span data-scope-initials aria-hidden="true">{{ label|initials }}</span>`.
  - Shape: `size-6 rounded-md`, `text-primary font-bold`, `text-[0.625rem]`. This is a rounded square, not the mark's circle.
  - A hook change must cover all three call sites. They all go through the one partial.
- `claude_plugins/fls-dev/resources/mockup_shells.md` (lines ~61-63) documents the current mismatch ("no icon fallback"). Update it when this lands.

## Implications for the spec

- Match the **glyph** (the initials text and the icon fallback), not the shape or colour. Square vs circle and primary vs on-surface text are a separate, deliberate difference. Unifying them is out of scope unless asked.
- The icon fallback inside the switcher needs a framework icon. The mark's `unknown` icon is an FLS cotton icon, so the framework tile cannot reuse it. Decide which icon the framework draws, probably a `c-panel-icon`. Keep `aria-hidden` on it and size it to the 24px tile (about `size-4`).
- Keep `data-scope-initials` / `data-scope-image` test hooks. Consider adding a hook for the icon case.
- The switcher uses `{{ label|initials }}` where `label` is the display name. The hook should receive the scope object, not the label. A label-only hook cannot reach `Organisation.initials`.

status: ok
