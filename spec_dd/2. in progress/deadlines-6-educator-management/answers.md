# Answers: deadlines-6-educator-management

Asked by `/sdd:start` before the spec was written.

- Q: Must staff give a reason when they extend a deadline or pause a learner's course? → A: No, the reason is optional (asked up front)
- Q: How many new permissions should there be for managing deadlines? → A: Two: one to view deadlines and one to change them, which covers setting, extending, pausing and resuming (asked up front)
- Q: Can staff revoke an extension they have granted, in this spec? → A: Yes: a per-learner "revoke extension" action, written to the audit log and announced to the learner like the others (asked up front)
- Q: Should a bulk extension write the bulk-run summary audit entry? → A: No, not in this spec: per-learner entries only, with the summary coming from `bulk-run-audit-summary` (asked at the end of the spec review)
- Q: How should "Extend for cohort" on the cohort's Courses tab work? → A: A row action with its own run-status view (asked at the end of the spec review)
- Q: Should revoking an extension fire a `deadline.revoked` webhook? → A: Yes, shaped like `deadline.extended` (asked at the end of the spec review)
