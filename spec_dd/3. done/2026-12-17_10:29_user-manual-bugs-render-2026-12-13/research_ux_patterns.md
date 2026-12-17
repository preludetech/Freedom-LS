# Research: UX patterns for the 2026-12-13 render run's product bugs (A1-A6)

Topic `ux_patterns`. Question: what are the common UX patterns for phone tab overflow, inline error clearing, progress labels, access-denied pages, logo fallbacks, CSV example rows and demo data?

## What the project already prescribes

Read: `.claude/skills/brand-guidelines/SKILL.md` (not opened, only `visual.md` and `voice.md`), `claude_plugins/fls-dev/skills/{educator-interface,panel-framework,domain-glossary}`. A search of fls-dev found no rule on tab-row overflow, logo fallbacks or progress labels beyond those below. The panel-framework package's own tabs skill is not in this repo; the tab component lives in the extracted package, so a fix to the tab row follows `Skill(xpkg:extracted-packages)`. Earlier research on tabs: `spec_dd/3. done/2026-09-26_16:41_educator-interface-1-panel-framework-core/research_tabs_and_history.md`.

Rules that constrain the fixes:

- **No sideways page scroll; wide things scroll in their own container** (`visual.md` line 120, checklist line 165). A scrolling tab row fits this if the page itself never scrolls sideways.
- **Button/label on one line down to 375px** (line 116). A "More" label or tab label must not wrap. This rules out wrapping tabs onto two lines as the first choice.
- **One kind of thing, one look** (principle 6). The tab row is one shared component, so the fix goes in it, not on the learner and cohort pages separately.
- **Expand chevron shows open state** (line 124). A "More" menu button is a menu button: it ends in `<c-icon name="dropdown">` that points down closed and up open (`group-aria-expanded/menu:rotate-180` in `<c-dropdown-menu>`). Icons are single-colour outline via `<c-icon>`.
- **A page a person cannot use** (line 86, checklist 168): a large centred `<c-icon>` (`size-12`) with plain text under it, never a callout. This governs bug 4 directly. An `c-error-page` shell is used for full blocked pages. The 404 sample in `voice.md` line 159 is "This page doesn't exist ... Head back to [your dashboard]".
- **Error copy** (`voice.md` 58-71, 30): name the specific problem, suggest the fix, leave blame out, end on a full stop. Plain word for a refusal, never a softened one (checklist 166). The earlier spec adds: say "the people who run this site", never "admin" or "builder".
- **Field error stays text beside the field** (line 110); only non-field errors are a callout. Error text is `text-error` (Signal, 5.0:1 on white).
- **Status**: a record's state is `<c-panel-status-badge tone label>` (tones success, warning, error, info, muted), "on any screen ... learner-facing views". A label that is not a status is `<c-chip>`. Colour never carries a result alone: marked answers use tint plus icon plus text (lines 112, 186). A deadline is `<c-deadline-label>`.
- **Course outline rows** are `learner_interface/partials/course_minimal_toc.html#course-children`, used everywhere a course's content is listed (principle 6). Any state label for a form goes into those rows once.
- **Educator-interface skill** already uses the words "Not started" for a registration with no attempt (line 62), so "Not started / In progress / Complete" is existing vocabulary. Check `Skill(fls-dev:domain-glossary)` before adding "In progress".
- **Import help text** (`voice.md` 96-130): requirements are a key-value list, not prose; "a textarea that asks for one record per line is an import wearing a form's clothes". Field help is one short line. Example row is not forbidden, but it must follow this.
- **Co-branding** (`voice.md` 144-145): learner-facing UI carries the deploying organisation's brand. A logo fallback must not show FreedomLS's mark in place of the organisation's.
- **Stored images** (panel-framework SKILL line 110): shows the current image, or "No image uploaded".
- **Marketing/docs** (`voice.md` 29): "Screenshots are of the real app." Show, don't tell (principle 1): real numbers, real names.
- **Dates** `3 Nov 2026` via `<c-date>`; relevant to "Missed deadline" on seed data (bug B7).

