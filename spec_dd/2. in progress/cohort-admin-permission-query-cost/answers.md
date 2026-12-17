# Answers: cohort-admin-permission-query-cost

Asked by `/sdd:start` before the spec was written.

- Q: Should the queryset twins in `queries.py` (`cohorts_visible_to` and its siblings) also read the once-per-request site and organisation grants? → A: No, only `can()` reads them; the list queries are unchanged (asked at the end of `/sdd:spec_from_idea`)
- Q: Should the cohort level also be loaded once per request? → A: No, only site and organisation grants (asked at the end of `/sdd:spec_from_idea`)
