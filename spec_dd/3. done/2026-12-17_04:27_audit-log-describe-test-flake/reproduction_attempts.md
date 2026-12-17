# Reproduction attempts

Each attempt to make `freedom_ls/audit_log/tests/test_actions.py::test_course_progress_actions_describe_their_details` fail, with the command, the seed and the result. Add a row for every further attempt, and paste the full failure output under the table the first time the test fails.

| Date | Branch | Command | Worker count | Seed | Result |
| --- | --- | --- | --- | --- | --- |
| 2026-12-16 | `audit-log-describe-test-flake` | `uv run pytest -p no:randomly -n 0 freedom_ls/form_engine/tests/test_phone_numbers.py "freedom_ls/audit_log/tests/test_actions.py::test_course_progress_actions_describe_their_details" -q` | 0 (one process) | none (file order) | 318 passed. The phone-number tests in file order, in the same process, do not break the test. |
| 2026-12-16 | `audit-log-describe-test-flake` | `uv run pytest -n auto -q -p no:cacheprovider` | not kept | not kept | Stopped by a 570-second limit at 94%, no failure up to there. Inconclusive. |
| 2026-12-16 | `audit-log-describe-test-flake` | `DS_TEST_REMOTE=off REPRO_RUN=3 PYTHONPATH=.sdd-work .claude/ds/scripts/run_tests.sh uv run pytest -n auto -m 'not ci_only and not weasyprint' -v -l -p repro_diagnostics` | 4 | 2867242302 | PASS: 22792 passed, 0 failed, 109 skipped in 717.0s. The test passed. |
| 2026-12-16 | `audit-log-describe-test-flake` | `DS_TEST_REMOTE=off REPRO_RUN=4 PYTHONPATH=.sdd-work .claude/ds/scripts/run_tests.sh uv run pytest -n auto -m 'not ci_only and not weasyprint' -v -l -p repro_diagnostics` | 4 | 1021913378 | PASS: 22792 passed, 0 failed, 109 skipped in 685.1s. The test passed. |
| 2026-12-16 | `audit-log-describe-test-flake` | `DS_TEST_REMOTE=off REPRO_RUN=5 PYTHONPATH=.sdd-work .claude/ds/scripts/run_tests.sh uv run pytest -n auto -m 'not ci_only and not weasyprint' -v -l -p repro_diagnostics` | 4 | 836733995 | PASS: 22792 passed, 0 failed, 109 skipped in 694.0s. The test passed. |
| 2026-12-16 | `audit-log-describe-test-flake` | `DS_TEST_REMOTE=off REPRO_RUN=6 PYTHONPATH=.sdd-work .claude/ds/scripts/run_tests.sh uv run pytest -n auto -m 'not ci_only and not weasyprint' -v -l -p repro_diagnostics` | 4 | 4015276375 | PASS: 22792 passed, 0 failed, 109 skipped in 668.6s. The test passed. |
| 2026-12-16 | `audit-log-describe-test-flake` | `DS_TEST_REMOTE=off REPRO_RUN=7 PYTHONPATH=.sdd-work .claude/ds/scripts/run_tests.sh uv run pytest -n auto -m 'not ci_only and not weasyprint' -v -l -p repro_diagnostics` | 4 | 3087556634 | PASS: 22792 passed, 0 failed, 109 skipped in 700.0s. The test passed. |
| 2026-12-16 | `extract_panels_framework-3-standalone-backend` | `DS_TEST_REMOTE=off REPRO_RUN=8 PYTHONPATH=.sdd-work .claude/ds/scripts/run_tests.sh uv run pytest -n auto -m 'not ci_only and not weasyprint' -v -l -p repro_diagnostics` (that branch's own `markers`, identical to the plan's; no `full_run_record.sh` on that branch) | 4 | 3587442902 | FAIL: 15954 passed, 1 failed, 1 skipped in 840.2s. The test passed (all 7 of its cases). The one failure is unrelated: `freedom_ls/panel_framework/tests/playwright/test_quick_view_flow.py::test_unsent_draft_asks_before_the_drawer_is_left[chromium]` (`assert 1465 == 1466.859375 ± 1`). |
| 2026-12-16 | `extract_panels_framework-3-standalone-backend` | `DS_TEST_REMOTE=off REPRO_RUN=9 PYTHONPATH=.sdd-work .claude/ds/scripts/run_tests.sh uv run pytest -n auto -m 'not ci_only and not weasyprint' -v -l -p repro_diagnostics` | 4 | 1495259031 | PASS: 15955 passed, 0 failed, 1 skipped in 896.5s. The test passed (all 7 of its cases). |
| 2026-12-16 | `extract_panels_framework-3-standalone-backend` | `DS_TEST_REMOTE=off REPRO_RUN=10 PYTHONPATH=.sdd-work .claude/ds/scripts/run_tests.sh uv run pytest -n auto -m 'not ci_only and not weasyprint' -v -l -p repro_diagnostics` | 4 | 919254599 | PASS: 15955 passed, 0 failed, 1 skipped in 899.3s. The test passed (all 7 of its cases). |

