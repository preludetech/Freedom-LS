# Research: UX patterns for the version badge (topic ux_patterns)

Project conventions were read from the code. The general pattern points are from standard guidance and prior knowledge, and no pages were fetched.

## Project conventions that decide it

- The badge is `StatusBadge(tone, label)` rendered by `<c-panel-status-badge :badge="...">`. It is also usable as `tone="..." label="..."`. The tones are `success|warning|error|info|muted`. The brand `SKILL.md` says it wraps `c-chip`, keeps the badge legible in forced-colours mode, and "if it names the state of a record, it's a status badge".
- Existing precedent in `freedom_ls/educator_interface/panels/common/badges.py`: a retired record is `StatusBadge("muted", "Retired")`. The Moderated badge is `info`. `MODERATED_BADGE` is a module constant in `panels/learner/quiz_attempt.py`, passed to templates as a context variable.
- The per-question verdict line, `partials/quiz_attempt_verdict.html`, is a `flex flex-wrap items-center gap-x-4 gap-y-1 text-sm` row drawn after the question. It already carries the Moderated badge, wrapped in `<span class="flex-none whitespace-nowrap">`.
- Brand `visual.md` says dates and codes go in `font-mono`. The deadline label uses `text-muted font-mono` for dates. `size-3` icons are for use inside badges (icon-usage skill).

## Recommended tones

| State | Label | Tone | Why |
|---|---|---|---|
| Current | "Version N · Current" | `success` | A positive confirmation. Quieter alternative: `muted`. Because a current answer is the normal case, prefer `muted`, so only departures from current draw the eye. |
| Superseded | "Version 2 · Superseded (latest is 4)" | `warning` | The answered wording differs from today's wording. The reviewer needs to notice it, but nothing is broken. |
| Retired | "Version 3 · Retired" | `muted` | Matches the existing "Retired" precedent in `badges.py`. It is a lifecycle state, not a fault. |
| Not recorded | "Version not recorded" | `muted` | The reviewer can't act on it. The existing "predates the record" callout carries the explanation. |

Do not use `error`. Nothing about a superseded version is a failure, and `error` is already read as "Failed" and "No attempts left".

Combinations: a retired question also shows its version. When the answered version is retired and a later one exists, "Retired" wins, because the question itself is gone. A not-recorded attempt shows "Version not recorded", with a separate Retired badge if the question is retired.

## Placement

- Common pattern: a status chip sits on the same line as the record's identifier or title, or directly under it as metadata. It is not in a far corner, so it reads as part of the record.
- Recommendation: a metadata line directly under the question heading (before the answer), because the badge says which wording the answer is against. The verdict line is drawn after the question and is the wrong place, because it describes the mark, not the wording.
- Layout: `flex flex-wrap items-center gap-x-2 gap-y-1 text-sm`, badge first, then saved date, then commit. The badge keeps `flex-none whitespace-nowrap`, as the Moderated badge does, so the long label doesn't break mid-badge.

## Commit hash and timestamp

- Short hash: 7 characters, in `font-mono text-xs text-muted`, inside a `<code>` element. Keep the full hash in a `title` attribute (and as text for screen readers if wanted) so the short form stays unambiguous. 7 characters is git's default abbreviation.
- Copy button: a common pattern in code hosts, and not needed here. The user chose no link and no browsing. This is an audit view where the reviewer reads the hash, not a developer workflow. Leave it out under the "don't build what isn't asked" rule. Plain text still lets the reviewer select and copy it.
- Timestamp: use the existing `<c-date>` component or `date` filter, and render it as `<time datetime="ISO">`. Place it after the badge, separated by a middot, and show "saved <date>". Muted text, not a badge.
- If the commit is missing, omit the hash rather than showing an empty or "unknown" value. The badge label already says what is known.

## Accessibility

- WCAG 1.4.1 (Use of Color): status must not rely on colour alone. https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html
- The label text ("Superseded", "Retired", "Not recorded") already carries the state, so the chip passes. Don't use a bare dot or colour swatch.
- The `c-panel-status-badge` keeps forced-colours legibility (per the brand skill), so no extra work.
- The "(latest is 4)" part is part of the label text, so screen readers read it in place. A bare "Superseded" is ambiguous without it.
- Use `·` as a visual separator only. It is fine inside the label, since screen readers read it as a pause or "middle dot". If it reads badly, use "Version 2, superseded (latest is 4)" in an `aria-label`. The visible text must stay contained in the accessible name (WCAG 2.5.3, Label in Name).
- Contrast is handled by the tone tokens. Use `text-muted` only for the date and hash, which are secondary, and not for the badge label.

## What changes the spec

1. Add a `VersionStatus` value with four states (current, superseded, retired, not recorded), each mapped to a `StatusBadge` in a function next to `badges.py`, in the same style as the retired badge there.
2. Render the badge in a metadata row under the question heading, not in the verdict line.
3. Hash is 7 characters in `<code class="font-mono">` with the full hash in `title`. Date is a `<time>`. No copy button, no link.
4. Superseded uses `warning`. Retired and not recorded use `muted`. Current should be `muted` or `success`, which is a choice for the spec.
5. Test by label text, not by tone class.

References: https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html

status: ok
