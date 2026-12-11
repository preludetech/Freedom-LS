# Research: best practices for audit log entries about a person's object

Sources: OWASP Logging Cheat Sheet and GitHub org audit log docs (both fetched); NIST SP 800-92, Google Workspace, Okta and Stripe from general knowledge, not re-fetched this session. Treat those as unverified.

## Findings

1. **Model who, what, target and affected party separately.** OWASP asks for when, where, who and what on every event. GitHub gives each entry an `actor` and a separate `user`, defined as "the user affected by the action". Okta's System Log has `actor` and a `target[]` array in which each target has a type, id and display name. Google Workspace admin and Drive logs likewise carry actor and affected-user fields. The common pattern is an actor, a target object, and the affected person as its own field. The person is not folded into the object's label. FLS already stores `subjects`, which fits this pattern.
2. **Show the affected person next to the object in tables.** GitHub and Okta both show the affected user in the row. An audit reader's question is "whose data changed?". A compact form works best: the object label, then the person, for example "Capped quiz, extra attempts" followed by "for Jane Doe". Keep the column to one line when it can be. Make the person a link or chip so it is scannable.
3. **Immutability and display-time resolution.**
   - Record integrity is the core audit-log property. OWASP says to build in tamper detection and to restrict and monitor access.
   - Stored ids are immutable references. Names are mutable attributes.
   - Vendors differ. Okta stores a display-name snapshot in the event. GitHub resolves the user at read time.
   - Resolving at display time from stored subject references does not alter the record. It fixes old entries and shows the current name.
   - The cost is that a rename changes what a historical row says, and a deleted person leaves a dangling reference.
   - Common mitigation: resolve at display time, and fall back to a stored snapshot (such as `target_label` or a stored email) or to a neutral placeholder such as "Deleted user (id 123)" when the reference is gone. Never fail the row.
4. **Privacy and minimisation.**
   - OWASP says names, emails and phone numbers may be logged but need special handling. It says to use de-identification where identity is not required.
   - Here the audit log is an admin-only record, and the subject's identity is the purpose of the entry. Naming them is justified.
   - The CSV export raises the exposure, because the file leaves the access-controlled UI. Put in it only what the table shows. Add no extra personal fields such as email unless needed.
   - Restrict export to the same roles as the view.
   - Note the retention and erasure interaction. If a person is erased, display-time resolution makes their name disappear from the log and the export automatically. A stored snapshot would not, so it would need scrubbing. This favours the chosen direction.
5. **Export parity.** GitHub's export uses the same `actor` and `user` fields as the UI. Plain text that is identical to the table keeps the two from drifting. Build one shared function that returns the Target text, and have the table and CSV both call it. In the table, add the chip around that text. Do not format twice.
6. **Readability details.**
   - Order the cell as object first, person second.
   - Use a consistent connector word ("for", "of").
   - Cope with several subjects: show the first few, then "+N more".
   - Avoid ambiguity when two people share a name (the chip link or an email tooltip helps).
   - Make entries whose target is already a person show it once, not twice.
   - Avoid N+1 queries: prefetch or bulk-load subjects for the page of rows and for the export.

## Decisions this spec must make

- **Single rule.** When the Target is not itself a person, append the subjects who are people. Skip the person when the Target already is that person.
- **Missing or deleted subject.** Choose a placeholder, or a fallback to a stored label. Decide whether the chip is unlinked then.
- **Multiple subjects.** Cap the count and set the overflow text.
- **CSV text.** Use the same string as the table, with no HTML and no link. Confirm no extra fields, and that export permission matches view permission.
- **Single formatter.** One function used by both table and CSV.
- **Renames.** Accept that the current name shows, which matches the "don't write into `target_label`" answer. Record this in the spec.
- **Query cost.** Bulk-resolve subjects (select_related or prefetch) for both the page and the export.
- **Tests.** Cover each of the three named kinds, plus one case each of: a deleted subject, several subjects, and a Target that is already a person.

## References

- https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-security-settings-for-your-organization/reviewing-the-audit-log-for-your-organization
- https://csrc.nist.gov/pubs/sp/800/92/final (NIST SP 800-92, not fetched)
- https://developer.okta.com/docs/reference/api/system-log/ (Okta System Log actor and target, not fetched)

status: ok
