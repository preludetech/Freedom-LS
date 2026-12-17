# QA report

**Result: pass. No browser QA was run, because this spec has no frontend QA plan.**

The branch changes one test module and nothing else outside `spec_dd/`. No page, template, view or
setting changed, so no dev server was started and no screenshots were taken. This run checked the
spec's success criteria against the branch instead.

## Scoping

- Class: none of the browser classes applies. Outside `spec_dd/`, the diff against `main` holds only
  `freedom_ls/qa_helpers/tests/management/commands/test_qa_create_quiz_declaration_scenario.py`.
- Not run: the desktop, mobile and tablet browser passes.
- The branch already contained `origin/main`, so the pre-step rebase did nothing.

## Success criteria

| Criterion | Result |
| --- | --- |
| Both new tests exist in the command's test file and pass under `-m dev_tooling` | Pass: the file gave 3 passed, 0 failed |
| The first-run test fails with `get_or_create` put back in `_register` | Pass, reproduced here. With the old `get_or_create` lookup in `_register`, both new tests failed, and each failure listed four log records carrying a traceback, the first being `Task id=… path=freedom_ls.webhooks.events._dispatch_event_task state=SUCCESSFUL`. The rerun test still passed. The temporary edit was reverted and `git status` was clean afterwards |
| `git diff main --stat` shows no file under `freedom_ls/` changed except the test file | Pass |
| `test_rerun_resets_scenario_sittings_and_spares_other_learners` still passes, with its mark unchanged | Pass: it passed, and the diff does not touch its `@pytest.mark.django_db` mark |

The plan asked the implementer to record the red run in implementation notes, and no such notes
exist on the branch. The row above records that run instead.

## Design check

Nothing to check: no page changed.

## Layout probe

Not run: no page changed.

## Data changes

None.

## Bug status

No bugs found.