## 1. Tab rows that overflow at 375px

Options and where each wins:

| Pattern | Good for | Cost |
|---|---|---|
| Horizontal scroll plus edge fade | Touch-first, any tab count, keeps every tab and keyboard order | Needs a cue, or tabs stay hidden (the current bug: no cue at all) |
| Scroll plus chevron/arrow buttons | Desktop mouse users with narrow windows | Extra controls eat width; on a 375px phone they cover tabs; swiping already works |
| "More" overflow dropdown (Priority+) | A few primary tabs and a tail of rarely used ones, pointer users | Needs script to measure; hides the active tab if it is in the menu; the "More" label must fit the longest item (ServiceNow) |
| Wrapping to two rows | Few, short tabs | Breaks the "tab strip" reading and moves the content under the strip as tabs reflow; Chrome guidance says keep tabs on one row |
| Convert to `<select>` | Tab count above about 6-7, or deep labels | Loses the at-a-glance reading and the visible active state; a different widget for the same job; native and accessible on phones |

Guidance found:

- Chrome's tabs guide: scroll is the default and "always" for touch-first interfaces. Hide the scrollbar and fade each edge that has more tabs beyond it. A fade suits tabs better than a shadow and works on any background. Scroll the selected tab into view on each selection. A "More" menu suits few primary tabs plus a tail, with mostly pointer users.
- web.dev: signal off-screen content with a shadow or gradient on the truncated edge. Visa: crop the third tab so it is plain more is there. Visa says over five tabs, consider another pattern; Workday says 6 or 7.
- Red Hat: do not show overflow buttons when all tabs fit.

With 5-6 tabs (learner page has Overview, Courses, Messages, Settings, History; cohort page has more): this is the edge case of both numeric limits, but still under them. The best fit is scroll with an edge fade (or a cropped last tab) plus scroll-selected-into-view. It needs no script to measure, keeps order stable, uses no extra width and matches phone swiping. A "More" menu is poor here: only one or two tabs are hidden and the hidden ones (History, Settings) are real destinations, not a tail of rare ones. A select suits only if tabs grow past about 7. Chevron buttons are a desktop-narrow-window aid and can be a later addition.
Also note: the reproduce case is that History/Settings are the hidden ones, so the active-tab-into-view rule matters when a person arrives on History by link.
A cheaper cue that needs no fade: letting the tabs fit by shortening labels or icons is out because labels must stay whole; do not rely on it.

Accessibility notes: fade is decoration, so keep the tab list a focusable scroll region or let focus moving between tabs scroll it; do not hide tabs from keyboard order.

## 2. Inline validation: when does an error clear

Common practice (Baymard excerpts, Smashing, A List Apart, Chrome):

- Show the first error late (on blur or on submit), never while typing: validation on every keystroke makes false errors and breaks flow (Baymard saw a participant misread a mid-typing error as rejecting valid input).
- Clear the error early: the moment the field becomes valid, "punish late, reward early". Where the error was already shown, re-validate on input and clear at once.
- A List Apart's study found "before and while" validation caused longer times and higher error rates than other variants, which supports late-show only.

Applied to bug A2: an unchecked box and an empty name after a failed Start are errors already shown. Clearing the box's error on change (tick) and the name's error on the first valid input (a non-blank name) matches practice. Do not show a new error while the person types the name; clear it on input, and re-show only on the next Start. Related: a checkbox clears on its change event, not on blur. A name field needs a rule for "valid": non-blank, or the declared-name match. Keep the `text-error` text beside the field (visual.md 110) and update `aria-describedby`/`aria-invalid` when it clears, so screen readers hear the change.

## 3. Progress state labels in a course outline

