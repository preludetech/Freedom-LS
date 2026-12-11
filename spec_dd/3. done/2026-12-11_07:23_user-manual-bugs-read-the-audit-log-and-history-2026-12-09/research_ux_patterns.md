# Research: UX patterns for a Target cell that names a learner and their object

Scope: the organisation Audit log Target cell (and phone card, and CSV Target column) for an entry
whose subject is a learner but whose Target is an object ("Capped quiz, extra attempts").
Answers already fixed (answers.md): render from the entry's existing `subjects`; show the learner as a
person chip linked to their page next to the object label; same text in the CSV; cover every such entry
under one rule.

## What the code does today

- `audit_target.html`: if `object.target_is_person`, include `audit_person.html` (avatar chip); else plain
  `{{ object.target_label }}`. No subject is read, so a quiz target shows the quiz name alone
  (screenshots -28, -30: "Capped quiz, extra attempts"; "QA Mark Moderation Quiz M, attempt 1").
- `audit_person.html` already handles three states: live user (pk, picture), deleted user (label, no pk:
  neutral circle plus stored name), and system. It takes `avatar_hidden` to drop the circle.
  This is the reuse point: the learner chip is the same partial.
- `audit_log_card_targeted.html`: on a phone, Target is a `c-panel-definition-row label="Target"` wrapping
  the same cell template, so one cell template change fixes table and card.
- CSV: `ExportColumn("Target", "target_label")` reads the stored label only; it needs its own callable.
- Screenshots: Who cell is avatar plus name on one line (truncated with an ellipsis, "demodev@email.c...");
  the Target column is plain text that wraps to two lines at table width (screenshot -30). So wrapping is
  already tolerated in Target; a two-part cell must wrap cleanly rather than truncate.
- `_attach_people` batches lookups per model type to avoid N+1; subject lookup should do the same.

## External patterns

- GitHub audit log records the actor and, separately, "the user affected by the action", plus event-specific
  object fields (`repo`, `user`); the UI shows them as separate fields, not one phrase.
  https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-security-settings-for-your-organization/audit-log-events-for-your-organization
  and https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/security-log-events
- Google Workspace Admin log events: separate fields for the acting admin and the "Affected user" (email),
  with a per-event contextual description; the admin can choose columns ("Manage columns").
  https://support.google.com/a/answer/4579579
- Linear issue history: one-line sentences with a small avatar for the actor and the object/value inline;
  consecutive similar events are grouped to cut clutter; detail (previous value) moves to a tooltip.
  https://linear.app/changelog/2025-04-03-collapsed-issue-history (search result summary; the avatar
  detail is general knowledge of the product, not verified from docs)
- Stripe Dashboard events and logs: show the object as a link with its customer beside it; not verified
  by fetching in this run, so treat it as a recollection, not a citation.
- Common finding: products that need both give each a separate labelled field in the detail and keep the
  list row to a single concise line, with the person linked. Nobody fuses them into one prose string in
  the list; CSV exports split them into separate columns.

## Questions answered

### Ordering: person then object, or object "for" person

Options:
1. Person first: `[chip] Ada Lovelace  Capped quiz, extra attempts`.
2. Object first, with "for": `Capped quiz, extra attempts for [chip] Ada Lovelace`.
3. Two lines: object on the first, chip on the second.

Reasoning: the Who column already leads with a person chip, so a second chip in the same row at the start
of Target competes with it and can read as a second actor. The answers say "next to the object label". The
object label is the entry's identity (and sortable via `sort_field="target_label"`), so lead with it and
keep the learner as a qualifier. Learner-as-person-first mirrors the existing person-target rows (target
is the learner) and so is the most consistent visual rule: "the person is the thing the entry is about".
Recommendation: object label first, then the learner chip, joined by a muted "for" connective. The "for"
removes the second-actor ambiguity that bare adjacency causes. When the target already is a person, no
change.

### Separators

A bare gap or a middot is ambiguous (a quiz name can contain commas, as in "Capped quiz, extra attempts",
so a comma separator would be misread). Avoid commas, colons and parentheses in the cell. A short muted word
("for") is unambiguous and reads aloud correctly for screen readers. Keep the avatar so the chip stays
recognisable; use `avatar_hidden` only where the row already shows that person (History tab of that
learner: the subject is the page's own learner, so the chip is redundant there and should be suppressed or
the learner omitted; the spec should decide).

### Wrapping at narrow widths

Table: Target cell is already wrapping text. Make the cell `flex flex-wrap gap-x-1`: label and
"for + chip" are two inline items; the chip is `whitespace-nowrap` so an avatar never separates from its
name, and wrapping happens between the object label and "for [chip]". Do not truncate the object label
(it is the identifying text). Truncate only the learner name with an ellipsis and a `title` if a long
name exceeds the column (as the Who cell does).

Phone card: the Target row is a definition row (label "Target", value the cell). Value wraps to two lines:
label, then "for [chip]" below. No separate "Learner" row needed; one cell template serves both.

