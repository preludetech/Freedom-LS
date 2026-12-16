# QA report

**Result: pass. No browser QA was run, because this spec has no frontend QA plan.**

`/sdd:plan_from_spec` wrote no `3. frontend_qa.md`: the branch changes test files and two
`fls-dev` plugin documents, and no page, template, view or setting. With no plan to walk, no dev
server was started and no screenshots were taken. The spec's own success criteria were checked
instead.

## Scoping

- Class: none of the browser classes applies. The diff holds test modules, one new test helper
  (`freedom_ls/accounts/tests/password_validators.py`), `claude_plugins/fls-dev/skills/testing/SKILL.md`,
  `claude_plugins/fls-dev/resources/testing.md` and the spec documents.
- Not run: desktop, mobile and tablet browser passes.
- The branch already contains `origin/main`, so nothing was rebased.

## Success criteria

| Criterion | Result |
| --- | --- |
| The portable marker filter lists none of the 17 tests marked `fls_internal` | Pass: 0 of 17 collected |
| The same filter lists all six de-branded tests | Pass: 6 of 6 collected |
| A module-level `config` import appears only in modules whose `pytestmark` is `fls_internal` | Pass: the two hits are `content_engine/tests/demo_content/test_picture_titles.py` and `test_form_link.py`, both `fls_internal` |
| `"config.urls"` and `"config.settings_*"` strings appear only inside `fls_internal` tests, or fixtures and helpers only those tests use | Pass: every hit was read and traced to a marked test |
| The newly marked tests still run and pass in FLS's default run | Pass: the ten changed test files give 411 passed, 2 deselected |
| FLS's full `uv run pytest` passes with the same test count as before | Not re-run here. `/sdd:implement_plan` ran the suite; this run did only the ten changed files |

The portable filter collected 20803 of 22225 tests, with 1422 deselected.

The one function-level import, `from config import settings_base` in
`freedom_ls/accounts/tests/test_views.py`, sits inside
`test_login_failed_limit_is_stated_rather_than_inherited`, which is marked. Every marker carries
its reason comment directly above it.

## Not yet done, and not a QA failure

`upgrade_notes.md` has no entry yet for the dead `--deselect` lines. The spec lists it under
"Documentation and downstream", and `/sdd:document` writes it.

## Design check

Nothing to check: no page changed.

## Layout probe

Not run: no page changed.

## Data changes

None.

## Bug status

No bugs found.
