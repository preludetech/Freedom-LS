# Best practices: organisation logo in the scope switcher tile

Sources are well-known reference pages cited from prior knowledge, not re-fetched in this run.

## 1. Avatar/logo with initials fallback
- Fixed square tile (e.g. 24-32px, `shrink-0`, rounded). Image fills it with `object-fit: contain` for logos (never `cover`, which crops wordmarks) on a neutral background (`bg-white`/subtle border). Use `cover` only for photos of people. Tailwind: `object-contain`. https://developer.mozilla.org/en-US/docs/Web/CSS/object-fit
- Set explicit `width`/`height` attributes (or fixed tile classes) to avoid layout shift. https://web.dev/articles/optimize-cls
- Initials are the fallback when there is no image, and also the fallback when an image fails to load. Pattern: render initials under the image in the same tile, with the image absolutely positioned on top; add `onerror="this.remove()"` (or hide it) so the initials show through. This is CSS/JS-light and works with HTMX. Material UI Avatar and Radix Avatar use the same "image, then fallback on error" model. https://www.radix-ui.com/primitives/docs/components/avatar , https://mui.com/material-ui/react-avatar/
- Take initials from the name (first letters of up to 2 words), upper-case. Keep it as the single no-logo path.

## 2. Alt text: decorative vs informative
- The organisation name sits beside the tile as visible text, so the logo is redundant. Use `alt=""` (decorative) to stop screen readers announcing the name twice. If the logo ever appears without the name, use `alt="<Org> logo"` (or just the name). https://www.w3.org/WAI/tutorials/images/decorative/ and https://www.w3.org/WAI/tutorials/images/functional/
- Initials fallback text should be `aria-hidden="true"` when the name is visible beside it.
- In a listbox/menu, the accessible name of each option should be the org name only, not name plus image text.

## 3. Choosing the variant for a small tile and dark mode
- Small square tile: prefer the square "profile" logo (made for avatars). Fall back to the wide logo (with `object-contain`, it letterboxes and is often unreadable at ~28px), then to initials.
- Dark mode: if the UI sidebar is dark, prefer the dark-background logo variant; if none, use the regular logo on a light tile (`bg-white` padding) so it stays legible. Choose by the surface the tile sits on, not only by the user's colour scheme. Pick the variant in one place (a model/helper method such as `logo_for_tile(dark: bool)`), not in templates.
- If a project supports both themes, either render both with `dark:hidden`/`hidden dark:block` or use `<picture>` with `prefers-color-scheme` sources. https://developer.mozilla.org/en-US/docs/Web/HTML/Element/picture
- Profile-logo precedence suggestion: profile logo, then (dark sidebar ? dark logo : logo), then initials.

## 4. Library data contract (django-panel-framework)
- Add an optional field with a default to the dataclass, e.g. `logo_url: str | None = None`, so existing hosts that build `ScopeOption(label, url, is_current)` keep working (append the field at the end; keep it keyword-friendly; use `slots/frozen` as before). Python dataclass default rules: https://docs.python.org/3/library/dataclasses.html
- Pass a resolved URL string (or `None`), not a model/ImageField: the library stays decoupled from the host's storage and models. The host decides variant, thumbnails and dark/light. Optionally also an optional `logo_dark_url: str | None = None` only if the library itself must switch on theme; otherwise keep one field and let the host choose.
- Template: `{% if option.logo_url %}<img ...>{% else %}initials{% endif %}`. Default behaviour with no logo is byte-for-byte the old initials tile, so it is backwards compatible. Cover this with a test for both paths.
- Semver: a purely additive optional field is a minor release. Document it in the changelog and the host-config docs. https://semver.org/
- Host override of the partial (the FLS stopgap) should be deleted once the field exists; note this in the spec's todo.

## 5. Performance
- Serve a small rendition (2x of tile size, e.g. 64px for a 32px tile) rather than the full logo; the cohort-report logo may be large. Use the host's thumbnailer if present; otherwise the profile (square) logo is usually already small.
- Dropdown options are hidden until opened, yet the images still fetch unless lazy. Use `loading="lazy"` and `decoding="async"`; note that the trigger tile (visible) should not be lazy. Hidden (`display:none`) lazy images are deferred by browsers. https://web.dev/articles/browser-level-image-lazy-loading
- Few organisations per user, so the cost is small; avoid N+1 by `select_related`/loading logo fields in the same query as the scope list (no per-option storage lookups; `.url` on a file field is cheap but may call remote storage for signed URLs).
- Cache headers on media are the host's concern.

## 6. Accessibility
- Don't convey meaning by logo alone; the name stays visible. Keep the current-scope marker (`aria-current`/check) independent of the image.
- Logo on a contrasting backing tile so low-contrast marks remain visible (WCAG 1.4.11 applies to meaningful graphics; logos are exempt, but legibility still matters). https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html
- Broken images must not leave a visible broken-icon or empty tile: fallback to initials (section 1).

## Takeaways for the spec
1. Add `logo_url: str | None = None` (additive) to `ScopeOption`; template renders `<img alt="" loading="lazy" class="object-contain">` over an initials tile with onerror fallback.
2. FLS's organisation scope config resolves the URL (profile logo, then dark/regular logo, then none) and passes it.
3. Remove the First Class LMS partial override and `scope_logo` tag after the pin bump.
4. Tests: with logo, without logo, broken image fallback markup, existing hosts unchanged.

status: ok
