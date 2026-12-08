# Research: codebase (spec 5, answered-version review)

Paths are relative to the worktree root. Line numbers are as of this branch.

## Summary

Most of the work is already built by spec 3. The paper panel already reads the pinned version through `sitting_path()`, so each served question reaching the template is a version-backed copy carrying `pinned_version`. What is missing is only a per-question status badge plus saved date and commit, and one query for the latest version numbers. No model, migration, permission or audit change is needed.

## 1. How the paper panel works today

- `QuizAttemptPaperPanel` (`freedom_ls/educator_interface/panels/learner/quiz_attempt.py:480-522`) is a `LazyBodyPanel`. `get_loaded_context` (503-522) calls `question_detail_withheld_note` (`panels/common/question_detail.py:24-38`) first. If it returns a note, the context is only `{"question_detail_note": note}` and the template shows that `<p>` (region template line 10-11). Otherwise it calls `record_question_view` once (509-519) and then `quiz_attempt_paper_context`.
- `can_view_course_questions` is at `freedom_ls/learner_management/capabilities.py:222`. `record_question_view` is at `capabilities.py:232-254`. Both are already wired; this spec calls neither.
- `quiz_attempt_paper_context` (`quiz_attempt.py:425-468`) returns `paper_pages`, `sitting_path`, `question_positions`, `existing_answers`, `question_marks`, `options_added_since`, `predates_served_order` (466: `sitting.served_paper is None`) and more. It calls `sitting_marks` (404-422), which calls `sitting_path(sitting, answers)`.
- `sitting_path` (`freedom_ls/form_engine/conditions.py:464-481`) returns `served_path` when `served_paper` is not None. `served_path` (365-429) loads all pinned versions in one query (377-383, `FormQuestionVersion.unfiltered.in_bulk(version_ids.values())`) and swaps in `versions[id].as_question(child)` (385-394) for each question with a `versions` entry. A served question with no `versions` entry stays the live row (`pinned_version is None`).
- `FormQuestionVersion.as_question` (`freedom_ls/form_engine/models.py:664-691`) is a `copy.copy` of the live question. It keeps every non-versioned field, so `retired_at` and `is_retired` come from the live row (`content_base/models.py:64-78`). It sets `question.pinned_version = self` (678).
- Retired questions are still in `live_by_id`. The `RetirableManager` filters nothing (`content_base/models.py:22-29`), and `page.children()` reads `questions.all()` (`form_engine/models.py:253-264`). A retired question served in an old paper therefore still reaches the template with `is_retired == True`.
- The "predates served order" callout is `quiz_attempt_paper_region.html:23-25`. Its text says "Question and option wording and the answer key are the quiz's current ones." That stays true only for a paper with no `served_paper`. Answers.md says to keep the callout.

## 2. Per served question: facts and query cost

For each `question` in `path.questions()` (`conditions.py:132-134`):

| Fact | Source | Extra queries |
| --- | --- | --- |
| Answered version number | `question.pinned_version.number` (`models.py:606`) | 0 (loaded by `served_path` line 378-383) |
| Saved at | `question.pinned_version.saved_at` (`models.py:615`) | 0 |
| Source commit | `question.pinned_version.source_commit` (`models.py:616`, may be blank; blank for a `content_save` with no commit, and for backfilled rows where `from_migration=True`, `models.py:617`) | 0 |
| Retired | `question.is_retired` (copied from live row) | 0 |
| Latest version number | `latest_versions(question_ids)` (`models.py:751-759`), one query using `DISTINCT ON (question_id) ORDER BY question_id, -number`, returns `dict[UUID, FormQuestionVersion]` | 1 for the whole paper |

Totals: +1 query for the whole paper, constant in question count. `latest_versions` is already used by `answer_versions` (`models.py:787`). Its signature takes ids, so call it with `path.question_ids` or `[q.id for q in path.questions()]`.

Status rule from the idea, expressed on these:
- `pinned_version is None` -> "Version not recorded" (answers.md Q3), whether or not retired is also true; a retired one also shows retired (answers.md: "A retired question still shows as retired").
- `is_retired` -> Retired, "Version N · Retired".
- `pinned_version.number < latest.number` -> Superseded, "Version N · Superseded (latest is M)".
- Else Current.

Edge cases to settle in the spec:
- A question with a `versions` entry but where the latest has no row cannot happen (versions are never deleted outside dev commands, `models.py:791`). A question with no versions at all gets no `latest_versions` entry; treat as "not recorded".
- `latest_versions` uses `FormQuestionVersion.unfiltered` (site-unfiltered), consistent with `served_path`.
- A retired question's latest may be greater than the answered number; retired wins by the idea's rule.
- A question moved to another page is shown under its served page (`served_path` docstring, 365-373); no conflict.

