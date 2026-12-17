# Known complaints: test-result caches and "already passed at this commit" records

Scope: what users complain about in caches that skip work because it already passed, and what
spec 12 should do about each. Web evidence is thin and secondary (docs and blog posts, not issue
threads); pytest-testmon returned no stale-result reports in the search. Local evidence is stronger.

## Complaints, each tied to this spec

| # | Complaint | Evidence | What this spec should do |
|---|---|---|---|
| 1 | **False green.** A hit replays a pass the current tree never earned, because an input was missed (env vars, config). Worse than a miss. | Nx docs: a needless miss is harmless, a missed input returns a false positive; Nx 22.6 added sandbox tracing to catch undeclared inputs. Turborepo guides call stale-output false hits the dangerous inverse of misses. | Keep "the record never names a commit the run did not test." Record the commit the run started on only when the selector puts the commits made during the run at tier `none` (answers.md). Write the SHA from inside the runner, so no agent carries it. Dirty tracked tree at start or end: record nothing and say so. |
| 2 | **Silent miss, no explanation.** The user sees a re-run and cannot tell why. | Nx ships "compare to similar tasks" for this; Turborepo needs `--dry=json` to see hash inputs. Local: 5 of 7 worktrees had no record, cause "not established", and one log ended `RESULT PASS`. | The core of the spec. One line per full run: `recorded <sha>` or `not recorded: <reason>`. Reasons are a closed list (HEAD moved to a non-`none` commit, dirty tree, run failed, write error). `resolve` also prints why it chose `full`: no record, record commit gone, or the escalating path. Both lines go into the `implement_plan` and `finish_worktree` reports. |
| 3 | **Invalidated by irrelevant changes.** Global-hash inputs (lockfile, root config) bust every task. | Turborepo: a global-hash change invalidates all tasks. Local: 522 of 998 weekly main commits touched only `none` paths; 6 touched a dependency file. `config/**` and `**/conftest.py` forced `full` on worktrees with a record. | Do not widen invalidation. Use the existing selector for "did commits during the run matter", so `spec_dd/**` and todo edits never void a record. Path-escalation rules belong to spec 13; this spec only prints which path escalated. |
| 4 | **Race with concurrent commits or a dirty tree.** | Local: `write` records nothing when HEAD moves during the run, and main moves during most 25-minute runs. Idea notes several processes commit in one worktree. | Capture HEAD and the tracked-tree state before the run. After the run, ask the selector for the tier of `start..HEAD`. If `none`, record `start`. Otherwise record nothing and print the tier and the commits. Never record the end HEAD. |
| 5 | **Record lost on rebase.** SHAs change and the record points at a commit that no longer exists. | Common to commit-keyed caches. Local: the checkpoint reruns after each rebase of the main-moved loop, and `resolve` has a "record whose commit is gone" case. | Say "record commit gone" explicitly. Consider also storing the tree hash, or checking patch-equivalence (`git range-diff` or `git cherry`), so a rebase that changed nothing relevant keeps the record. The spec must decide this, or limit itself to the message. |
| 6 | **Flaky tests poison the record.** A pass that came from retries or reruns is stored as a clean pass. | Local: "Flaky tests" in `finish_worktree.md` says to follow a failed run again from its start, which resolves to `full` again. | Only a run of the whole suite that ends in a pass writes a record. Record the run kind (full, not a rerun of failures). Failed-run recording belongs to spec 11; do not write a record on partial or rerun-only success. |
| 7 | **Process depends on an agent following prose.** A skipped step leaves no record and no trace. | Local: `run_test_tier.md` Step 3 is prose; the cause of the missing records was never established. | Move the write into the script (runner or wrapper), so no step can be skipped. Also print a line when the record step itself errors, rather than swallowing it. |
| 8 | **Cache poisoned by environment differences** (different env or Python or deps, same SHA). | Turborepo and Nx env-var guidance. | Out of scope unless cheap. Note it as a known limit; a dependency-file change already reaches a `full` tier through the selector. |

## Open questions the research bears on

- Wrapper or runner: the failure modes above (2, 7) only need the write and the print to be in the same
  code path as the run. The runner owns the exit status and the pass verdict, so writing there avoids a
  wrapper that might not be called. If a wrapper is chosen, it must be the only documented entry to a
  full run.
- Rebase (5) is the one complaint with no settled answer in the idea. Raise it as a decision for the
  spec author.

## Sources

- https://nx.dev/docs/troubleshooting/troubleshoot-cache-misses
- https://nx.dev/docs/concepts/how-caching-works
- https://nx.dev/blog/nx-22-7-release
- https://turborepo.dev/repo/docs/core-concepts/caching
- https://vercel.com/academy/production-monorepos/test-caching
- https://dev.to/jake_kim_bd3065a6816799db/turborepo-monorepo-troubleshooting-2026-why-your-cache-isnt-working-and-ci-keeps-failing-1ep6
- https://bazel.build/remote/cache-remote
- https://pypi.org/project/pytest-testmon
- Local: `spec_dd/1. next/faster-test-runs/research_finish_worktree_reruns.md`

status: ok
