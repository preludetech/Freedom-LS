# Research: UX patterns for one-line record and escalation messages

"UX" is CLI and agent report output. External patterns below are from my knowledge of these
tools, not fetched this session; treat the details as recollection and the URLs as pointers.

## Current output (the grounding)

- `select_tests.py` prints `key: value` lines: `tier: full`, `mode: narrow`,
  `why: <path> -> <outcome> (<reason>)`, `command: ...`, `fallback: ...`.
- `run_tests.py` prints `ram: ...` and `run: ...` lines, ending `run: RESULT <PASS|FAIL|INCOMPLETE>`
  (line 780) and `run: record <path>` (line 856, the run-file path, which is not the full-run record
  and is easy to confuse with it).
- `full_run_record.py` `write` returns bare `recorded: <full sha>` or `not recorded: <reason>`
  (lines 230-245). Reasons are already specific: verdict, detached HEAD, dirty start, bad --sha,
  HEAD moved, tree not clean. The `resolve` side returns `Resolution("full", "", reason)` with
  reasons `no full-run record`, `recorded commit <sha7> no longer resolves`, or
  `selection.full_reason` / `the selector escalates over <sha7>..HEAD`.
- Gaps: no shared prefix tying the two sides together; the `write` line is not emitted by
  `run_tests.py` itself, so it depends on an agent running a step; the escalating path is only
  inside `why:` lines, not in the one line that explains the full run.

## Patterns in other tools

- Bazel: cache and execution explanations are opt-in (`--explain=FILE`, `--verbose_explanations`)
  and name the changed input or flag per action. Lesson: name the one cause, not the whole diff.
  https://bazel.build/docs/user-manual#explain
- Nx: `[local cache]`, `[existing outputs match the cache, left as is]` and a run summary naming
  cached versus executed tasks; `nx show`/`--verbose` expose why a hash changed. Lesson: a fixed
  bracketed state word at a fixed position.
  https://nx.dev/concepts/how-caching-works
- Turborepo: `cache miss, executing <hash>` / `cache hit, replaying logs <hash>`, and
  `--summarize` writes a JSON file with per-task cache status. Lesson: one line with the state and
  the identifying hash; the long form goes to a file. https://turbo.build/repo/docs/reference/run
- pytest: the short summary uses a fixed uppercase word then the item then the reason
  (`SKIPPED [1] path:line: reason`, `-rs`), and a final `N passed, M skipped in Ts` line.
  Lesson: skip reason is free text after a fixed verb. https://docs.pytest.org/en/stable/how-to/skipping.html
- git: notices are one line, lowercase, state-first and name the object
  (`Already up to date.`, `Your branch is ahead of 'origin/main' by 2 commits.`,
  `warning: ...`, `hint: ...`). Lesson: severity prefix words are enough for machines.
- Make/ninja and `cargo`: `Finished`/`Fresh` or `Compiling` verbs, one per unit. Lesson: stable
  verbs beat prose.

## Cross-cutting findings

1. Stable prefix, then state word, then identity, then reason. Everything greppable by the prefix;
   the state word is a closed set.
2. The reason is one clause and names the specific cause (a path, a SHA, a verdict), not a
   category alone. Bazel and pytest `-rs` both do this; "record skipped" alone is the failure mode
   this spec exists to remove.
3. "Skipped because" wording: use `because` plus a noun phrase or a past-tense fact
   ("HEAD moved during the run"), never "failed to". Not recording is a decision, not an error, so
   it exits 0 on a passing run and carries no `error:` word.
4. Long detail goes elsewhere (file or the existing `why:` lines); the one line stays under about
   120 characters and uses short SHAs for display but the full SHA where the value is the record.
5. A report that must carry the line should carry it verbatim, not paraphrased, so an owner can grep
   the final reports for the prefix.
6. Print the line last (or alone on its own line, after the pytest output) so it is not scrolled
   away and is the tail of a log.

## Recommended format

One prefix, `full-run:`, for both sides, matching the repo's existing `key: value` style (`tier:`,
`run:`). Closed state words: `recorded`, `not recorded`, `running full`.

Write side, printed by the run itself as its final line:

```
full-run: recorded <full-sha> (HEAD <sha7> tested, 2 later commits touched nothing a test reads)
full-run: not recorded because <reason>
```

`<reason>` drawn from the existing set, reworded as noun or past-tense clauses:
`the verdict was FAIL`, `HEAD is detached`, `the run started on a dirty tree`,
`HEAD moved during the run (<sha7>..<sha7> reaches tier <tier> via <path>)`,
`the working tree was not clean at the end`.

Checkpoint side, one line when the tier resolves to full, before the `tier:` block:

```
full-run: needed because no record exists
full-run: needed because recorded commit <sha7> is no longer in history
full-run: needed because <path> escalated (<reason>)
```

Rules: the two verbs `recorded`/`not recorded` and `needed because` are the only variants; one
line per run; exit 0 for not-recorded after a pass; lowercase after the prefix; no colours or
emoji. Agent commands (`implement_plan`, `finish_worktree`) copy the matching `full-run:` line
into their final report under the label they already use, verbatim, so
`grep '^full-run:'` over reports finds every run.

Spec questions this raises: whether the runner prints the line itself (so no step can be skipped)
or the wrapper does; whether the existing `run: record <path>` line should be renamed
(`run: file <path>`) to stop clashing with the full-run record.

status: ok
