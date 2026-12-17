# Research: codebase (faster-test-runs-12-reliable-full-run-record)

All paths are under `/home/sheena/workspace/control_plane_plugins/plugins/` unless stated. The
idea's `claude_plugins/django-stack/...` paths are out of date: `django-stack` is the `ds` plugin.
Line numbers are from the files as read on 2026-12-17.

## 1. Where the full-run record is written today

**The record.** One file per branch: `<project-root>/.ds-work/full_run_record_<quote(branch, safe='')>.txt`
(`record_path`, `django-stack/scripts/full_run_record.py` l.70-73). The content is one line, the
40-hex SHA plus `\n` (`write`, l.244). `read` (l.76-90) accepts nothing but one full SHA. `.ds-work/`
is gitignored in the project. The record has no verdict, test list or timestamp field today
(spec 11 changes that).

**The script.** `full_run_record.py`, stdlib only, verbs `read`, `resolve [--selector CMD]`, `start`,
`write --verdict {pass,fail,incomplete} --sha SHA`. Every verb exits 0, a usage error exits 64
(`UsageParser`, l.46-50). The generic wrapper `django-stack/templates/wrapper_scripts/full_run_record.sh`
cds to the project root and execs it; the project copy is `.claude/ds/scripts/full_run_record.sh`.
`templates/settings.json` l.23-25 allows `full_run_record.sh:*` prompt-free, so any new verb is
already allowed with no settings change. (That also means a verb that runs a command must restrict
what it runs; see section 8.)

**Who calls it, and with what.** Nothing calls it in code. Only prose does:

- `django-stack/resources/test_runner.md` l.25-39, "The checkpoint": `full_run_record.sh resolve --selector ".claude/ds/scripts/select_tests.sh --wide"`.
- `test_runner.md` l.41-65, "Record every full run" (applies to an `everything` request, a
  checkpoint that resolved to `full`, and a `change` the selector widened):
  1. Before the run: `full_run_record.sh start`; `<sha>` is the `sha:` value, empty when the tree is dirty.
  2. After the run: `full_run_record.sh write --verdict <verdict> --sha "<sha>"`, with `<verdict>`
     `pass` at `RESULT PASS`, `incomplete` at `RESULT INCOMPLETE`, else `fail`.
  3. A remote full run is recorded only when its `run: tested <sha>` equals `<sha>`, else `--verdict fail`.
  4. l.64-65: "A commit another process made during the run leaves no record, so the next checkpoint is a full run."

  The mechanic that follows `test_runner.md` (via `sdd/commands/protected/run_tests.md`, which only
  reads the project's `Test runner` hook from `.claude/sdd/config.md`; FLS points it at
  `django-stack/resources/test_runner.md`, `.claude/sdd/config.md` l.31) is the agent that must
  carry `<sha>` from step 1 to step 2. That is the failure the idea names.
- `django-stack/README.md` l.143-147 documents the record.
- Tests of the prose: `/home/sheena/workspace/control_plane_plugins/tests/test_checkpoint_prompts.py`
  l.170-180 (`test_test_runner_calls_the_record_script_through_its_wrapper`) asserts every
  `full_run_record` code fragment in `test_runner.md` goes through `.claude/ds/scripts/full_run_record.sh`
  and that one fragment starts `.claude/ds/scripts/full_run_record.sh write`. It breaks if the
  `write` instruction is replaced by a new verb; update it in the same change.

**`write` refusals today** (l.223-245), each returned as a `not recorded: ...` line on stdout
(which an agent may never read): verdict not `pass`; detached HEAD; empty `--sha` (dirty tree at
start); `--sha` not a full SHA; `HEAD moved during the run`; `working tree not clean`.

## 2. How `run_tests.py` decides a run is "full"

