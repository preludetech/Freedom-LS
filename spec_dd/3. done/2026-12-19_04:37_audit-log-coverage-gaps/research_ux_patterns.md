# Research: UX patterns for generic record changes, system actors, exports, site-level entries and a "history starts" marker

Scope: how to show the new entries from `idea.md` and `answers.md` in the existing educator Audit log and History tabs, with no new screens. Sources are vendor docs fetched in one pass; where a page did not say, that is stated. Moodle's and GitLab's pages gave little on wording, so those rows lean on general knowledge and are flagged.

## What the UI does today (read from the repo)

- Row cells are `audit_who.html`, `audit_what.html` (label, then muted `description`), `audit_target.html` (label, "for", person chips, "+N more"). `audit_row_detail.html` is the expanded panel: Description, Reason, and Entries for a run summary. All values are escaped text and nothing is marked safe; that must stay true.
- `partials/audit_person.html` already has three actor states: live user (avatar chip), stored name with no live user (neutral `user` icon), and no label and no pk, which renders **"System"** with a `settings` icon. So a system actor already has a look; rule activity needs only a way to say which rule.
- The Who filter lists only actors of the entries the viewer can read (SKILL.md, "Audit log and History tables"). Cohort admins see only entries whose subjects include a cohort they administer.
- Run summaries already show a count and an Entries list with "and N more" (`audit_row_detail.html`).

## 1. Surveyed systems

| System | Phrasing | Field diffs | System actor | Scope | Retention marker |
|---|---|---|---|---|---|
| GitHub org audit log | `category.operation` action names, such as `repo.create` | Not on the page fetched; entries carry keys such as `action`, `actor`, `org`, `repo`, `created_at` | The page names no general system label; Copilot is filterable as an actor | Per organisation | States "The audit log contains data for the last 180 days"; the UI shows 3 months by default, older needs a `created` range |
| GitLab audit events | The page does not describe wording; it links to an event-types list | Not described | Not described | Instance, group and project levels, each with its own viewers (owners, maintainers, auditors); instance events are managed in the Admin area | Kept indefinitely; API date queries capped to a 30 day span |
| Google Workspace admin log | Event name plus actor email | Drive log results have Old value and New value columns for changed settings, which must be added as columns (confirmed for Drive events; not found for admin events) | Not addressed | Per domain | Admin log events kept 6 months |
| Slack Audit Logs API | actor, action, entity, context, with optional details | No schema for before and after values | Placeholder actors: `USLACKSECURITY` (a security agent acting for the customer) and `USLACKUSER` (an event with no actor); downloads by an eDiscovery app are attributed to the user who installed it | Events span the whole Enterprise org, with location context naming a workspace or the enterprise | Not stated |
| Moodle logs | The page says logs show who viewed or did add, update or delete, with IP | Not covered | Not covered | Course level and site level logs, with an "other" level at site level; filter by level | Not covered |
| Stripe, Linear activity feeds | Not fetched; not covered by this research | | | | |

Take-aways that hold across the pages that did answer:

- Entries are `noun.verb` style codes (GitHub, Slack action names). FLS already does this, so `record.created`, `report.exported` fit the convention.
- "Actor with no human" is handled by a named placeholder (Slack) or by showing nothing special (GitHub). Slack's two cases show the useful distinction: "the system did it for someone" (attribute to that person) versus "no actor".
- Scope is a column or a context, not a separate log: Slack's context names workspace or enterprise, Moodle filters by level, GitLab splits by level with different viewers. Site-level events appear inside the wider view for the privileged role.
- Retention is stated as a limit in the docs (GitHub 180 days, Google 6 months). None of the pages fetched shows an in-product "history starts here" row, so that marker is a pattern FLS builds itself; the nearest analogue is the stated retention window.
- Exports as events: Slack records downloads and attributes them to a person; GitHub's page was silent on whether an export is itself logged.

## 2. Recommended patterns, fitting the current UI

### 2.1 Generic record changes (`record.created` / `record.changed` / `record.deleted`)

- Keep the compact row to one sentence built from the existing columns: What = "Changed record" (the action label), Target = "Cohort: Drivers 2026" (model verbose name, then object label). Put "Django admin" in the muted `description` after the label, as the idea proposes ("in the Django admin"), so it reads like the educator-interface entries but is distinguishable.
- Do not put field values in the row. Put the changed field names in the muted description only if short (for example "changed name, start date"); otherwise show "changed 4 fields" and list them in the detail panel.
- Expanded panel (`audit_row_detail.html`): add a Changes row with one line per field, `Field name: old -> new`, using the inline `c-panel-definition-row` layout the panel already uses. Allowlisted fields show both values. Non-allowlisted fields show the name only, with a muted "value not recorded" so the viewer knows the omission is deliberate and not a bug. This answers the Google pattern (Old value / New value as detail, not in the summary line) while respecting the per-model allowlist from answers.md.
- Created and deleted entries show the object's label and, where allowlisted, the initial or final values the same way (single value, no arrow).
- Secrets never appear, not even as masked strings; "value not recorded" is the same text for every non-allowlisted field so a viewer cannot infer anything.
- Where an admin edit maps to an existing code (cohort renamed, registration deactivated, role assigned) it renders exactly as the educator-interface entry does, with "in the Django admin" as the only difference. This keeps the Who and What filters coherent: filtering What on "Registration deactivated" finds both kinds.

### 2.2 System or automated actor ("by rule X")

