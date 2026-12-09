# user-docs plugin

Writes a task-based user manual by driving the app in a browser. It records each flow as manual
pages with screenshots, fixes the small bugs it meets, files the rest as ideas, and refreshes the
pages a change affected.
It carries nothing specific to a project.

Manifest name: `user-docs`. Namespace: `/user-docs:*`.

## What's inside (counted from disk)

### Commands (4)

| Command | What it does |
|---|---|
| `init` | Runs `/plugin-base:init`, which merges `templates/` into the project and creates the flow map |
| `document_flow` | Drives one flow in the browser, writes its manual pages and screenshots, hotfixes the small bugs and files the rest as ideas |
| `update_user_manual` | Refreshes the flows a branch's diff affected. This is the documentation hook command |
| `render_manual` | Re-runs every flow, or the flows named, retaking every screenshot. It resumes where a stopped run left off |

### Resources (4)

`page_standard` defines the manual page shape and writing rules, including shared pages (a route
many tasks start with, linked from a step in each), linked steps and the roles table. `flow_map`
defines the flow map shape. `config_keys` says what each config key means, among them
`Role table audiences` (the audiences whose task pages carry a roles table) and
`Permission sources guide` (the project file the tables are read from). `init_steps` is what
`init` does after the template merge.

### Scripts (3)

`collect_images.sh` moves a flow's screenshots into the manual, and with `--set-aside` moves
earlier screenshots out of its way. `check_manual.sh` and
`check_manual.py` check the manual's front matter, links and images, and that linked steps match
the shared pages they link and end at the link. Pass `--role-table-audience <folder>` once per audience folder
to also require the roles table on that audience's task pages.

### Templates (4)

`config` is the blank `.claude/user-docs/config.md` that `init` copies. `config.local`,
`settings` and `gitignore` are merged the same way.

## Hook arguments

`update_user_manual` takes three optional arguments from a documentation-hook caller. Run by hand,
it takes none.

| Argument | Meaning |
|---|---|
| `spec-dir=<path>` | The caller's spec directory. Its last segment names the bug ideas |
| `todo-path=<path>` | The todo list the run records its selection and leftovers in |
| `mode: hook` | Marks a hook call |

It ends `no change`, `status: failed`, `status: needs-approval` or a `changed: <paths>` line.

Depends on no other plugin at run time; `init` runs `/plugin-base:init`. Everything it needs from
the project arrives through `.claude/user-docs/config.md`. Diagrams come from the skill its
`Diagram skill` key names; with that key blank, pages explain processes in numbered lists.

## A project built on an upstream project

A project that vendors an upstream project with its own manual sets `Upstream flow map` and
`Upstream manual`. It inherits every upstream flow. Its own flow map lists only what it changes:
it overrides a flow's fields, replaces a flow with its own, omits a flow, or adds new flows
(`resources/flow_map.md`). Its manual stands alone and links nothing in the upstream manual.

Run `render_manual` to build the manual the first time and after every theme change. An
inherited flow starts from the upstream page. Every screenshot is retaken. On a screen the
project customises, a difference from the upstream page is the project's design, not a bug. Names, emails and course titles that differ from the upstream
page because of the project's data are expected, not bugs.

## Project data keys

`Baseline seed`, `After seed` and `Persona map` are optional. `Baseline seed` builds the
project's data once per run. `After seed` runs after every flow's seed. `Persona map` renames
personas in the flow map. Both seed commands run from the project's own config with the same
trust as a flow's `Seed` line.

## Setup

Run `/user-docs:init`, then fill the blank keys in `.claude/user-docs/config.md`.