Where to compute: add a helper next to `_mark` in `quiz_attempt.py` (e.g. `question_version_status(...)` returning a small frozen dataclass with `number`, `saved_at`, `source_commit`, `badge`, `latest_number`). Then add a `version_statuses: dict[UUID, ...]` key to `quiz_attempt_paper_context` beside `question_marks` (450). The template already looks up per-question dicts with the `get_dict_item` filter (`partials/quiz_attempt_verdict.html:8`), so the same pattern applies.

Hot path: `sitting_marks` is also used by `QuizAttemptQuestionQuickView._resolve` (`quiz_attempt.py:628-640`). Put the new `latest_versions` query in `quiz_attempt_paper_context`, not in `sitting_marks`, so the question quick view pays nothing.

## 3. Where the badge renders

- Region template `quiz_attempt_paper_region.html:31-37`: each question is a `<div id="question-{{ question.id }}" class="flex flex-col gap-6">` that includes `form_engine/answers/question.html` and then `educator_interface/partials/quiz_attempt_verdict.html`. A new partial `educator_interface/partials/quiz_attempt_version.html`, included between those two (or after the verdict), is the natural place. Keep it inside the `{% else %}` branch (line 12) so the reduced view stays free of any version detail, as the idea requires.
- `form_engine/answers/question.html` (shared with the learner and admin surfaces; header lines 12-21) shows position, text and a muted monospace question id. Do not edit it for this; it is shared. The question id already shows there (`data-testid="question-id"`, line 18-19), so a version line next to the verdict reads well.
- The verdict partial (`partials/quiz_attempt_verdict.html:9-32`) is a `flex flex-wrap items-center gap-x-4 gap-y-1 text-sm` row with `data-testid="question-verdict"`; a sibling row with `data-testid="question-version"` in the same style fits.

## 4. Badge components to reuse

- `StatusBadge(tone, label)` from `panel_framework.views`, rendered by `<c-panel-status-badge :badge="badge" />` or `<c-panel-status-badge tone="info" label="Primary" />`. Evidence: `quiz_attempt.py:213` (`MODERATED_BADGE = StatusBadge("info", "Moderated")`), verdict partial line 22, `educator_interface/templates/educator_interface/data-table-cells/course_title.html:10`, `accounts/templates/accounts/panels/email_addresses.html:14-18`.
- Tones seen in the code: `info`, `success`, `warning`, `muted` (`panels/common/badges.py:21-53`; `course_applications/partials/application_state_badge.html:7-13`).
- `retired_badge(retired_at)` (`panels/common/badges.py:36-40`) already returns `StatusBadge("muted", "Retired")` for a retired row and `None` otherwise. Reuse it for the Retired label so the colour matches the course title cells (`data-testid="retired-badge"`, `course_title.html:10`). The "Version N · Retired" label from answers.md differs from the bare "Retired" text, so either build a new `StatusBadge("muted", f"Version {n} · Retired")` or show the plain `retired_badge` beside a "Version N" text. Decide in the spec.
- Suggested tones (not in code, a choice for the spec): Current `success`, Superseded `warning`, Retired `muted`, Version not recorded `muted`.
- Callouts: `<c-panel-callout tone="info|warning">` (region template 15-24) for notes.
- I did not find the panel_framework package files (the `.venv` path lookups and shell were unavailable to me), so the badge's own template and exact tone list are unconfirmed; the usages above are the evidence.

## 5. Existing tests covering the paper panel

File `freedom_ls/educator_interface/tests/panels/learner/test_quiz_attempt.py`:
- Version-backed paper: `test_the_paper_shows_the_wording_of_the_version_the_sitting_was_served` (1554), `test_the_paper_marks_the_answer_on_the_version_the_sitting_was_served` (1569), `test_a_sitting_on_a_revised_question_lists_no_option_added_since` (1583, calls `quiz_attempt_paper_context` directly). Fixtures `versioned_quiz`, `revise_to_version_two`, `_sitting_answered_on_version_one` (1540) are reusable for status tests (version 1 answered, revised to 2 gives "Superseded").
- Predates callout: `test_a_sitting_without_a_served_paper_says_it_predates_the_record` (956), `..._says_its_wording_is_the_current_one` (981).
- Gate and audit: `..._first_render_holds_the_skeleton_and_no_question_text_for_a_holder` (1403), `test_a_holders_htmx_load_shows_the_paper_and_logs_one_view` (1420), `test_a_non_holder_sees_the_hidden_note_and_nothing_is_logged` (1471), `test_a_plain_get_by_a_holder_shows_the_javascript_note_and_logs_nothing` (1488), `test_a_superuser_sees_the_paper_and_it_is_logged` (1504), `test_the_header_stats_and_summary_are_the_same_for_a_holder_and_a_non_holder` (1520).
- Query bound: `test_a_thirty_question_paper_costs_no_more_queries_than_a_three_question_one` (1309) compares a 3-question paper's query count with a larger one's. It will pass with one `latest_versions` query. `test_the_page_stays_under_its_query_bound` (598) is for the page, not the region.
- Order/verdict/moderation: 915, 1029, 1058, 1084, 1170-1251, and the moderation block 1682-2037 (including question quick view tests).
- Helpers in the same file: `_paper_text`, `_paper_region`, `_holder_client`, `_paper_sitting`, `_answer`, `served_paper_of`.