It does not. `django-stack/scripts/run_tests.py` is a generic memory-aware pytest wrapper: it
accepts any command starting `pytest` / `python -m pytest` / `uv run pytest` / `uv run --directory D pytest`
(`ACCEPTED_PREFIXES` l.50-56, `is_pytest_command` l.213), sizes `-n k` (`run`, l.828-857), retries
crashed attempts (`run_with_retries` l.634-720), prints `run: RESULT PASS|FAIL|INCOMPLETE`
(`print_closing_lines` l.770-780, `verdict` l.723-734; exit 0 / pytest's code / 75
`EXIT_INCOMPLETE`). It has no project root argument (uses `Path.cwd()`), no git calls, no
knowledge of tiers, and treats a targeted run, a `one test` run and a full run identically. The
tier is known only to the selector: `select_tests.py` prints `command:` (and `fallback:`) for
`tier: full` (l.1124-1130), built by `full_command` (l.313) with the `run_tests.sh` prefix
(`runner_prefix` l.307).

Consequences:

- A remote full run (`[tool.test_tiers.remote] command`, `test_tiers.md` l.61-76) never goes
  through `run_tests.py` on this machine; the remote command prints its own `run: tested <sha>` and
  `run: RESULT PASS|FAIL|UNAVAILABLE`. On `UNAVAILABLE` the agent runs the `fallback:` line, which
  is a local `run_tests.py` run.
- A run started with `DS_TEST_MEMORY_GUARD=off` (`run_plain` l.246) or with no `/proc/meminfo`
  (l.844-846) skips the runner's closing lines.
- `run_tests.py` can already keep its run file via `DS_TEST_RECORD_PATH` (l.59, `make_record_file`
  l.783). That is a test-event file, unrelated to the full-run record.

## 3. How `select_tests.py` computes tiers and the `none` tier

`main()` (l.1009-1133). Each changed path (from positional paths, `--working-tree`, `--range`,
`--upstream-range`) gets one or more `Decision`s (`kind` `none|select|full`). Tier: any `full` ->
`full`; else any `selects` -> `targeted`; else `none` (l.1106-1111). Output: `tier: X`, optional
`mode: narrow`, one `why: <path> -> <outcome> (<reason>)` line per decision, then `command:` /
`fallback:` for `full`, `command:` for `targeted`. Exit 0 always on success; argument or git errors
go through `parser.error` (non-zero).

`none` comes from: `NONE_GLOBS` plus the project's `[tool.test_tiers] none` globs (`decide` l.660-662,
`load_tier_config` l.278-300; FLS adds `spec_dd/**`, `.claude/settings.json`), untracked and
unmapped paths (l.705), deleted test files (l.502), apps with no tests directory (l.375-380),
and upstream (main-brought-in) paths meeting no branch path (`decide_upstream` l.773-836, `from_main`
l.721). `--upstream-range <old>..<new>` may be given once (l.1049).

**How `full_run_record.py` calls it.** `run_selector` (l.143-176) runs `[*selector, *diff]` with
`cwd=project_root`, captures stdout, returns a `Selection(tier, full_reason)`. A non-zero exit, an
`OSError` or no `tier:` line is `full` (never skipped). `full_reason` is the first `why: ... -> full (`
line. `parse_selector` (l.248-266) makes the selector's first word a file under the project root
(so `--selector` cannot name an arbitrary program). `resolve` (l.179-204):

1. no selector -> `full`, why `no tier selector`;
2. selector over `--range origin/main..HEAD --working-tree`; `none` -> `none`, why `the branch holds no test-visible change`;
3. `read`; None -> `full`, `no full-run record`;
4. `commit_exists` false -> `full`, `recorded commit <sha7> no longer resolves`;
5. `record_diff` (l.121-134): `--range <sha>..HEAD --working-tree`, with `--upstream-range <oldbase>..<newbase>`
   in front when the merge bases with `origin/main` differ;
6. selector over that diff: `none` -> `none`, `no test-visible change since full green at <sha7>`;
   `targeted` -> `targeted` with `diff:` the diff arguments; else `full` with `full_reason` or
   `the selector escalates over <sha7>..HEAD`.

Note: the `none` check on a diff is `Selection.tier == "none"` with an explicit `tier: none` line,
so the new "commits during the run are none" test can reuse `run_selector` and `record_diff`
unchanged and stays safe against a failing selector. `write` has no `--selector` option today, so
the new test needs one (same `parse_selector` guard; FLS passes `.claude/ds/scripts/select_tests.sh --wide`
as the checkpoint does).

## 4. Where a checkpoint resolves to a full run, and what it prints

