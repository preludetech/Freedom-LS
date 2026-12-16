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

Diagnostics check: `.sdd-work/repro_diagnostics.py` loaded on xdist workers. Running `freedom_ls/form_engine/tests/test_phone_numbers.py` alone with `-n 2 -p repro_diagnostics` and `PYTHONPATH=.sdd-work` logged `test_country_choices_fall_back_to_the_code_when_the_language_has_no_name` in `repro_language_0_gw1.log`, from `'en-us' (unset)` to `'en-us' (DjangoTranslation)`.

Language logs of attempts 3 to 7: every test that changed the active language ended on `'en-us'`, either `(unset)` or `(DjangoTranslation)`. No test left a non-English language active, so there is no suspect to run.

Outcome: no failure in five runs

## Failure output

None kept yet.
