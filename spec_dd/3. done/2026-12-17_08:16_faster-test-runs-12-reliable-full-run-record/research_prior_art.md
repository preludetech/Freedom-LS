# Research: prior art (faster-test-runs-12-reliable-full-run-record)

Question: what has already been tried for a full run that reliably leaves a record, here or elsewhere?

Limits: I had no shell, so no `git log` on either repo. The history below comes from the done specs under `spec_dd/3. done/`, `spec_dd/1. next/faster-test-runs/`, and the current files in control_plane_plugins `plugins/django-stack/`. Commit SHAs and dates of individual script edits are not established. Spec dates come from the done-spec directory names. I did no web research: the question is about this project's own history.

## 1. Which specs introduced what

### 1.1 The record, `full_run_record.py` and the `checkpoint` tier: `2026-11-19_16:16_spec_dd_efficiency_and_docs`

Source: `spec_dd/3. done/2026-11-21_16:08_full-test-run-still-too-often/research_prior_art.md` section 1.2, which describes it. I did not re-read the original spec.

- It added the `checkpoint` tier to `run_test_tier.md` (now `test_runner.md`). The tier is resolved by `full_run_record.py` with the verbs `read`, `start`, `resolve` and `write`.
- The record was `.sdd-work/full_run_record_<branch>.txt`, holding the SHA of the last passing full run on a clean tree. It now lives under `.ds-work/` (see 1.4).
- Why: that spec counted 2 to 7 full runs per SDD cycle. Spec-only diffs still triggered a full run. The record lets a checkpoint run nothing, or a targeted tier, when nothing test-visible changed since the last green full run.
- The "commit during the run voids the record" rule came in with the same change. Its reason is in the script docstring: a full run takes minutes and other processes commit to the same worktree meanwhile, so the record must name the commit the run started on. `write` records nothing when HEAD moved or the tracked tree changed during the run. The earlier prior-art note called this "accepted as safe", with the cost that several processes committing to one worktree leave no record (its gap 4).
- The record is written by an agent following prose, not by a script that runs the tests. The agent runs `full_run_record.sh start`, carries the printed SHA through the run, then runs `write --verdict <v> --sha <sha>`. Today's `test_runner.md`, "Record every full run", still says the same.
- Other rules from it that still hold: a failed run, `RESULT INCOMPLETE`, a skip or a dirty-tree run writes no record. A skip never reads as a pass. A selector that fails or prints no tier counts as `full`.

### 1.2 The tier selector: `2026-10-09_09:03_make-sdd-more-efficient`

- It introduced the three tiers `none`, `targeted` and `full`, defined in `test_tiers.md`, and `select_tests.py` (first-match-wins globs per path).
- Its decisions: the escalation list is an explicit glob list, not judgment; unknown means `full`; generic plugins stay generic with FLS values in `[tool.test_tiers]`; CI is the backstop; pytest-testmon was rejected (it does not track templates or static files, and it starts cold in every worktree).
- Why: three full runs per cycle was the designed floor, and the earlier approach ran the whole suite at every step.

### 1.3 `2026-11-21_16:08_full-test-run-still-too-often`

- `finish_worktree` Step 1 became a checkpoint run, not an outright `full` run.
- Added `--upstream-range` to the selector, and made `resolve()` compute the merge bases and pass main's changes as the upstream range. Main's changes now count only where they meet the branch. Dependency files still force `full`.
- Its spec says: `finish_worktree` Step 1 "still runs `full` when no full-run record exists, for example when another process committed during the `implement_plan` run". So the missing-record case was known and accepted when this spec was written.
- Its `answers.md` kept `implement_plan` Step 3 as the one unconditional full run.

### 1.4 Later specs that touched the record

- `2026-11-22_08:46_faster-test-runs-10-rerun-only-failures-in-a-batch`: left `run_test_tier.md` Step 3 and `full_run_record.py` alone. A failed-only re-run never writes a record. Its research assigned the record to spec 11 (failed runs) and spec 12 (this one).
- `2026-11-23_18:44_faster-test-runs-5-full-suite-on-github-actions`: added the remote full run. The record rule became: record a remote full run only when its `run: tested <sha>` equals the `start` SHA, otherwise `--verdict fail`. A fallback local run is recorded as any local run. This added more branches to the prose steps an agent must follow.
- `2026-12-08_08:35_move-generic-plugins-to-control-plane`: moved `full_run_record.py` and `run_tests.py` from `claude_plugins/` (`ds`) into control_plane_plugins `plugins/django-stack/`. The record moved to `.ds-work/`. The tests `test_full_run_record.py` and `test_run_tests.py` moved with it. Wrappers are `.claude/ds/scripts/full_run_record.sh` and `run_tests.sh`.
- `2026-12-17_04:27_audit-log-describe-test-flake`: its plan told the agent to run `start` before and `write` after every repro run by hand, as `test_runner.md` "Record every full run" says. That is the same manual protocol, used for 20-plus-minute runs.

### 1.5 Current shape (control_plane_plugins `plugins/django-stack/`)