`resolve` prints exactly three lines: `tier: <tier>`, `diff: <args or empty>`, `why: <text>`
(`main` l.301-304). The `why:` strings for `full`: `no tier selector`, `no full-run record`,
`recorded commit <sha7> no longer resolves`, the selector's own `why:` line text when a path
escalated (`full_reason`, e.g. `config/settings_base.py -> ...` after `removeprefix("why: ")`), or the
generic `the selector escalates over <sha7>..HEAD` (also what a failing selector gives, since
`full_reason` is None). So the verb already names the cause.

The cause is dropped one level up. `test_runner.md` l.33-37 says what to do per tier, and the Return
section l.78-82 puts the resolver's `why:` first in the summary only for `targeted` and `nothing to
run`. A checkpoint that resolves to `full` returns `summary: full: <verdict line>` with no reason,
so `finish_worktree` and its owner never see why a 25-minute run happened. That is the gap behind
the idea's "A checkpoint that resolves to a full run says why".

The research file (`spec_dd/1. next/faster-test-runs/research_finish_worktree_reruns.md`, "Where a
checkpoint resolved to `full`") lists four causes: no record (5 of 7 worktrees, cause unestablished;
one held a full-run log ending `RESULT PASS`), a failed run (spec 11), a path both sides changed
(spec 13) and a fix touching an escalation path such as `conftest.py` (spec 11's open question).
Only the first is this spec's. It names `run_test_tier.md` Step 3 as the agent's prose; that file no
longer exists (glob found none): the steps are now in `test_runner.md`.

## 5. What `implement_plan` and `finish_worktree` report today

- `sdd/commands/implement_plan.md` l.131 (Step 3): delegates to `sdd:sdd-mechanic` to follow
  `commands/protected/run_tests.md` with request `everything`, "returning the helper's line with its
  `failed:` set". l.132 puts "the whole-suite result" in the summary. `commands/README.md` l.206
  repeats this. Nothing there mentions a record. `everything` is always a full tier, so it
  always should write a record.
- `sdd/commands/finish_worktree.md` Step 1 (l.97-115): request `before landing` with `<prepare>`;
  "Keep every returned line for Step 8"; Step 7's main-moved loop follows "The landing run"
  (l.299-301). Step 8 (l.345-358) reports "every test report line, from Step 1's landing run and
  from each landing run of the main-moved loop". So any extra line the runner returns is already
  carried if it is part of the returned line.
- The returned line is `tests: passed|failed|incomplete|nothing to run|needs everything · summary: <verdict line> · failed: <ids>`
  (`protected/run_tests.md` l.45-47, `test_runner.md` l.67-87). There is no field for the record
  outcome. The idea needs one: either a new `record:` segment on that line, or the sentence in
  `summary:`. A new segment changes both files plus the test `test_test_runner_handles_every_request_run_tests_lists`
  neighbourhood in `tests/test_checkpoint_prompts.py`; the generic `run_tests.md` must stay
  project-neutral (it only passes through "the runner's line"), so it needs wording that lets the
  runner add the segment, not any `full_run_record` command (`test_run_tests_spells_out_no_command`,
  l.154-157, forbids `.sh`/`.py` commands in `run_tests.md`).

## 6. Existing tests (paths and style)

- `django-stack/tests/test_full_run_record.py` (the main file to extend). Style: pytest functions,
  `# Arrange / # Act / # Assert` comments, one behaviour per test, the `Project` dataclass fixture
  (l.45-121) that builds a throwaway git repo with a bare `origin`, a `feature` branch,
  copies of `select_tests.py` and its siblings into `.claude/ds/scripts/`, a `select_tests.sh`
  shell shim and `pyproject.toml` with `none = ["spec_dd/**"]`. Helpers: `commit_app_change`,
  `commit_spec_change`, `move_main`, `add_app_b`, `Project.script(*args)` (runs the script as a
  subprocess through `test_support._script_trees.run_script`), `Project.resolve()`, `Project.start()`,
  `Project.record_green()`. The tests that pin today's behaviour of the void-on-commit rule:
  `test_write_leaves_no_record_when_a_commit_landed_during_the_run` (l.492-505, expects
  `not recorded: HEAD moved during the run\n` and no `.ds-work` dir),
  `test_write_leaves_no_record_when_the_run_started_on_a_dirty_tree` (l.508-522),
  `test_write_leaves_no_record_unless_the_run_passed_on_a_clean_branch` (l.448-466),
  `test_write_records_head_on_a_clean_tracked_tree` (l.525-541). The first of these must change to
  expect a record when the mid-run commit is `spec_dd/` only, and keep this expectation (with a
  distinguishing reason text) for an app change.
