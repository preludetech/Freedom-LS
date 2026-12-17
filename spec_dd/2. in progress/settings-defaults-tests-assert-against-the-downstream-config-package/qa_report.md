# QA report

**Result: pass. This is the re-check after the review fixes. No browser QA was run, because this spec has no frontend QA plan.**

The branch changes only test modules, one test helper and two `fls-dev` plugin documents. It
changes no page, template, view or setting, so no dev server was started and no screenshots were
taken. Instead, this run checked the spec's success criteria against the rebased branch.

## Scoping

- Class: none of the browser classes applies. Outside `spec_dd/`, the diff against `main` holds
  ten test modules, `freedom_ls/accounts/tests/password_validators.py`,
  `claude_plugins/fls-dev/skills/testing/SKILL.md` and `claude_plugins/fls-dev/resources/testing.md`.
- Not run: the desktop, mobile and tablet browser passes.
- Before QA the branch was rebased onto `origin/main`, which had moved one spec (`audit-log-describe-test-flake`)
  to done. That spec's only code change was an English-language pin on one test in
  `freedom_ls/audit_log/tests/test_actions.py`, and it does not touch this spec's tests. The
  lost-change check passed. The upstream-change review found nothing that changes this spec's
  direction, and the branch was force-pushed.

## Success criteria

| Criterion | Result |
| --- | --- |
| The portable marker filter lists none of the 17 tests marked `fls_internal` | Pass: 0 of 17 collected |
| The same filter lists all six de-branded tests | Pass: 6 of 6 collected |
| A module-level `config` import appears only in modules whose `pytestmark` is `fls_internal` | Pass: the two hits are `content_engine/tests/demo_content/test_form_link.py` and `test_picture_titles.py`, both `fls_internal` |
| `"config.urls"` and `"config.settings_*"` strings appear only inside `fls_internal` tests, or in fixtures and helpers that only those tests use | Pass: each hit was traced to a marked test, to the `_dev_server_urls` helper or `debug_dev_server_urls` fixture, or to the `blog_url_prefix` fixture, whose only user is the marked `test_changed_prefix_moves_index_sitemap_and_robots_together` |
| The changed tests pass | Pass: the targeted run over the twelve affected test files gave 474 passed, 0 failed |
| FLS's full `uv run pytest` passes with the same test count as before | Not re-run here. This run ran only the targeted tier |

The portable filter collected 20803 of 22226 tests, with 1423 deselected.

## Design check

Nothing to check: no page changed.

## Layout probe

Not run: no page changed.

## Data changes

None.

## Bug status

No bugs found.
