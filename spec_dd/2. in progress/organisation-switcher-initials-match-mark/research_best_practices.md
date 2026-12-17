# Research: best practices (organisation-switcher-initials-match-mark)

Scope: the `initials_of` hook on django-panel-framework's `ScopeConfig` (next to `image_url_of`), returning `str | None`, icon fallback on `None`. FLS points it at `Organisation.initials`.

## 1. Deriving initials from names

- Take the first extended grapheme cluster (UAX #29) of each word, not `word[0]` or a codepoint. Taking a codepoint can split combining marks or Brahmic conjuncts from their base letter. Python's `str` indexes codepoints, so `str[0]` has this problem. Use the `regex` package's `\X` or an equivalent only if the host needs full script correctness. A letters-only filter plus `str.isalpha()` is the usual cheap approximation.
- One-word names (mononyms) are real. Produce a result and do not fail. FLS's existing rule (first two letters of a one-word name) is a legitimate choice. Single-letter and two-letter monograms are both common.
- Return empty or `None` when the name has no letters (for example `"123"`, `"---"`). Handle the empty-string case explicitly everywhere. This matches the "icon on `None`" decision.
- Cap the length (two characters is the norm) so the tile does not overflow. Uppercase for display, ideally with locale-aware casing.
- Non-Latin and caseless scripts (CJK, Arabic, Indic) need care. Initials are a Western convention, and the first grapheme cluster is the common fallback. Discourse falls back to the first grapheme cluster of the name.
- Implication: keep the single source of truth in `freedom_ls.base.initials.two_or_one` and have the hook reuse it. Do not re-derive initials in the framework. That is what makes the two tiles match.

Sources:
- https://localize-person-names.hexdocs.pm/cultural_naming_conventions.md
- https://localize-person-names.hexdocs.pm/conformance.html
- https://www.unicode.org/reports/tr29/
- https://gitlab.gnome.org/GNOME/libadwaita/-/merge_requests/279
- https://dev.gajim.org/gajim/gajim/-/merge_requests/855
- https://meta.discourse.org/t/emoji-letter-avatars/306159/3

## 2. Optional host-supplied callable hooks in a reusable library

Partly from general practice and Django docs. The searches did not find a source dedicated to this topic, so treat these as recommendations and not citations.

- Default to `None` (no hook). The library then keeps its current behaviour, so adding a field to the `ScopeConfig` dataclass is backward compatible. Add it as a keyword-only or defaulted field, last, so positional construction does not break.
- State the `None` semantics in the docstring: `None` or an empty string means "no initials, draw the fallback icon". Treat empty string the same as `None` (falsy check) in the template or helper.
- Define the hook's signature as a type alias (for example `Callable[[Scope], str | None]`), mirroring `image_url_of`. Keep the two hooks symmetrical in naming, arguments and docs.
- Decide the precedence order when both hooks are set (image first, then initials, then icon) and document it.
- Do not swallow exceptions from the host callable. Let them propagate so bugs are visible. Validate cheap things up front only: use a system check that the attribute is callable if set.
- Register system checks with Django's check framework. Use a warning rather than an error for non-fatal misconfiguration, because ERROR or above blocks management commands. A check for a non-callable `initials_of` is arguably an error, since it would crash at render time.
- Backward compatibility and versioning: this is an additive, defaulted change, so it is a minor version bump. Add a changelog entry and a docs section. Pin the FLS dependency to the new release by tag, per the xpkg flow. Django's own policy keeps a deprecation for at least 2 feature releases. If the framework's existing `initials` filter default changes, announce that separately.
- Keep the existing `initials` filter as the default fallback when no hook is set, so other hosts are unaffected.
- Test in the library: hook unset (old behaviour), hook returns a string, hook returns `None` (icon), hook returns an empty string.

Sources:
- https://docs.djangoproject.com/en/stable/ref/checks/
- https://code.djangoproject.com/ticket/35674

## 3. Accessibility of initials tiles and fallback icons

- If the tile sits next to the organisation name, which is the switcher case, it is decorative. Hide the whole tile, including initials and fallback icon, with `aria-hidden="true"`. Otherwise a screen reader announces "N O" next to "Northside".
- If the tile stands alone, give the container `role="img"` and an `aria-label` with the full name, and hide the inner initials and icon with `aria-hidden`.
- Images inside a decorative avatar use `alt=""`.
- Fallback icons use `aria-hidden` when initials or an image are present, and generally in decorative use too.
- Do not rely on initials alone for identity. The name must remain available as text.
- Check colour contrast of initials against the tile background (WCAG 1.4.3, 4.5:1, or 3:1 for large text).
- Implication: the framework partial should keep one `aria-hidden` wrapper for the tile, whether it renders image, initials or icon, so the three states behave the same for assistive technology.

Sources:
- https://gitlab.com/groups/gitlab-org/-/epics/6953
- https://stratakit.bentley.com/docs/components/avatar
- https://opensource.ebay.com/evo-web/components/avatar/accessibility
- https://www.mintlify.com/saugatxyz/softui/api/avatar
- https://developer.salesforce.com/docs/component-library/bundle/lightning-avatar/documentation

status: ok