- `django-stack/tests/test_run_tests.py`: subprocess-runs `run_tests.py` with `cwd=tmp_path`, a
  stub `pytest` (`test_support.stub_tools.StubTools`), env overrides (`DS_TEST_MEMINFO_PATH`,
  `DS_TEST_PSI_PATH`, `DS_TEST_TIME_SCALE`), asserts on printed `run:`/`ram:` lines and exit
  codes. A `run` verb that wraps it would be tested the same way with a stub command.
- `django-stack/tests/test_select_tests.py` (3 mentions of the record) and
  `control_plane_plugins/test_support/select_tests_trees.py` (throwaway app trees).
- `/home/sheena/workspace/control_plane_plugins/tests/test_checkpoint_prompts.py`: asserts on the
  prose of `test_runner.md` / `run_tests.md` / `test_tiers.md` (see section 1). Any prose change
  here needs a matching assertion update.
- `/home/sheena/workspace/control_plane_plugins/tests/test_test_tiers.py`,
  `tests/test_failed_only_rerun_prompts.py` also reference the record prose; `plugins/sdd/tests/test_sdd_portability.py`
  has one mention (generic sdd must not name ds files; the portability test guards the "stay
  generic" rule).

## 7. Overlap with other specs (`spec_dd/1. next/` in the FLS worktree)

- **11 `record-failed-full-runs`**: owns the record's content for failed runs. Its idea says "What
  writes the record; 12 owns that". It will change the file format (SHA plus failed tests) and
  `read`/`resolve`/`write`. Overlap is the `write` verb and `--verdict`. To keep 11 small, 12 should
  call `write` with the real verdict on every run (not only on pass) so 11 only extends what
  `write` stores. 11's "unfinished tests record nothing" rule already matches today's `write` for
  `incomplete`. 11 also needs a flaky-fix `conftest.py` escalation decision, unrelated to 12. Land
  12 first (roadmap build order; the Faster test runs section of `spec_dd/1. next/roadmap.md` is the
  authority and I did not re-read it here).
- **9 `machine-wide-test-run-limit`**: edits `run_tests.py` (a queue or budget around the
  `wait_for_memory` gate, l.308-337). If 12 wraps `run_tests.py` from outside and does not edit
  it, there is no file conflict. Interaction: a run that waits in 9's queue holds `start`'s SHA for
  longer, so commits during the run become more likely; that makes the "commits during the run are
  `none`" rule matter more. If 12 instead put recording inside `run_tests.py`, 12 and 9 would both
  edit `run`/`run_with_retries` (l.828-857, 634-720) and need an order.
- **13 `checkpoint-shared-paths`**: edits `select_tests.py` (`split_upstream`, `decide_upstream`) and
  `full_run_record.py` `record_diff` (l.121-134). 12's mid-run `none` test should reuse `record_diff`
  (the range from the started SHA to HEAD, with the upstream range when main moved), so it picks up
  13's change for free; do not copy that logic. Its "missing record" is explicitly 12's.

## 8. The two open questions

**(1) Does a commit another process makes during the run still void the record?** Settled by
`answers.md`: record the commit the run started on only when the selector puts
`<started-sha>..HEAD` at `tier: none`; otherwise record nothing and print why. Evidence this is
safe and cheap in the code: `run_selector` + `record_diff` already compute exactly that range for
`resolve`, and `resolve` after such a record would also print `none` for the same diff (step 6
above), so recording `<started-sha>` loses nothing relative to recording HEAD. The clean-tree
check must stay: uncommitted tracked edits during the run could change what ran, and `--working-tree`
in the diff covers them in the selector, but the existing `write` refusal `working tree not clean`
is simpler and never wrong. Use the same `--wide` selector the checkpoint uses so the two agree.
An unreachable started SHA (rebase during the run) is fine for the range diff but means the test
did not run what is now on the branch; treat `git merge-base --is-ancestor <sha> HEAD` false as
"not recorded: the branch was rewritten during the run" rather than relying on `none`.

**(2) Which script writes the record: the test runner (`run_tests.py`) or a wrapper the tier helper
calls?** Recommendation: a new verb of `full_run_record.py`, `run`, that wraps whichever command
runs the full tier. Do not put it in `run_tests.py`. Evidence:

- `run_tests.py` cannot tell a full run from any other (section 2); it would need a flag or env var
  the agent sets, which is the same fragile prose step moved one place, and the record needs git,
  the branch, the selector and the project root, none of which `run_tests.py` has (it is stdlib
  pytest plumbing keyed on `cwd`).
- A remote full run (`test_tiers.md` l.61-76) never passes through `run_tests.py`; the record rule
  for it (`run: tested <sha>` must equal the started SHA) lives in the record script's world.
  A `run` verb sees both the remote command and its `fallback:` line.
- Spec 9 edits `run_tests.py`; keeping 12 out of it avoids ordering and merge friction (section 7).
- The "tier helper" that exists is `select_tests.py`, which only prints the tier and `command:`;
  it must not run anything. `full_run_record.py` already owns `start`/`write`/SHA logic, tests and
  permission, so the new verb is a small composition: `start`, run the command with its stdout
  and exit code passed through, derive the verdict, `write`, print one final line.
- Sketch: `full_run_record.sh run --selector "<selector>" -- <full command line>`. Verdict from the
  exit code (0 pass; 75 incomplete; anything else fail) cross-checked with the last `run: RESULT`
  line when present; a remote command must also print `run: tested <sha>` matching the started SHA
  or the verdict is `fail`. It prints, last, one line such as `record: recorded <sha>` or
  `record: not recorded: <reason>`. The mechanic backgrounds the one wrapped command exactly as it
  backgrounds a tier today (`test_tiers.md` l.78-83), so a completion notification still arrives.
- Risk to design for: the verb runs a command, and `full_run_record.sh:*` is allowed prompt-free
  (`templates/settings.json` l.23-25). Restrict the command like `parse_selector` does (first word a
  file under the project root, e.g. `.claude/ds/scripts/run_tests.sh`) and for the remote command
  accept only the value `select_tests.py` printed on its `command:` line; or have `run` itself call
  `select_tests.sh` for the command rather than take one. That choice is for the spec.
- Prose cost: `test_runner.md` "Record every full run" shrinks to "run the full tier through
  `full_run_record.sh run`"; the `tests:` Return line gains the `record:` text; `run_tests.md` gets
  one sentence letting the runner's line carry it; `implement_plan.md` Step 3 and `finish_worktree.md`
  Step 8 say to include it. The `test_checkpoint_prompts.py` assertion on the `write` fragment
  changes to the new verb.

## 9. Other things the work touches or may conflict with

- `.claude/ds/scripts/*.sh` in the project are generated copies of `templates/wrapper_scripts/*.sh`
  by `ds:init`; a new verb needs no new wrapper, but `ds:init`-generated FLS wrappers exist only
  after init. FLS config files named in the brief: `.claude/sdd/config.md` (Test runner hook,
  l.29-33), `.claude/ds/config.md`, `.claude/ds/scripts/run_tests.sh`.
- Generic-plugin rule: `sdd/commands/*` and `protected/run_tests.md` may not name ds files; they
  reach ds only through the `Test runner` hook. Any "include the record line" wording in
  `implement_plan.md`/`finish_worktree.md` must refer to "the runner's returned line", never to
  `full_run_record`. `sdd/tests/test_sdd_portability.py` guards this.
- `django-stack/commands/rebase_main.md` mentions the record once (not read in detail): check it
  when the prose changes, since a rebase during a run also moves HEAD.
- `sdd/docs/diagrams/implement_plan.drawio.svg` has one `full run` mention; likely a label only.
- Code change lands on control_plane_plugins `main` (per `answers.md`). The FLS worktree gets spec,
  plan and todo only.

status: ok
