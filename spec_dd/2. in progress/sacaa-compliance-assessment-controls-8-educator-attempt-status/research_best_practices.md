# Best practices: educator view of a learner's attempt-limit status

Topic `best_practices` for `sacaa-compliance-assessment-controls-8-educator-attempt-status`. Builds on `spec_dd/3. done/2026-12-02_07:31_sacaa-compliance-assessment-controls-2-attempt-limits/research_best_practices.md` and `research_ux_patterns.md` (server-authoritative rules, one pure function, UTC compare, `<time>` markup, "No attempts left" plain wording, `aria-describedby` on disabled controls). Those are not repeated. Settled in `answers.md`: read only, Courses-tab attempts table plus a line on the attempt review page, flag in the cohort learners table and educator learner list, flag only when no attempts are left (not for a running wait), no restart hint.

Evidence note: only the WCAG 1.4.1 point was checked against a live source in this run. The rest is established practice from general knowledge, marked "judgement" where it is not sourced.

## 1. Wording and display of counts and limits

- Show used and limit together, in words and digits: "2 of 3 attempts used, 1 left". Keep to the terms the learner pages use ("attempts left", "No attempts left") so staff and learner see the same sentence for the same state. Staff reading the learner's own wording can quote it back in support. (Judgement; consistent with the spec 2 advice to use one set of terms on every page.)
- Put the numbers in separate, scannable cells in a table (Used, Left, Status) rather than one long sentence. Use a sentence only on the attempt review page, where it is a single line.
- A per-quiz limit means the status belongs on the row for that quiz. Do not show a learner-level total across quizzes; "attempts used" has no meaning without the quiz it caps.
- Count what the rule counts. The status must show the same number `attempt_decision` uses, not a separate count of rows. If the rule counts only completed attempts (or counts an expired open attempt once it is completed), the display must match, or staff will see "2 of 3" while the learner is told "No attempts left". Render the number from the function's result, never recompute in the template.
- Wait-only quiz (`retry_wait_minutes` set, no `max_attempts`): show used count with no limit ("2 attempts used") and the wait status. Do not show "left".
- State the limit even when the learner is far from it (e.g. "1 of 3 used"), so staff see the quiz is limited at all. Quizzes with neither field set show nothing (see section 3).

## 2. Time display for "next attempt opens"

- Staff are not the learner and may be in another zone from the learner. The project rule is one format, the viewer's zone, via `<c-datetime>` / `<c-datetime>`-style components. For staff, the viewer is the educator, so show the opens-at in the educator's zone with the zone made visible. (Spec 2 research: store UTC, display local, show zone abbreviation or offset, show the date when not today.)
- Show an absolute time as the primary value: "Opens 3 Nov 2026, 14:35". An absolute time is stable when the page sits open and is what staff will quote in a note or an audit query. A relative form ("in 40 minutes") goes beside it only as a hint, and it goes stale on a static page. For a read-only staff page that is not live, prefer absolute only, or absolute with a server-rendered relative hint accepted as "as at page load". (Judgement.)
- A wait that has already elapsed must not show an opens-at in the past or "0 minutes". Show no wait status at all (the learner can start now). Compute with a single `now` passed into `attempt_decision`, so the whole table is consistent within one render.
- No countdown on the educator view. A ticking timer helps a learner act at zero; staff have no action. Skip the Alpine component and the polling that the learner pages need. That also keeps the table cheap and removes the accessible-countdown work.
- Use `<time datetime="...">` markup (already the project component) so the value is machine readable.

## 3. Unlimited attempts

- Prefer showing nothing over "Unlimited" or an infinity symbol in a table where most quizzes are unlimited: a column of "Unlimited" is noise and hides the few limited rows. Show the status cells only for attempt-limited quizzes, and a muted "No limit" (or a dash with accessible text) only if an empty cell would look like missing data. Decide one and use it everywhere. (Judgement; common in admin tables that carry optional limits.)
- An empty cell is ambiguous to a screen reader user. If a dash is used, give it visible or `sr-only` text ("No limit"), not a bare "-".
- Never show "0 left" for an unlimited quiz, and never show "left" when only a wait is set.
- Per spec 8's own definition, "attempt-limited" means `max_attempts` or `retry_wait_minutes` is set. Use that single predicate for both the table and the list flag; do not re-derive it per template.