- The mainstream labelling is three states: Not started / In progress / Complete (Coursera, LinkedIn Learning, Moodle completion states and similar all use some form of these). An unstarted item often shows no label, to keep the outline calm, and only started and finished items show a mark.
- Icon plus text beats either alone. Icons alone (a half circle, a tick) are ambiguous and fail the colour-blind and screen-reader cases; WCAG 1.4.1 says colour must not be the only cue. The project's rule matches: a result is tint plus icon plus text, "never the icon alone".
- Colour plus text: use `<c-panel-status-badge>` tones (muted for Not started, info or warning for In progress, success for Complete) with the label as text. Sand/Forest are backgrounds only, so the `-light` pair carries status text (visual.md 30).
- For bug A3, "In progress" on a started form: it needs the outline to show a state for forms at all. Check whether topics already show a state in `course_minimal_toc.html`; consistency means a form uses the same label set and component as a topic. Avoid a form-only style (principle 6). This is a product decision (the idea says so); the pattern argument for showing it is that leaving a half-done multi-page form is where a resume cue helps most.
- Do not use "Not started" for a form with a saved page 1. "Resume" or "Continue" is a button label, not a state; keep state and action separate.

## 4. Access-denied pages for logged-in users

Common practice (GOV.UK, Nielsen Norman error pages, Atlassian and GitHub patterns):

