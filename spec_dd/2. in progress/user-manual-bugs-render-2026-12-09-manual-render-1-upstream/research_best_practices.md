# Research: established best practices

Scope: three bugs in `idea.md`. Web-sourced; gaps are stated where searches found no source.

## 1. Table column truncation with spare width

Findings
- Wrap is the default for table cells. Truncate only when the text is secondary, or when there is a way to reveal the full value. Element (EUI), Primer and Morningstar all say this. Morningstar and Primer give the reason: wrapped text needs no hover, and touch screens cannot hover.
- Never truncate or wrap short key values, numbers or IDs (EUI). SAP gives the same advice for numeric values.
- A learner's name and email are the primary identifier of the row. Truncating them is the wrong default. If a cut is unavoidable, PatternFly says to choose the side to cut by which part of the string best tells items apart. For an email that is the local part, not the domain.
- CSS mechanics (MDN, Chrome docs):
  - `text-overflow: ellipsis` needs `overflow: hidden`, `white-space: nowrap` and a bounded width.
  - Under `table-layout: auto`, cells grow to fit their text, so nothing truncates. Truncation in a table cell therefore comes from `table-layout: fixed` or an explicit `max-width`/width on the cell.
  - Truncation appearing with spare width in the row suggests a cell `max-w-*`/`truncate` class, or a fixed or percentage column width, that is narrower than the available space. This is an inference from the sources, not something they state about this bug.
- Recommended pattern:
  - Keep the identity columns on auto layout, with `min-width` and no `max-width` below the content width.
  - Let the name and email wrap (`break-words`/`overflow-wrap:anywhere` for long emails).
  - If a cap is needed, set it generously, put the full value in `title`, and use a non-hover reveal as well.
  - Let the table scroll horizontally (`overflow-x-auto`) at narrow widths. Do not shrink identity columns.
- No source found on `min-width` behaviour in auto layout specifically. Verify in the browser at 1024 and 1280px.

## 2. Learner progress states

Findings
- SCORM 2004 keeps completion and success apart. `cmi.completion_status` takes completed, incomplete, not attempted or unknown. `cmi.success_status` takes passed, failed or unknown. A failed result does not mean "not attempted" (SCORM.com "Separating failed from complete"). SCORM 1.2 had one combined `lesson_status` (passed, completed, failed, incomplete, browsed, not attempted).
- In SCORM, "not attempted" means the learner never launched the content. Once launched, the status is incomplete or better.
- cmi5 uses xAPI verbs: Launched, Initialized, Completed, Passed, Failed, Abandoned, Terminated, Satisfied, Waived. Launch and Initialized record that an attempt began, separately from Completed, Passed and Failed. A Failed result is not a Completed one. Failed can follow Failed, but not follow Passed for the same activity in a registration.
- Common LMS convention (inference from the standards above):
  - Not started means no activity of any kind: no launch, no attempt, no completed item.
  - In progress means any activity short of the completion criterion. A failed attempt counts.
  - Completed means the completion criterion is met.
  - Pass/fail is a separate, orthogonal result.
- For the Dashboard: derive the status from "any recorded activity" (completion above 0%, or any quiz attempt, or any started item), not from the completion percentage alone. A learner who has used up all their attempts is still in progress. The "Failed most recent quiz" and "No attempts left" flags remain valid as separate signals. The product decision in `idea.md` is supported by SCORM and cmi5 semantics: an attempt counts as started.
- Avoid contradictory chips. "Not started" next to "Failed most recent quiz" is a logical contradiction.

## 3. Scoped access to audit logs for delegated admins

Findings
- OWASP Logging Cheat Sheet and Developer Guide: restrict log access to authorised individuals. Administrative actions are themselves audit events. Keep audit trails separate from security logs.
- OWASP ASVS V7 and the A09 Top 10 entry: log access-control decisions and keep the trail tamper-resistant. These do not say how to scope reads. No source found here on tenant or delegated-admin scoping.
- General principles (not found in the searches; from standard least-privilege and row-level authorisation practice):
  - Grant read access by scope. The scope here is a cohort or learner the admin already manages, not the whole organisation.
  - Filter at the query (row level), not by hiding a tab. The same scoped queryset should back the tab's `has_permission`, the view and any export. Otherwise there is an IDOR-style leak.
  - Do not return rows that touch an out-of-scope object. An entry that moves a learner between cohorts mentions two cohorts. Show the out-of-scope side as redacted, or show only entries whose subject is in scope.
  - Return 404, not 403, for out-of-scope objects, so existence is not leaked.
  - Keep the two views consistent. Here the cohort History already shows Sipho's move with its reason to Naledi. Denying the learner History hides nothing she cannot already read, which argues for allowing it. Cap it at entries whose subject is that learner and whose cohort is in her scope.
- Decision options:
  - (a) Allow cohort admins the History of learners in their own cohorts, filtered to in-scope entries. This is consistent with the cohort History and with least privilege.
  - (b) Keep it organisation-wide only. Then the flow map stays with Riaan, which it now does.

## References

- Element UI (EUI) table layout guidelines: https://eui.elastic.co/docs/components/tables/layout-guidelines/
- Primer data table guidelines: https://primer.style/product/components/data-table/guidelines
- Morningstar responsive data tables: https://designsystem.morningstar.com/legacy/v/2.34.0/ux-patterns/responsive-data-tables.html
- SAP Fiori wrapping and truncating text: https://www.sap.com/design-system/fiori-design-web/v1-151/foundations/writing-and-wording/ux-writing/wrapping-and-truncating-text
- PatternFly truncation: https://patternfly.org/2023.02/ux-writing/truncation
- Oracle table display manipulation: https://www.oracle.com/webfolder/ux/middleware/richclient/guidelines5/tblManipulation.html
- MDN table-layout: https://developer.mozilla.org/en/docs/Web/CSS/table-layout
- Chrome single-line text overflow: https://developer.chrome.com/docs/modern-web-guidance/guides/ui-atoms/single-line-overflow
- SCORM.com run-time reference: https://scorm.com/scorm-explained/technical-scorm/run-time/run-time-reference/
- SCORM.com, separating failed from complete: https://support.scorm.com/hc/en-us/articles/206166706-Separating-failed-from-complete
- ADL, cmi5 and the xAPI SCORM profile: https://adlnet.gov/news/2016/01/08/cmi5-and-the-xapi-scorm-profile
- cmi5 spec (AICC): https://github.com/AICC/CMI-5_Spec_Current/blob/818b03a4bf3d217df168796d35f06c2ba83b1b10/cmi5_spec.md
- cmi5 conformance requirements draft: https://github.com/AICC/CMI-5_Spec_Current/wiki/%28Indexed%29-cmi5-Conformance-Testing-Requirements-Draft
- cmi5 Failed-but-Completed scenario: https://aicc.github.io/CMI-5_Spec_Current/samples/scenarios/05-completed_or_passed-failed_completed
- OWASP Logging Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- OWASP Developer Guide, logging and monitoring: https://devguide.owasp.org/04-design/02-web-app-checklist/09-logging-monitoring
- OWASP Top 10 2025 A09: https://owasp.org/Top10/2025/A09_2025-Security_Logging_and_Alerting_Failures/

status: ok
