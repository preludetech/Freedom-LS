# Answers: cohort-admin-permission-query-cost

Asked by `/sdd:start` before the spec was written.

- Q: Should the queryset twins in `queries.py` (`cohorts_visible_to` and its siblings) also read the once-per-request site and organisation grants? → A: No, only `can()` reads them; the list queries are unchanged (asked at the end of `/sdd:spec_from_idea`)
- Q: Should the cohort level also be loaded once per request? → A: No, only site and organisation grants (asked at the end of `/sdd:spec_from_idea`)
- Q: Should the learner History export's target be at most 5 reads of each grant query (one load for `can()` plus the queryset twins' 4), or exactly 1? → A: At most 5: only `can()` reads the cached grants, and the list queries stay as they are (asked at the end of `/sdd:plan_from_spec`)