- Reuse the existing System chip (`settings` icon, no pk, no label). Add the rule to the What column, not the Who column: description "by rule Drivers: Road Safety", as the idea shows. This keeps Who filtering simple (one "System" bucket) while the rule name stays readable on the learner's History.
- Do not invent a per-rule pseudo-user. Slack's placeholder actors are fixed names, and a per-rule actor would multiply entries in the Who filter list.
- Keep "System" distinct from "Deleted user" (neutral person icon with the stored name). Both exist in `audit_person.html` already; rule entries must not fall into the second case, so write them with no actor label.
- If the rule is later renamed or deleted, the stored name in `description` stays as it was, which matches how the log stores actor labels today.
- For large reconciles use the run-summary pattern already in `audit_row_detail.html` (summary row, Entries list, "and N more"). The summary row's description names the rule once, and the entries beneath need not repeat it.

### 2.3 Exports and downloads (`report.created`, `report.exported`, `record.exported`)

- Same sentence form as `audit_log.exported`: Who = the person who downloaded, What = "Exported report" or "Exported records", Target = the cohort (so it appears on the cohort History and the organisation log, per the idea).
- Description carries the scope the way the export button guidance suggests (state scope, not just "export"): row count and the filters applied for admin exports, for example "42 rows, filtered by Cohort = Drivers". Filters go in the detail panel if long.
- `report.created`: Who is the person who asked, not the background task, so no System chip. A report download is a separate row each time (no collapsing of repeated downloads), as Slack attributes each file download to a person individually.
- Do not log the contents; the entry says who took a copy and of what.

### 2.4 Site-level entries shown to site admins inside an organisation's log

- Per answers.md, the entries appear in every organisation's Audit log for site admins only. Mark them with a scope badge or the target text "Site" (for example Target = "Site: Alice made site admin"), so a site admin does not read them as that organisation's own activity. Slack does the equivalent with a location context of "workspace" versus "enterprise", and Moodle with a level filter.
- Add the scope to the What filter or a small chip in the row, not a new column, so the table keeps its sorts (`created_at`, `actor_label`, `action`, `target_label`).
- Non-site admins never see these rows or their actors in the Who filter list (existing rule: Who lists only actors of entries the viewer can read). Counts, "+N more" and the export must apply the same filter so the export does not leak them.
- A site admin viewing two organisations sees the same site-level row in both. Add a one-line explanation above the table, in the same style as the existing "Showing entries about the cohorts you administer." note: "Site-wide entries are shown in every organisation's log to site admins." This avoids the reading that the change happened in this organisation.
- Entries with no organisation stay out of cohort and learner History tabs.

### 2.5 "History starts on <date>" marker

- No surveyed product showed an in-product row for this; they state a retention window in docs. FLS's case is different (an install date, not a rolling window), so the marker is FLS's own.
- Two parts, as the idea proposes:
  - Write one marker entry at install time (code such as `audit_log.started`), so the start is in the data and in exports.
  - Render a footer line at the end of the list, after the last page: "History starts on 3 March 2026. Changes before this date are not recorded." Show it only when the viewer is on the last page (or the oldest entry in the current filter is older than the next page boundary). With a When filter that ends before the start date, show the same line instead of the empty-state text, so an empty result is explained.
- The footer is not a table row, so sorting by action or actor does not move it. If the marker entry is also a row, it sorts like any other; make its Who the System chip and description "History starts here".
- Per-organisation: the date is the install date of the log, not the organisation's creation date, so one date applies to every organisation. State it in the user manual too.
- Say once, in the docs and the footer, what is not covered (logins, shell changes) with a link or sentence; this mirrors the "Not recorded" list in `docs/product/educator-interface.md`.

## 3. Where this does and does not need new UI

- No new screen. Changes are: a Changes row in `audit_row_detail.html`; a scope chip or "Site" prefix in the Target cell; a note line above the table for site admins; a footer line below the list; one string of "by rule X" in the What description.
- New filter options only for the new actions, through `AuditActionFilter`, since What lists actions the viewer can read.
- Vocabulary: new nouns and verbs must be in the domain glossary first (`tests/invariants/test_vocabulary.py`), including the marker's code.

## 4. Open points for the spec

- Whether the "Django admin" note belongs in `description` text or as a small badge (a badge adds markup and a test; text is simplest and works in the export).
- Whether the history-starts footer also appears in the CSV export (a final comment row is awkward in CSV; the marker entry itself already covers it).
- Whether the Changes row should truncate long values (long text fields) to a fixed length with an expand; not covered by any source.

## Sources

- https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-security-settings-for-your-organization/reviewing-the-audit-log-for-your-organization
- https://docs.gitlab.com/ee/user/compliance/audit_events.html
- https://docs.slack.dev/admins/audit-logs-api/
- https://knowledge.workspace.google.com/admin/reports/drive-log-events
- https://knowledge.workspace.google.com/admin/reports/data-retention-and-lag-times
- https://docs.moodle.org/en/Logs
- Earlier research for the first audit log design: `spec_dd/3. done/2026-11-08_09:13_design_educator_interface_audit_log/research_ux_patterns.md`

## Gaps

- Stripe and Linear feeds were not fetched. GitLab's and Moodle's pages did not describe wording or field diffs. Google's admin-event field list (as opposed to Drive events) was not read. Statements on those are general practice and marked as such.

status: ok · reason: complete; Stripe/Linear not surveyed, some vendor pages silent on wording
