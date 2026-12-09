---
description: Refresh the manual flows a branch's diff affected, for a documentation hook or by hand
argument-hint: [spec-dir=<path>] [todo-path=<path>] [mode: hook]
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, Agent, AskUserQuestion, Skill
---

Refresh the manual pages the current branch's diff affected, by following
`${CLAUDE_PLUGIN_ROOT}/commands/document_flow.md` inline for each affected flow.

## Inputs

What a documentation-hook caller passes. All are optional, and run by hand it takes none.

- `spec-dir=<path>`: the caller's spec directory. Its last path segment is `<spec name>`.
- `todo-path=<path>`: the todo list to record the run in.
- `mode: hook`: marks a hook call.

Without `spec-dir=`, `<spec name>` is the current branch name.

## Config

Read `.claude/user-docs/config.md`. `.claude/user-docs/config.local.md` wins key by key. When the
file is missing, run `/user-docs:init` first. A step that needs a blank key ends
`status: blocked · needs: <key>`.

Before Step 1, run part 1 of the `Project data` section of `document_flow.md`.

## Step 1: Select the flows

1. Run `git diff <Base branch>...HEAD --name-only`.
2. When that list holds `Upstream path` itself, the upstream pointer moved. Expand it: run
   `git diff <Base branch>...HEAD -- <Upstream path>` to read the old and new commits, then
   `git -C <Upstream path> diff --name-only <old> <new>`, and add each line to the list prefixed
   with `<Upstream path>/`.
3. Read each manual page under `Manual directory`. A page is affected when its `source_files`
   shares a path with that list. Group affected pages by flow, using the effective flow map, built
   as the `Layering on an upstream flow map` section of `resources/flow_map.md` says, then with
   the persona map applied as its `Persona map` section says.
4. A diff that matches a shared page's `source_files` re-runs that page's flow only. A page that
   links it is selected only when its own `source_files` match.
5. A page whose only match is a file the `Permission sources guide` names as a permission source
   has its roles table refreshed by text, with no browser run, the way item 6 treats a concept
   page. Set `captured`.
6. A concept page (`kind: concept`, in `reference/`) has no flow. When it is affected, rewrite it
   from its `source_files` under the refresh rule, with no browser run, and set `captured`. Keep
   its `audience` list and the `## Reference` sections of the audience indexes in step.
7. No affected page and no new upstream flow (Step 6) ends `no change`.

## Step 2: Confirm the unsure flows

A flow is sure when every shared file renders only that flow's screens. It is unsure when a shared
file is used by many screens (a base layout, a shared partial or component), or when the change in
it cannot be seen on the flow's screens.

Ask the owner in one `AskUserQuestion` (multi-select) which unsure flows to re-run. List the sure
flows in the question as already selected. An unanswered unsure flow is not re-run.

## Step 3: Record the selection

Before any flow runs, add these lines to `<todo-path>` by following the file `Todo helper` names.
A blank `Todo helper` writes them into `<todo-path>` directly. With no `todo-path`, print them.

- One line per flow it re-runs: `- [x] Refresh the manual flow <flow id> (affected by <file>)`
- One line per unsure flow the owner did not pick:
  `- [ ] Decide whether <flow id> needs /user-docs:document_flow (shares <file>)`

## Step 4: Run the flows

1. Start one server for the whole run by items 1, 2 and 5 of Step 2 of `document_flow.md`. Then
   run the baseline seed once, as part 2 of that file's `Project data` section says.
2. For each selected flow in flow-map order, run its seed command, unless it is `none`, then the
   after seed, as part 3 of that section says. Then follow
   `${CLAUDE_PLUGIN_ROOT}/commands/document_flow.md` in hook mode with
   `base-url=<the Base URL for the port>`.
3. Stop the server with `Dev server stop`.

## Step 5: File the bugs

Pool the bugs each flow returned. Follow Step 7 of `document_flow.md` once over the pool, with
`<spec name>` in place of `<flow id>`, so the run writes one idea per side, named
`user-manual-bugs-<spec name>-<date>`.

## Step 6: Find new screens

For each user-visible screen the diff adds that no manual page lists, add
`- [ ] Document <flow> with /user-docs:document_flow` to `<todo-path>` the way Step 3 adds its
lines, or print it with no `todo-path`. The owner documents a new flow with that command.

When the upstream pointer moved, do the same for each flow in the effective flow map that has no
page in this manual yet: an upstream flow added since the last update.

## Step 7: End

Commit the manual changes, the flow map and the ideas through `Commit command`, staging each by
exact path. A blank `Commit command` prints `changed: <paths>` instead.

The end report says which of the three project data keys were set (`Baseline seed`,
`After seed`, `Persona map`). It gives the persona map's applied and unused counts and lists each unused line by
number and email. It shows no password.

An owner decision still open ends `status: needs-approval` with the reason. A failed step ends
`status: failed` with the reason.
