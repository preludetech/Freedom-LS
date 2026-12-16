# Reproduction attempts

Each attempt to make `freedom_ls/audit_log/tests/test_actions.py::test_course_progress_actions_describe_their_details` fail, with the command, the seed and the result. Add a row for every further attempt, and paste the full failure output under the table the first time the test fails.

| Date | Branch | Command | Seed | Result |
| --- | --- | --- | --- | --- |
| 2026-12-16 | `audit-log-describe-test-flake` | `uv run pytest -p no:randomly -n 0 freedom_ls/form_engine/tests/test_phone_numbers.py "freedom_ls/audit_log/tests/test_actions.py::test_course_progress_actions_describe_their_details" -q` | none (file order) | 318 passed. The phone-number tests in file order, in the same process, do not break the test. |
| 2026-12-16 | `audit-log-describe-test-flake` | `uv run pytest -n auto -q -p no:cacheprovider` | not kept | Stopped by a 570-second limit at 94%, no failure up to there. Inconclusive. |

## Failure output

None kept yet.