## 4. Read-only status versus override

- Display and action are different things. Compliance practice for assessment controls is that a limit change or a grant of an extra attempt is a recorded, attributed event (who, when, why), never a silent edit. Because this spec shows no override control and adds no stored counter, it creates nothing to audit; the status is a pure read of existing attempts. State that in the spec as a feature: the view cannot alter the record.
- Read-only means no form, no button and no link styled as an action on the status. Do not render a disabled "Grant attempt" button; it implies a feature and invites requests. The settled answer also rules out a hint or link to restart. A plain "No attempts left" is the whole message.
- Staff access follows the existing educator permission model for that learner (same cohort/site scoping as the rest of the page); the status adds no new data exposure beyond attempts the staff member can already open. Check that the review-page line is behind the same access check as the attempt itself.
- Moodle, as the comparison system, treats limit changes as overrides set at quiz level (user and group overrides) rather than at the attempts view. See https://docs.moodle.org/en/Quiz_settings. That separation (view here, change elsewhere) matches the settled direction.

## 5. Flagging locked-out learners in lists

- Flag only the state staff must act on or track: no attempts left on some quiz. Not flagging a wait is right: a wait resolves itself, and flagging it would train staff to ignore the flag. (Aligns with the settled answer.)
- The flag needs a text label plus a distinct shape or icon, never colour alone. WCAG 1.4.1 (Use of Color, Level A): colour must not be the only way to convey information. Sufficient technique: add a text cue. https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html
- Practical rules for a status flag in a table row:
  - Real text in the cell ("No attempts left" or "Locked out"), not an icon with a tooltip. If an icon is used, mark it decorative (`aria-hidden`) and keep the text, or give it a text alternative.
  - Contrast: the badge text 4.5:1 against its background; the badge boundary or icon 3:1 against adjacent colours (non-text contrast, https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html).
  - Do not use `role="alert"` or a live region for flags in a static list. They are read in place in the table. A flag that appears via HTMX refresh should not announce itself either, unless the user triggered the change.
  - Screen readers read table cells in order, so put the flag in the learner's row, in a cell with a header ("Attempts" or "Status"), not as an unlabelled floating badge. Where the flag sits beside the name, make the text "Name, no attempts left" readable in order.
  - Consistent: use the same label and look as the existing at-risk badge, and name the quiz somewhere reachable (the list flag says which quiz, or links to the learner page where the table says so). A bare "locked" flag with no quiz name sends staff hunting.
- If the learner is flagged on several quizzes, show one flag with a count or the first quiz name plus "+N", rather than N badges per row. (Judgement.)
- Sort or filter: a flag staff cannot filter by has limited value on a long list, but the settled scope is a flag only. Do not build filtering (project rule: build only what is requested). Note it as a follow-up in the spec, with the TODO convention if appropriate.

## 6. Performance of per-learner status in lists

- The risk is N+1: one `attempt_decision` call per learner per quiz, each issuing queries. A cohort list of 200 learners with several limited quizzes can become hundreds of queries.
- Approach (established Django practice):
  1. Fetch the attempts for all learners in the list in one query, filtered to attempt-limited forms only, with `select_related` as needed, ordered by completion time, and group them in Python by (learner/progress, form). Use `prefetch_related(Prefetch(..., queryset=..., to_attr=...))` on the learner/`CourseProgress` queryset. Django docs: https://docs.djangoproject.com/en/stable/ref/models/querysets/#prefetch-related
  2. Load the forms' `max_attempts` and `retry_wait_minutes` once for the courses involved, not per learner.
  3. Make the rule function accept already-fetched data (a list of completed attempts, the limits, `now`) and not query internally. This is the key design constraint: spec 2's pure function `attempt_decision(progress, form, now)` must not query if it is to be used in a list. If it takes a `progress` and queries attempts itself, the list needs a thin variant or the function needs a data-in form. Check the real signature in `learner_progress/attempts.py`. The status must still come from that one rule, not a second copy.
  4. Alternative for a list that only needs the flag: a single aggregate query (`Count` of failed completed attempts per progress and form, `Subquery`/`annotate`) compared with `max_attempts`. This is faster but is a second implementation of the cap rule, which breaks "no rule added" and risks drift (for example how expired open attempts count). Prefer reusing the rule over fetched data. Use the aggregate only if profiling shows the fetch is too heavy, and then test it against the rule function for equivalence.
