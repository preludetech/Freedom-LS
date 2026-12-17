# Research: how reference implementations solve it

Question: how do existing tools record "the suite passed at X", skip a re-run, explain a miss, and ignore changes that touch nothing tested?

Confidence: git-test, pytest cache and testmon rows were fetched from the pages cited. The Bazel, Nx and Turborepo rows are from background knowledge (the Bazel page fetched did not cover test caching or `--explain`), so check them before the spec relies on them.

## Comparison

| Tool | Key | Who writes the record | Miss reason | Irrelevant changes |
|---|---|---|---|---|
| git-test (mhagger) | Git **tree** of the tested commit, not the commit | The runner, as Git notes in the repo; shared across worktrees. A dirty tree runs but records nothing | Reports the old result when one exists. `--force` or `--retest` reruns; `--forget` discards | A reword, squash or rebase leaves the tree the same, so the result carries over. Nothing finer than the tree |
| pytest `--lf` (`.pytest_cache`) | Test node ID in `cache/lastfailed`. No commit or content key | The pytest process itself, as JSON under the cache dir | None. With no failures `--lfnf=all` runs the full suite | None: records only failures, so it cannot say "all passed at X" |
| pytest-testmon | Per-test dependency fingerprints from Coverage.py, compared by file content | The runner writes `.testmondata` (SQLite) during the run | Reruns the tests whose code changed, and failed tests always rerun | Finest grain: a change to a file no test executes selects nothing. Needs no git, and handles uncommitted edits |
| Bazel | Action key: hash of inputs, command line and whitelisted env | The tool, in the action cache | `--explain` and execution-log diffing (from memory) | Only declared inputs enter the key, so an undeclared file cannot invalidate it |
| Nx / Turborepo | Hash of task inputs (files, deps, env, config) | The tool, in a local or remote cache | Nx and Turborepo print a "cache hit" or "cache miss" line per task, and Turborepo has a dry-run that shows the hash (from memory) | `inputs` globs exclude files that do not matter |

## Findings that bear on the spec

1. **Tree beats commit as a key.** git-test keys on the tree, so a commit that changes nothing, such as a rebase or amend, still hits. `full_run_record.py` keys on the commit SHA and falls back to the tier selector over `SHA..HEAD`, which gets the same result by a different route. The selector already covers "later changes touch nothing tested", which a bare tree key does not. Comparing the recorded tree with `HEAD^{tree}` could be added as a cheap first check that survives a rebase after the record's commit is gone. The "recorded commit no longer resolves" case would then become a tree match instead of a forced full run. That is an option only; the answers.md decision is to keep the commit.
2. **The runner writes the record.** git-test, testmon, pytest and the build tools all write the record from inside the process that ran the tests. None of them hands a SHA from before the run to a step after it. This supports the settled point that no agent carries the SHA. It also leans toward the test runner (`run_tests.py`) writing it, not a wrapper. A wrapper, if used, should run the tests and write the record in one process, so a skipped step cannot leave no record.
3. **Only a clean tree is recorded.** git-test runs a dirty tree but records nothing, the same rule as `start` and `write` here. Nothing in these tools records a commit the run did not test.
4. **Say why nothing was recorded.** git-test and the build tools print hit or miss, but none gives a precise miss reason. The spec's one-line "recorded <sha>" or "not recorded: <reason>" is stricter than the references. The reasons already exist as strings in `write()` and `resolve()`. The gap is that no one prints them at the end of a run.
5. **Start-commit recording needs a check after the run.** The reference tools avoid the problem because they hash inputs at the start, not a moving HEAD. Recording the start commit when later commits are tier `none` (the answers.md decision) is the same idea in selector form: the record is valid when the inputs the tests read are unchanged. The check can reuse `run_selector` on `START..HEAD` in `write()`, in place of the `head(...) != sha` rejection. Keep `--working-tree` out of the post-run check unless a dirty tree should also void the record.
6. **Write atomically.** `write()` calls `path.write_text(...)` directly, so a crash mid-write leaves a truncated file. `read()` already rejects anything that is not a full SHA, so the failure is safe but silent. Writing a temp file in `.ds-work/` and then `os.replace` would remove the case. git-test gets this from Git's own ref updates. The references do not report a write failure, so the spec must decide whether an `OSError` becomes "not recorded: <error>".
7. **Failed runs.** pytest `lastfailed` records failures and git-test records pass and fail per tree. Both are the territory of spec 11, out of scope here.

## Local grounding

- `/home/sheena/workspace/control_plane_plugins/plugins/django-stack/scripts/full_run_record.py`: verbs `start`, `write`, `read` and `resolve` are already separate calls. That split is the "two prose steps around the run" failure. `resolve` already names the miss reason (no record, commit gone, selector escalation).
- `select_tests.py` (the tier selector) is the equivalent of Nx `inputs` globs and testmon's file-content check.

## Sources

- https://github.com/mhagger/git-test
- https://docs.pytest.org/en/stable/how-to/cache.html
- https://testmon.org/
- https://bazel.build/remote/caching
- https://nx.dev/concepts/how-caching-works (from memory, not fetched)
- https://turborepo.com/docs/crafting-your-repository/caching (from memory, not fetched)

status: ok