- `scripts/full_run_record.py` writes nothing during a run. `start` prints `sha: <HEAD>`, or `sha:` on a dirty tracked tree. `write` refuses when the verdict is not `pass`, HEAD is detached, `--sha` is empty or not a full SHA, HEAD moved, or the tracked tree is dirty. It prints `recorded: <sha>` or `not recorded: <reason>` on stdout, and every verb exits 0. That output goes to the agent, not into the report to the owner.
- `scripts/run_tests.py` is the memory-aware runner. It prints `run: RESULT PASS|FAIL|INCOMPLETE`. It knows nothing of `full_run_record`. Its own "record" is an unrelated per-run `ds_run_record_*.jsonl` file that it deletes on `RESULT PASS`. Do not confuse the two. Spec 12 text and the code both say "record".
- `resolve` already gives the reasons `no full-run record`, `recorded commit <sha7> no longer resolves`, and the selector's first `-> full` line or `the selector escalates over <sha7>..HEAD`. They live in the `why:` line and travel in the `summary:` of the `tests:` return line. Whether `implement_plan` and `finish_worktree` put that reason in their reports to the owner is not established. This is where spec 12's "checkpoint that resolves to a full run says why" may already be partly met.

## 2. What went wrong

From `spec_dd/1. next/faster-test-runs/research_finish_worktree_reruns.md` (measured 2026-11-21):

- 5 of 7 feature worktrees had no `full_run_record_<branch>.txt`. `educator-interface-refactor-5-learner` held a full-run log ending `RESULT PASS` and still had no record. The cause was not established. Candidates named: the agent skipped `run_test_tier.md` Step 3, or `write` recorded nothing because HEAD moved or the tracked tree was dirty. No trace distinguishes them, which is the "no trace" in the idea.
- Cost: a full run is 17,570 tests, 1,483 s at 4 workers. Main took 998 commits in 7 days, so it usually moves during a run.
- Three other causes of a full run once a record existed are out of scope here but share the code. A failed run records nothing, which is spec 11. A path both sides changed, and a fix touching an escalation path such as `conftest.py`, are spec 13.
- Not measured: how many passes of the main-moved loop a real `finish_worktree` takes, and whether a spec-only commit on main forces `full` with a valid record (not reproduced).

Why the manual protocol is fragile, from the code:

- `start` and `write` are two separate agent steps, with a SHA carried by the agent across a 12 to 25 minute run, often a background run with a notification wait.
- Any commit by another process during the run makes `write` print `not recorded: HEAD moved during the run` and nothing else. The agent need not mention it.
- `start` on a dirty tree gives an empty SHA. A later `write` prints `not recorded: the run started on a dirty tree`. The failure is silent unless the agent reports it.
- The verdict is mapped by hand from `RESULT PASS|INCOMPLETE|FAIL`.

## 3. Tried and abandoned, or deliberately rejected

- Skipping on doubt: rejected in the tier spec. Unknown means `full`. The record never names an untested commit, and the idea keeps that.
- pytest-testmon, or any coverage-based selection: rejected, left open as a later refinement of `targeted`.
- Treating a missing record as acceptable cost: accepted in 2026-11-19 and 2026-11-21, and now reversed by this effort.
- Main's escalation forcing `full` on an unrelated branch: tried in 2026-11-19, reversed in 2026-11-21 (branch-related only, with dependency files still escalating).
- A one-record-per-branch file under `.sdd-work/`: moved to `.ds-work/` in the plugin move.
- A "ready to finish" marker and one main-side finish command (`spec_dd/0. maybe/better-finish-worktree-command/idea.md`): not built. It is about RAM from simultaneous finishes, not records.
- I found no earlier attempt to have a script write the record as part of the run, and none to make the voided-record case visible. Nothing was tried and dropped on either point.

## 4. Pointers for this spec

- The settled answer in `answers.md` (record the start commit only when the selector puts the commits made during the run at `tier: none`) needs a selector call after the run. `resolve` already calls the selector with `--range <sha>..HEAD --working-tree`, and `run_selector` returns the tier. A `write` that compares the start SHA with HEAD through the selector is a small extension of existing code. The reuse is mine, not stated in any earlier spec.
- The dirty-tree case is a separate matter from the moved-HEAD case. The answer covers only commits. A dirty tracked tree at `start` is not covered and needs a decision.
- The runner is the natural place for "run, then record" (`run_tests.py` already knows `RESULT`, the SHA, and the remote `tested <sha>` line is a remote-run concern). A wrapper keeps `run_tests.py` unaware of `full_run_record`. The second open question, test runner or wrapper, has no precedent in earlier specs. Note that the `test_runner.md` "Return" line already carries `summary:` and is the only report channel, so the one-line record message must go there.
- Existing tests to extend: `plugins/django-stack/tests/test_full_run_record.py` and `test_run_tests.py`. The prompt tests in `/home/sheena/workspace/control_plane_plugins/tests/test_checkpoint_prompts.py` and `plugins/sdd/tests/test_sdd_portability.py` also mention `full_run_record`.
- Specs 9 (machine-wide test run limit) and 11 (record failed runs) collide with or depend on this spec, per `spec_dd/1. next/roadmap.md`.

status: ok
