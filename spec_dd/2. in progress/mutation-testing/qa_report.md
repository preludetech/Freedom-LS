# QA report: mutation-testing (re-check after the review fixes)

Run on 2026-12-14 against this branch's dev server on port 8217. The branch already contained
`origin/main`, so no rebase was needed.

## Methodology

This spec has no frontend QA plan: there is no `*frontend_qa.md` in the spec directory. The
spec is a tooling spike that adds a mutmut setup, a run script, dev-database scripts, tests and
docs. It adds no template, view, URL or static file. The first QA pass found the same thing.

The dev server still loads `config/settings_dev.py`, which this branch changed: it now picks the
branch and test-database names differently when it runs under mutmut. So this run started the
branch's own dev server, checked the branch badge, signed in, and ran the smoke gate. There were
no plan cases to walk.

Screenshots were moved into `screenshots/` beside this report, and every image linked below is
there.

## Diff scoping

Class: **FULL**. Rule 4 applies: the diff includes non-Python files (`pyproject.toml`, `uv.lock`,
`scripts/mutation_test.sh`, `claude_plugins/fls-dev/scripts/dev_db_delete.sh`, docs and spec
files). It has no `templates/`, `static/`, `.html`, `.css` or `.js` path.

Not run: the desktop, mobile and tablet plan passes. There is no plan to run, so this run skipped
them all and ran only the smoke gate.

## Smoke gate

**Pass.** The branch badge read `mutation-testing`, and login as the QA admin worked.

| Page | Result | Screenshot |
|---|---|---|
| `/` (signed in) | Dashboard renders, with the nav and main content. No server error. | ![](screenshots/page-2026-12-14T16-47-06-531Z.png) |
| `/admin/` | The admin index renders and reads the database: the debug toolbar showed 5 queries. No server error. | ![](screenshots/page-2026-12-14T16-47-19-294Z.png) |

## Design check

No design states tested.

## Layout probe

The probe did not run because no test plan exists. The smoke gate covers only whether the pages load.

## Data changes

No data changes.

## Bug status

No bugs found.

## General notes

- The browser console showed one error: `GET /favicon.ico` returned 404. This branch does not
  touch the favicon, so the 404 is not caused by this change.
- Nothing else was out of place.

status: ok · reason: report rendered, smoke gate passed, 0 bugs documented