## 6. Quick view for an attempt

`QuizAttemptQuickView` (`quiz_attempt.py:569-595`, template `educator_interface/quick_views/quiz_attempt.html`) shows only the result (sitting, `quiz_attempt_result`, moderated badge). It has no question detail and no gate. The per-question quick view `QuizAttemptQuestionQuickView` (614-678, template `quiz_attempt_question.html`) is gated with `question_detail_withheld_note` (622-626, 648-651) and shows marks and moderation history for one question. The idea's open item ("is the quick-view row gated") is moot for the attempt quick view: it has no per-question rows today. A version line in the question quick view is optional and not requested; the idea scopes this to the Paper panel.

## 7. Conflicts, mismatches and corrections to the idea

1. **Spec 4 has shipped, not "if it adds one".** The idea says "the quick-view row, if `sacaa-compliance-4-attempt-review` adds one". The attempt quick view exists (above) and shows only result data. Nothing to gate.
2. **Wording rule already replaced.** The idea says this spec replaces the "current wording" rule. Spec 3 already removed the paper's note for versioned papers and the existing tests assert version-1 wording (1554-1581). The "predates" callout now covers only a sitting with no `served_paper`. Its text still says "wording and the answer key are the quiz's current ones", which is accurate there.
3. **Two kinds of "no version".** (a) `served_paper is None` (callout line 23), and (b) `served_paper` present but no `versions` entry for a question (`conditions.py:385-394` falls back to the live row; spec 3 says the backfill adds `versions` to every non-null paper, skipping questions with no version). Answers.md Q3 describes (a). The "Version not recorded" badge should key on `question.pinned_version is None`, which covers both, and not on `predates_served_order`. For a frozen or full path (`conditions.py:441-461`, `asked` recorded or completed with no paper) every question is the live row.
4. **"Retired" and the pinned version can both apply.** The idea's "Retired whatever version answered" and answers.md's "Version not recorded ... a retired question still shows as retired" mean the badge label needs a rule when both hold. Suggest "Version not recorded · Retired" or two badges; flag it in the spec.
5. **Backfilled version 1 is not necessarily what the learner saw.** Spec 3 says version 1 is "the content when the migration ran, not necessarily the wording the learner saw" (`1. spec.md` Migrations, item 2). `from_migration` (`models.py:617`) is stored. An inspector needs this caveat: for a `from_migration=True` version the "saved at" is the migration time and the commit is blank. The idea says no new stored data, but the badge should read `from_migration` and say "backfilled" in place of a blank commit. This is a content decision for the spec; flag it.
6. **Blank `source_commit`** also occurs for a `content_save` run with no committed source (spec 3 "Saving"). The display needs an explicit blank state ("no commit recorded") rather than an empty cell.
7. **`options_added_since`** (`conditions.py:198-214`) returns `[]` for a pinned question. For an unpinned (not recorded) question it still lists options added since; the paper's existing option-added labelling remains correct for that case.
8. **Times.** Format saved dates as the sibling code does: `format_date(localtime(...), "j M Y, H:i")` (`quiz_attempt.py:608`). `QuizAttemptSummaryPanel` uses `detail_row(..., "datetime")` for its own rows.
9. **Export.** Answers.md: no export change. Spec 3 already added a `(version)` column to the course-application export; nothing in the quiz area.
10. **Shared template risk.** `form_engine/answers/question.html` is used by other readers; do not add a version badge inside it. Put it in the educator partial.
11. **Reduced view.** The non-holder gets `{"question_detail_note": note}` only, so any new context keys sit beyond the gate automatically. The idea's open item (a one-line note) is already satisfied by `QUESTION_DETAIL_HIDDEN_NOTE` (`question_detail.py:16-18`): "Question detail is hidden: you do not have permission to view questions." The test at 1471 covers it. Note too that the page's header stats and Summary panel still show for non-holders (1520), as the idea requires.

## 8. Reuse list

- `latest_versions` (`form_engine/models.py:751`) for latest numbers.
- `question.pinned_version` (`models.py:330`) for answered number/saved_at/source_commit/from_migration.
- `question.is_retired` (`content_base/models.py:76`) or `retired_badge` (`panels/common/badges.py:36`).
- `StatusBadge` + `<c-panel-status-badge>`.
- `get_dict_item` filter (`fls_base_filters`) as in the verdict partial.
- Test fixtures `versioned_quiz`, `revise_to_version_two` and `_sitting_answered_on_version_one`.

status: ok