- Skip work where possible: first narrow to forms where `max_attempts` is set (a no-attempts-left flag is impossible otherwise, since a wait-only quiz is never "no attempts left"). A cohort with no capped quizzes then costs one cheap query.
- Pass one `now` to every call so the flag does not flicker within a render.
- Test with `django_assert_num_queries` or `CaptureQueriesContext` at two list sizes and assert the query count does not grow with the number of learners. https://pytest-django.readthedocs.io/en/latest/helpers.html#django-assert-num-queries
- Page-level: the attempts table on the Courses tab and the review line are per learner, so N+1 across the learner's own quizzes still applies; the same grouped fetch covers it.
- Panel framework: the cohort learners table and learner list may be panel-framework tables. Compute the flag in the queryset or a prefetch the panel already uses, not in a per-row column callable that queries. Check how at-risk is computed there and follow it.

## 7. Audit and compliance context (SACAA)

- Intent of the control: the regulator wants evidence that a learner cannot keep re-sitting an assessment, and that readmission follows a repeat of the course. Staff need to answer "why can't this learner start the quiz?" from the record. A read-only status, derived from the attempts already stored, answers that and is reproducible: anyone can recount from the attempt rows. That is better audit practice than a stored counter that can drift.
- Show the facts an inspector asks about: attempts used, the limit that applied, time of the last failed attempt, whether locked. Keeping the opens-at absolute and zone-explicit helps when a log entry is compared to a time. (Judgement.)
- Show the rule as it is now. If an educator later edits `max_attempts`, the status changes for old attempts too. That is correct for "can they start now", but the spec should say the view shows current rule, not the rule at the time of attempt, so staff are not misled when reading history. Consider a one-line note in the spec rather than building history.
- Do not give educators a quiet way to change the outcome. Any later override belongs in a separate spec with a reason field and an attributed log entry; this spec shows none. I did not find a SACAA-specific document stating the display requirements for an LMS, and I did not search for one in depth; the regulator context is taken from the idea and roadmap, not from a fetched SACAA source. Do not cite a regulation number for the display.
- Privacy: the flag is a statement about a named learner's assessment outcome. Show it only to staff already allowed to see that learner's progress, and keep it out of exports or emails unless asked (the cohort report is out of scope per `answers.md`).

## 8. Points for the spec writer

1. One source of numbers: the status partial reads the result of `attempt_decision`; confirm the function can run on prefetched data, or add a data-in entry point that the decision function also uses.
2. Define the unlimited and wait-only display (nothing, or one agreed muted text) and the single "attempt-limited" predicate.
3. Opens-at: absolute, educator zone, zone visible, date when not today; no countdown; show nothing once the wait has passed.
4. Flag: text label plus icon, matching the at-risk look, naming the quiz or linking to it; flag only for no attempts left; no live region.
5. Query count test that is independent of list size, for the cohort table, learner list, Courses tab and review page.
6. State read-only as a property: no controls, no hints; the view shows the current rule, not the historical one.

## Sources

- WCAG 2.2 Understanding 1.4.1 Use of Color (checked in this run via search): https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html
- WCAG 2.2 Understanding 1.4.11 Non-text Contrast (result seen in search, not read in full): https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html
- Oracle accessibility note on not colour-coding alone (from the same search): https://docs.oracle.com/cd/G10809_01/pt861pbr4/eng/pt/tacs/ProvidingAlternativestoColorCodingtoConveyMeaning-ba7fc3.html
- Moodle quiz settings (attempts allowed, overrides): https://docs.moodle.org/en/Quiz_settings
- Django `prefetch_related` / `Prefetch`: https://docs.djangoproject.com/en/stable/ref/models/querysets/#prefetch-related (cited from knowledge, not re-fetched)
- pytest-django `django_assert_num_queries`: https://pytest-django.readthedocs.io/en/latest/helpers.html#django-assert-num-queries (cited from knowledge, not re-fetched)
- Prior research: `spec_dd/3. done/2026-12-02_07:31_sacaa-compliance-assessment-controls-2-attempt-limits/research_best_practices.md`, `research_ux_patterns.md`

status: ok
