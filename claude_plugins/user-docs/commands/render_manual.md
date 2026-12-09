---
description: Re-render the whole manual, or named flows, retaking every screenshot: after a theme change, or to build a project's manual from its upstream flows
argument-hint: [<flow id> ...]
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, Agent, AskUserQuestion, Skill
---

Run every flow in the effective flow map again, or each flow named in `$ARGUMENTS`, by following
`${CLAUDE_PLUGIN_ROOT}/commands/document_flow.md` in render mode. Every image is retaken. Text
follows the page standard's refresh rule, so a page that breaks the standard is rewritten. The run is **resumable**: a re-run picks up at the first flow
not yet done.

## Config

Read `.claude/user-docs/config.md`. `.claude/user-docs/config.local.md` wins key by key. When the
file is missing, run `/user-docs:init` first. A step that needs a blank key ends
`status: blocked · needs: <key>`.

Before Step 1, run part 1 of the `Project data` section of `document_flow.md`.

## Step 1: Build the effective flow map

Build it by the `Layering on an upstream flow map` section of
`${CLAUDE_PLUGIN_ROOT}/resources/flow_map.md`, then apply the persona map as that file's
`Persona map` section says. With `$ARGUMENTS`, keep only the flows it names.

Print one table row per flow: flow id, source (`upstream`, `override`, `replaces` or `project`),
and each actor's page. Below it, list each omitted upstream flow with its reason. The owner
confirms the table in one `AskUserQuestion`, or names flows to drop from this run.

## Step 2: Write or resume the progress file

The progress file is `.claude/user-docs/render-progress.md`. Each line reads
`- <flow id>: pending`, `- <flow id>: done` or `- <flow id>: failed: <reason>`.

- When it exists, keep each `done` line and set every other line of a confirmed flow to `pending`.
  Tell the owner how many flows are already done.
- When it is missing, write one `pending` line per confirmed flow, in table order.

## Step 3: Run the flows

1. Start one server for the whole run by items 1, 2 and 5 of Step 2 of `document_flow.md`. Then
   run the baseline seed once, as part 2 of that file's `Project data` section says.
2. For each `pending` flow in order:
   1. Run its seed command, unless it is `none`, then the after seed, as part 3 of that section
      says.
   2. Follow `${CLAUDE_PLUGIN_ROOT}/commands/document_flow.md` in hook mode with
      `base-url=<the Base URL for the port>` and `render`.
   3. Commit that flow's manual changes and any flow-map change through `Commit command`, staging
      each by exact path. A blank `Commit command` leaves them staged.
   4. Set its line to `done`, or to `failed: <reason>` when the flow stopped.
3. Stop the server with `Dev server stop`.

## Step 4: File the bugs

Pool the bugs each flow returned. Follow Step 7 of `document_flow.md` once over the pool, with
`render` in place of `<flow id>`, so the run writes one idea per side, named
`user-manual-bugs-render-<date>`. Commit them through `Commit command`.

## Step 5: Check the manual

Run `${CLAUDE_PLUGIN_ROOT}/scripts/check_manual.sh <Manual directory>` followed by one
`--role-table-audience "<folder>"` per `Role table audiences` entry, and none when the key is
blank. Fix every line it prints, and run it again until it prints nothing. An image no page links is deleted by name.
Commit the fixes through `Commit command`.

## Step 6: End

When every line is `done`, delete the progress file and end `changed: <paths>`. Otherwise end
`status: needs-approval`, listing each failed flow with its reason; the next run retries them.

The end report says which of the three project data keys were set (`Baseline seed`,
`After seed`, `Persona map`). It gives the persona map's applied and unused counts and lists each unused line by
number and email. It shows no password.
