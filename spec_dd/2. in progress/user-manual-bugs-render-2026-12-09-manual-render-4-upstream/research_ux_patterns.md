# UX patterns research: manual-render-4 bugs

Note: the official GOV.UK and USWDS pages gave 404 or no empty-cell guidance when fetched. Web items below
come from one search result set and general knowledge; the web citations are weaker than the repo rules.

## 1. Empty or null cells in data tables

- Never print the language's null ("None") to a person. Show either words ("No pass mark") or a dash.
- Decision already made (answers.md): a dash for no pass mark.
- A dash alone is announced inconsistently by screen readers (often silent or "dash"). Common
  practice: render the dash `aria-hidden="true"` beside visually-hidden text ("No pass mark"), or
  give the cell a visually hidden label. Keep one convention across all tables in the panel.
- Consistency with the detail view: the quiz attempt quick view says "No pass mark". A table cell
  has little room and repeats per row, so dash in the table plus a screen-reader "No pass mark"
  keeps the same words for assistive tech while the list stays scannable.
- Distinguish "not applicable / not set" (dash) from "zero" (0%). Never use a dash for a real zero.
- References: https://design-system.dwp.gov.uk/patterns/manage-a-session-timeout (not relevant here;
  see section 2); WCAG 1.3.1 Info and Relationships: https://www.w3.org/WAI/WCAG22/Understanding/info-and-relationships.html
  (visually hidden text for meaning conveyed visually); USWDS table guidance
  https://designsystem.digital.gov/components/table/ (no empty-cell rule found in the part read).

Repo rules found (no rule on dashes or null placeholders exists):
- `.claude/skills/brand-guidelines/voice.md` line 27 of SKILL.md routes "empty states" to voice.md; voice.md
  has "Empty state (no courses)" (~line 155) but nothing on empty table cells or dashes.
- `claude_plugins/fls-dev/skills/educator-interface/SKILL.md` line 79: "No learning time recorded yet." when empty;
  line 55 and 83: "an attempt row leaves it empty" (Attempts cell). So empty-by-design cells exist already;
  a null value that should read as something is the gap. The spec may add a one-line rule.
- `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`: grep for empty/dash/placeholder found nothing relevant.
- `.claude/skills/brand-guidelines/visual.md`: nothing on dashes.

## 2. Session-timeout / inactivity warning dialogs

- The common pattern is a modal dialog shown while time remains (Home Office: at least 2 minutes left;
  MOJ example: warning at 25 min of a 30 min session), with "stay signed in" and "sign out" actions, a
  countdown announced politely to assistive tech, then a timeout page. Based on WCAG 2.2.1 Timing Adjustable.
  - https://design.homeoffice.gov.uk/design-system/patterns/help-users-to/manage-service-timing-out
  - https://design-system.dwp.gov.uk/patterns/manage-a-session-timeout
  - https://design-patterns.service.justice.gov.uk/components/timeout-warning
  - https://service-manual.ons.gov.uk/design-system/components/timeout-modal
- The official GOV.UK Design System has no published timeout pattern (DWP notes it as a backlog item).
- Context stays visible: the page behind is dimmed by a backdrop, not rearranged. Layout must not change
  on open. The standard modal rules: focus moves into the dialog, focus trapped, page behind inert,
  focus returns on close. Native `<dialog>.showModal()` provides the backdrop and inert page; any CSS
  on the page (for example a `dialog`, `[open]`, or `:modal` selector, or a class toggled on body/sidebar)
  that restyles the outline when a dialog opens is the likely cause of bug 2. The fix is to scope the
  dialog styles to the dialog, not change the surrounding layout. (Hypothesis to check in code, not verified.)
- Non-JS fallback: DWP recommends a static banner.

## 3. Admin labels

- Show the human label a form uses, never the code key. Reuse one source of labels (the same
  choices/`verbose_name` the deadline config forms use) so the admin and forms cannot drift.
- Policy listing: one line per setting as "Label: value" (definition-list style: label, then value),
  in the same order as the form. Format values too (e.g. "Yes/No", duration), not raw enum codes.
- Group names: two groups with the same app label is a Django admin artefact (allauth's `account` app
  verbose name is "Accounts", as is FLS's `accounts`). Answers.md: rename allauth's group, e.g.
  "Email addresses". Django convention: `verbose_name` on the AppConfig; plural fixes via
  `verbose_name_plural` on the model Meta ("Site signup policies").
  - https://docs.djangoproject.com/en/stable/ref/applications/#django.apps.AppConfig.verbose_name
  - https://docs.djangoproject.com/en/stable/ref/models/options/#verbose-name-plural

## 4. Per-learner action for scoped staff: hide vs disable

- General rule: disable when the person could be permitted in other circumstances and the reason helps
  them (and show the reason); hide or leave empty when the action is never theirs or would only add noise
  per row. Disabling with no reason is the worst option.
- Repo rules:
  - `.claude/skills/brand-guidelines/voice.md` line 88: "A disabled action shows its reason beside the
    control, and the control names it with `aria-describedby`."
  - `claude_plugins/fls-dev/skills/educator-interface/SKILL.md` lines 159-162: a quiz Preview becomes a
    disabled "Needs permission" button, "the one exception to the panel framework's 'a row the viewer
    cannot act on leaves its buttons cell empty'". Line 219: "a disabled 'Needs permission' button and no
    sentence beside it".
  - Same file line 25: Give extra attempts shows in the Actions column "for a viewer who is not the
    learner" on a capped quiz in the learner's current run.
- Implication for bug 1: the default is an empty buttons cell for a row the viewer cannot act on, which
  is rule-conformant; the real defect is the permission check scope (organisation, not the learner), so
  cohort admins who pass it against the learner are wrongly excluded. Check permission against the
  learner (or their registration), so cohort-level roles pass. No UX change to hide/disable is needed;
  keep empty-cell for viewers who truly lack permission.

## Summary of spec-relevant points
1. Pass mark: dash plus visually hidden "No pass mark".
2. Timeout dialog: modal over an unchanged layout; scope any dialog CSS.
3. Admin: reuse form labels; "Label: value" lines; rename allauth group; fix plural.
4. Extra attempts: fix permission scope; keep the existing empty-cell convention for unpermitted viewers.

status: ok