- Say plainly what happened and why: "You are signed in, but your role here cannot open the educator interface for this organisation." Distinguish "no access" from "not found", and from "not signed in". A 404 that stands in for a 403 is used on purpose to hide that a thing exists (GitHub does this for private repos). That reason does not apply here: the person already knows the educator interface exists and holds a role, so a bare 404 only confuses.
- Name who they are signed in as, so a person who has the wrong account can see it (GitHub, Google show the account).
- Offer one or two next steps: go to a place they can use (their own organisation's page, their dashboard) and, where relevant, sign in with another account or ask the people who run this site. Do not offer a link they cannot open.
- Keep the text short; no blame, no jargon (`voice.md`).
- Which link: the project's own sample is "[your dashboard]". A user whose staff record belongs to organisation B should be offered organisation B's educator interface, if their role there allows it; otherwise their dashboard. Only offer the link after checking they can open it (a 403 loop is worse than none).
- The page is the large centred `<c-icon>` size-12 plus plain text (visual.md 86), in the `c-error-page` shell. HTTP status should be 403, not 404 and not 200.
- A risk: telling a person which organisation their staff record sits in discloses cross-organisation data. They already hold that record, so naming their own organisation is fine; do not name the organisation they were trying to reach unless they have a role there (here the Mark moderator role in A makes it known to them, but check). Multi-tenant rules: see `Skill(fls-dev:multi-tenant)`.

## 5. Logo fallbacks on cards

- Common fallback chain: organisation logo, then monogram (initials) on a coloured tile, then a neutral icon. Initials are the mainstream and accepted fallback (Slack, GitHub org avatars, Google Workspace, Material avatars), so "NL" is a designed state, not a fault on its own.
- The user-visible problem is inconsistency: cards of one list mixing logos and initials looks unfinished, which matters most in a manual screenshot. The remedy is data: upload artwork for demo organisations, so the fallback shows only for an organisation with no logo.
- Fallback should be deterministic (same colour per organisation), have alt text of the organisation name (not just the initials), and use a colour pair that meets 4.5:1 (visual.md contrast table).
- The project's stored-image rule: "No image uploaded" in the panel; the fallback on a learner card is not covered by a rule. White-label rule (voice.md 145): never swap in the FreedomLS mark.
- For bug A5 check first whether the Northwind logo file is missing in seed content before touching code (the idea says this may be seed artwork).

## 6. Example rows in CSV import screens

- Common pattern (Stripe, Shopify, Mailchimp, Notion imports): a downloadable template, a short column list, and a sample row showing the exact format. The sample should look real but be obviously fake, using reserved domains (`example.com`, `example.org`, RFC 2606) so a person never emails a real address.
- A hard-coded `grace@example.com` is therefore the conventional choice, and the question is only whether it should reflect the site. Pulling a site's domain risks a real, mailable address in the example; a column-per-field key-value list with the example drawn from the demo data is safer if the example is meant to match.
- The example must match the column order and header names the parser reads, and ideally be the same source as the template download, so docs and screen cannot drift (a single constant used by both). Check that `learner_import.py` uses one source for both.
- Project rule: requirements read as a key-value list, not a sentence (voice.md 96-97). Keep the example inside that list or in a template file.
- Do not show a name for a real person.

## 7. Realistic demo data in screenshots and docs

- Common practice: seed data tells a believable story in the product's own terms: real-sounding names, plausible dates and numbers, mixed states (some complete, some in progress, one overdue on purpose), and no "Lorem ipsum", "Test", "blah", "Page 1".
- Reserve a clearly named demo organisation (here Your Brand) and keep every doc screenshot inside it, so the manual never shows a different brand.
- Dates age: a hard-coded 31 Jan 2024 deadline makes every new learner "Missed deadline". Use relative dates (now plus N days) in seeds so each render looks current and the state is chosen, not accidental.
- Seeds must be idempotent against renames: look up by a stable key (slug, a marker field), not by a title or email that the manual pipeline may change. Otherwise a second run duplicates or stops (the idea's "related faults").
- Voice: "Screenshots are of the real app" (voice.md 29) and "show, don't tell". A screenshot with placeholder text undermines the claim.
- Keep QA-only seeds separate from demo content; QA seeds may keep test-looking names if they are never used for screenshots, or be given an option flag. This is a scoping choice for the spec.
- Fictional data should avoid real people and real companies; `example.com` style domains.

## Suggested direction for the spec (not a decision)

1. Tabs (A1): scroll with an edge fade on the shared tab component, hide the scrollbar, scroll the active tab into view. Do it in the extracted panel-framework package via the xpkg route. Verify at 375px on learner and cohort pages.
2. Quiz errors (A2): clear on change/input as soon as valid; never show a new error while typing.
3. Outline (A3): decide whether forms get a state; if yes, reuse the topic state component with "In progress".
4. Access denied (A4): 403 `c-error-page` shell, icon plus plain text naming the problem, the signed-in account, and a link to the person's own organisation's educator page (when they can open it) or their dashboard.
5. Logo (A5): check seed artwork first; keep the initials fallback.
6. Import (A6): keep a reserved-domain example; take it from one source shared with the template.
7. Demo data (B7, B8): relative dates, stable lookup keys, real-sounding names in Your Brand.

## Reference URLs

- Chrome, tabbed interfaces (scroll default, edge fade, More menu): https://developer.chrome.com/docs/modern-web-guidance/guides/ui-components/tabs
- web.dev UI patterns (shadow or gradient on truncated edge): https://web.dev/learn/design/ui-patterns
- Visa tabs usage (crop third tab, over five tabs): https://design.visa.com/components/tabs/usage/
- Workday tabs (overflow menu, over 6 or 7 tabs): https://canvas.workday.com/components/containers/tabs
- Red Hat tabs guidelines (overflow buttons only when needed): https://ux.redhat.com/elements/tabs/guidelines/
- Tabler nav overflow (Priority+): https://docs.tabler.io/ui/components/nav-overflow
- ServiceNow tab set (More label width): https://horizon.servicenow.com/workspace/components/now-uxf-tab-set
- Baymard real-time validation: https://baymard.com/guidelines/718-real-time-validation-of-user-input
- Baymard inline validation research: https://baymard.com/research-articles/inline-form-validation
- Smashing Magazine live validation UX: https://smashingmagazine.com/2022/09/inline-validation-web-forms-ux/
- A List Apart inline validation study: https://alistapart.com/article/inline-validation-in-web-forms/
- Chrome, validate input after interaction: https://developer.chrome.com/docs/modern-web-guidance/guides/forms/validate-input-after-interaction.md.txt

Not sourced from a search (general practice, from memory): progress state labels, access-denied pages, logo fallbacks, CSV example rows, demo data. No URL is cited for them, treat as unverified. Not read: `.claude/skills/brand-guidelines/SKILL.md`, `Skill(fls-dev:multi-tenant)`, the panel-framework tabs skill.

status: ok