### Many subjects

An entry's `subjects` may hold several keys (learner, cohort, course, etc.), and not all are learners.
Rules to decide:
- Only person subjects (learner) render as chips; cohorts and courses already have their own History
  pages but are not the "whose" the reader needs; do not render them in this cell.
- Normally one learner. For several, show the first chip then "+N more", where "+N more" is plain text
  (or a `title`/popover listing names), since the full list is in the row detail. Keep a hard cap of 1
  chip: cell height stays constant and rows scan. Put the complete list in the expandable row detail
  (`audit_row_detail.html`), where there is room.
- Order subjects deterministically (stored order) so the shown chip is stable.
- Linear's approach of collapsing repeated/similar items applies: summarise in the row, expand for detail.

### Deleted or no-longer-visible subject

`audit_person.html` already distinguishes: live pk gives avatar chip; no pk but a stored name gives neutral
circle plus the name; neither gives "System". For subjects:
- Deleted learner: the subject key is stored on the entry but the row is gone, so the name must come from
  somewhere. Decide the source (e.g. the entry's description or a stored subject label); if none exists,
  show a neutral chip labelled "Deleted learner", unlinked. Never link to a dead page and never show the
  raw key/pk.
- Not visible (other site/organisation, or inactive): keep the chip with avatar, unlinked if the viewer
  cannot open the page (consistent with the `_attach_people` note: no `is_active` filter, so inactive users
  keep their avatar). Do not leak names across organisations; scope the lookup to the viewer's
  organisation, and treat out-of-scope as "no longer visible".
- Do not drop the "for" fragment silently: a reader should see that a learner existed.

### CSV plain-text equivalent

CSV is read by a person scanning or filtering and by spreadsheets. Options:
- `Ada Lovelace: Capped quiz, extra attempts` (name first): the colon separates cleanly even when the
  object label contains commas; sorts by learner in a spreadsheet.
- `Capped quiz, extra attempts (Ada Lovelace)`: parentheses; reads like the object with an aside, but with
  a comma-bearing label the learner is easy to misparse and it mirrors the on-screen order only loosely.
- `Capped quiz, extra attempts for Ada Lovelace`: identical to the table, per answers.md "the same text".
Recommendation: `<label> for <name>` so CSV matches the table word for word. Multiple learners: `for Ada
Lovelace and 2 more`; or all names joined by "; " in the CSV (there is no room limit in a file, so prefer
the full list over "+N more"; flag this as a small deliberate difference, or keep identical if the
requirement "same text" is strict). Deleted subject: `for a deleted learner`. Keep the existing separate
"Description" and "Reason" columns; consider (optional, not required) a dedicated "Learner" column, which
is how GitHub and Google keep the affected user separate, but answers.md asks only for the Target text.
Guard against CSV formula injection: names beginning with `=`, `+`, `-`, `@` are already an export concern;
check the exporter's escaping covers the new text.

## Rules from the project skills

- panel-framework / educator-interface: cells are templates under `data-table-cells/`, shared partials
  under `partials/`; no label may wrap out of its control (educator-interface skill, line 220), so keep the
  chip nowrap. Person chips use `c-panel-avatar-chip`, which already colours by user id so a person is the
  same colour across tables.
- Reuse `audit_person.html`; do not build a second chip. One rule in one cell template feeds table, card,
  History tab and (via a shared helper) the CSV, avoiding duplicated logic.
- Link the chip to the learner's page; confirm what `c-panel-avatar-chip` offers for a link and which URL
  the educator interface uses for a learner (the brand-guidelines skill was not located under
  claude_plugins/fls-dev/skills in this run; confirm colours and spacing from the existing chip rather than
  new classes).
- Accessibility: the link text is the learner name (not just the avatar); "for" is real text.

## Recommended presentation

Table cell (Target column):

    Capped quiz, extra attempts  for  (A) Ada Lovelace

- Object label first, then a muted "for", then the existing person chip (avatar plus name), linked to the
  learner's page. Cell is a wrapping flex row; the "for + chip" group stays together (nowrap) and drops to
  its own line when narrow. The object label is never truncated.
- Phone card: same cell inside the Target definition row; two lines when needed. No new row.
- Several learners: first chip then "+N more" (plain text, full list in row detail).
- Deleted/unavailable learner: neutral circle with stored name if known, else "Deleted learner"; unlinked.
  Out-of-organisation subjects treated the same, never leaking names.
- Target that is already a person: unchanged (no "for").
- On a History tab of that same learner: omit the "for" chip (the page already names them), via the same
  cell with the avatar/subject hidden, so the learner is not repeated on every row.
- CSV Target: `Capped quiz, extra attempts for Ada Lovelace`, from one shared helper used by the cell
  context and the export callable so text and table cannot drift; load subjects in one batched query per
  page as `_attach_people` does.

Open choices for the spec: the name source for a deleted learner; whether the History tab hides the chip;
"+N more" versus full list in the CSV.

status: ok
