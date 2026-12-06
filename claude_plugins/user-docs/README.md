# user-docs plugin

Writes a task-based user manual by driving the app in a browser. It records each flow as manual
pages with screenshots, files the bugs it meets as ideas, and refreshes the pages a change affected.
It carries nothing specific to a project.

Manifest name: `user-docs`. Namespace: `/user-docs:*`.

## What's inside (counted from disk)

### Commands (3)

| Command | What it does |
|---|---|
| `init` | Runs `/plugin-base:init`, which merges `templates/` into the project and creates the flow map |
| `document_flow` | Drives one flow in the browser and writes its manual pages, screenshots and bug ideas |
| `update_user_manual` | Refreshes the flows a branch's diff affected. This is the documentation hook command |

### Resources (4)

`page_standard` defines the manual page shape and writing rules. `flow_map` defines the flow map
shape. `config_keys` says what each config key means. `init_steps` is what `init` does after the
template merge.

### Scripts (3)

`collect_images.sh` moves a flow's screenshots into the manual, and with `--set-aside` moves
earlier screenshots out of its way. `check_manual.sh` and
`check_manual.py` check the manual's front matter, links and images.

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
the project arrives through `.claude/user-docs/config.md`.

## Setup

Run `/user-docs:init`, then fill the blank keys in `.claude/user-docs/config.md`.