Diagnostics check: `.sdd-work/repro_diagnostics.py` loaded on xdist workers. Running `freedom_ls/form_engine/tests/test_phone_numbers.py` alone with `-n 2 -p repro_diagnostics` and `PYTHONPATH=.sdd-work` logged `test_country_choices_fall_back_to_the_code_when_the_language_has_no_name` in `repro_language_0_gw1.log`, from `'en-us' (unset)` to `'en-us' (DjangoTranslation)`.

Language logs of attempts 3 to 7: every test that changed the active language ended on `'en-us'`, either `(unset)` or `(DjangoTranslation)`. No test left a non-English language active, so there is no suspect to run.

Marker expression on `extract_panels_framework-3-standalone-backend`: its `markers` under `[tool.test_tiers]` is `not ci_only and not weasyprint`, the same as the plan's. That branch has no `full_run_record.sh`, so its runs are not recorded by the test runner. Its worktree was a temporary sibling with its own database, both removed afterwards.

Language logs of attempts 8 to 10: every test that changed the active language ended on `'en-us'`, so there is no suspect to run. The one other failure, in attempt 8, was `freedom_ls/panel_framework/tests/playwright/test_quick_view_flow.py::test_unsent_draft_asks_before_the_drawer_is_left[chromium]`, a pixel-position assertion that passed in attempts 9 and 10.

Outcome: no failure in five runs
Outcome: no failure in eight runs

One-process reproduction and bisect: skipped, because no run failed the test, so there is no worker order to replay.

Fix for a named cause: skipped, because no minimal set was recorded, so no cause is named.

## Failure output

None kept yet.

## Verification runs

The test pins its language with `@translation.override("en")`. Three full runs at commit `641e7d9ed`, one after another, each recorded with `full_run_record.sh`.

| Run | Date | Branch | Command | Worker count | Seed | Result |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 2026-12-16 | `audit-log-describe-test-flake` | `DS_TEST_REMOTE=off .claude/ds/scripts/run_tests.sh uv run pytest -n auto -m 'not ci_only and not weasyprint' -v` (no diagnostics) | 4 | 3700316377 | `run: RESULT PASS`: 22792 passed, 0 failed, 109 skipped in 648.5s. All 7 cases of the test passed. |
| 2 | 2026-12-16 | `audit-log-describe-test-flake` | `DS_TEST_REMOTE=off .claude/ds/scripts/run_tests.sh uv run pytest -n auto -m 'not ci_only and not weasyprint' -v` (no diagnostics) | 4 | 731384244 | `run: RESULT PASS`: 22792 passed, 0 failed, 109 skipped in 646.6s. All 7 cases of the test passed. |
| 3 | 2026-12-16 | `audit-log-describe-test-flake` | `DS_TEST_REMOTE=off .claude/ds/scripts/run_tests.sh uv run pytest -n auto -m 'not ci_only and not weasyprint' -v` (no diagnostics) | 4 | 727559604 | `run: RESULT PASS`: 22792 passed, 0 failed, 109 skipped in 688.0s. All 7 cases of the test passed. |

Success criteria checks:

- `git grep -n "flaky\|rerun\|xfail" freedom_ls/audit_log/tests/test_actions.py` printed nothing (exit status 1).
- `git diff origin/main -- freedom_ls/audit_log/tests/test_actions.py` shows only the language pin (the fallback ran): the import `from django.utils import translation`, a two-line comment, and `@translation.override("en")` above the test.
- This file holds eight finished runs (attempts 3 to 10) with no failure of the test, so there is no failing output to paste.
- No diagnostics in any tracked file: `git status --short` printed nothing, and `git grep repro_diagnostics` outside `spec_dd/` printed nothing. The diagnostics plugin lived in the gitignored `.sdd-work/`.
- Files changed against `origin/main` among `freedom_ls/conftest.py`, `freedom_ls/audit_log/actions.py`, `freedom_ls/base/date_display.py` and the `django-panel-framework` pin (`pyproject.toml`, `uv.lock`): none. The only code change is `freedom_ls/audit_log/tests/test_actions.py`.

The cause is unproven after eight finished runs, and the test now pins its language.
