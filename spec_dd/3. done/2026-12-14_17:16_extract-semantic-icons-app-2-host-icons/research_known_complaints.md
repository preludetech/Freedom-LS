# Research: known complaints about icon libraries that accept custom icons

## Recommendation

The idea already covers the two worst complaints: silent blank or fallback icons for typos (unknown names raise, startup checks) and name collisions between plugins (registration rules, precedence). It leaves the **SVG sanitising** and **dev-time staleness** complaints open or unaddressed. The spec should add these requirements:

1. **Normalise every own SVG at load time, once.** Keep `viewBox`, drop root `width`/`height`, `class`, `id` and metadata (`<title>`, `<desc>`, editor namespaces). Fail the check if there is no `viewBox`, because the icon cannot scale without one.
2. **Handle `currentColor` explicitly.** This is the most-reported custom-SVG complaint. Either rewrite hard-coded `fill`/`stroke` to `currentColor`, or put a check warning on files that hard-code colours. Decide which one. Do not leave it implicit. Allow an opt-out for deliberately multi-colour logos.
3. **Handle duplicate internal ids.** Reject (check error) or uniquify `id`, `url(#..)` and `href="#.."` references in own SVGs. Inlining the same SVG twice otherwise breaks gradients, masks and clipPaths.
4. **Invalidate the parsed-SVG cache in dev.** Key it on file mtime, or clear it on the autoreloader. Use the same invalidation hook the idea already plans for tests.
5. **Accessibility.** Keep the existing accessible-name behaviour for own SVGs. Strip any embedded `<title>` so it does not double up with the accessible name. Decorative icons get `aria-hidden`.
6. **Pin down the registry's behaviour on upstream renames.** A custom set that maps to a missing glyph must fail `check`, as the idea says. Add an error that names the set, the semantic name and the missing glyph.

## Complaint-by-complaint

| Complaint | Evidence | Does the idea cover it? | Spec should require |
|---|---|---|---|
| Custom SVG ignores `currentColor` (hard-coded `fill`/`stroke` from Figma or Illustrator) | Wagtail docs tell authors to set `fill="currentColor"` or remove fills. unplugin-icons issue 292 reports fills overridden to one colour. The README and a Lightrun thread show users writing `transform` callbacks to inject `fill="currentColor"`. Reports on Ionic, Shopify and Discourse forums say the same. | No. Only "existing safety check" and a sanitising question left open. | Item 2 above. A check warning (`W`-level) on literal colours in own SVGs, plus a documented rule. A test with a hard-coded-fill SVG. |
| Hard-coded `width`/`height` stops sizing by class | unplugin-icons README advises leaving width and height unset so the plugin sets them. `django-includecontents` strips them (the idea cites this). | Partly: listed as open ("strip width, height, class, id"). | Settle it: strip root `width`/`height`, keep `viewBox`. Test that `class` from `<c-icon>` sizes the output. |
| `viewBox` lost, icon renders clipped or at wrong scale | Follows from stripping width and height. With no `viewBox` the icon cannot scale. | No. | Check error if `viewBox` is missing and cannot be derived from width and height. Never strip it. |
| Duplicate ids and gradients when the same SVG is inlined twice | Duplicate ids are invalid HTML, and `url(#id)` resolves to the first match in the document (see sources). Hard to notice because the copies often look identical. | No. | Item 3. Test that renders one gradient SVG twice on a page. |
| Silent blank icons or a placeholder for a typo | astro-icon falls back to a black box or a placeholder for a missing icon. Icon fonts show a blank space. | Yes: unknown names raise at render and checks run at startup. | Keep it. Also check that an SVG file path that is missing at render raises, not only at startup. |
| Name collisions between plugins | Wagtail resolves duplicates by `INSTALLED_APPS` order, so the winner depends on config. | Yes: collisions are an error, precedence is fixed. | Keep it. The error message should name both apps. |
| Stale icons in dev | astro-icon issue 207: the dev server needs a restart to pick up icon changes. | No: "read once" and "merged registry cached" with no dev story. | Item 4. Test that editing the file changes the render under `DEBUG`, or document the restart. |
| Per-render file reads | Common in template-tag SVG packages that read the file on each call. | Yes: read once, merged registry cached. | Keep it. Test the file is read once across many renders. |
| Icon set JSON size | Iconify full collections are large. unplugin-icons and astro-icon exist to load only used icons. | Partly: shipped sets exist. A custom set could be big. | Read lazily by active set, and read only the active one. Document that a custom set should be a subset. |
| Upstream renames or removes glyphs | Iconify collections rename icons between releases, which breaks mappings. | Yes: checks verify every mapped glyph and variant exists. | Keep it. A data-bundle bump in CI runs `check`. |
| Accessibility: missing titles, a duplicate `<title>` | Many inline-SVG packages leave the `<title>` to the author. | Yes in part: accessible name already handled by the shared render path. | Item 5. |
| SVG safety (scripts, event handlers, external refs) | Inlining user-supplied SVG is an XSS vector. | Yes: the existing safety check. | Run it on every own SVG. Check that `<script>`, `on*` attributes and external `href` fail. |

## Sources

Search results only; I did not open the issue threads in full, so details marked "reports" come from search snippets.

- Wagtail icons docs: https://docs.wagtail.org/en/v7.4/advanced_topics/icons.html.md
- unplugin-icons issue 292 (fills and currentColor): https://www.github.com/unplugin/unplugin-icons/issues/292
- unplugin-icons README: https://github.com/unplugin/unplugin-icons
- astro-icon issue 207 (dev server restart): https://www.github.com/natemoo-re/astro-icon/issues/207
- astro-icon issue 206: https://www.github.com/natemoo-re/astro-icon/issues/206
- astro-icon README: https://github.com/natemoo-re/astro-icon
- Duplicate SVG ids: https://dev.to/dhseadev/twelve-gradients-one-id-dhseadev-3j5p
- vite-svg-loader duplicate ids: https://github-redirect.dependabot.com/jpkleemans/vite-svg-loader/issues/144
- Discourse custom icons with currentColor: https://meta.discourse.org/t/use-custom-icons-with-curentcolor/198704
- Ionic forum, colour not applied to a custom SVG: https://forum.ionicframework.com/t/color-attribute-not-applied-to-custom-svg-icon/211856

Not researched in this pass: Font Awesome kits, Iconify runtime issues and the Django `inline_svg` package. The table rows for them rest on general knowledge, not on cited threads.

status: ok · reason: complete, with the stated gaps
