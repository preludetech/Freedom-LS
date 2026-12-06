# What each key in `.claude/sdd/config.md` means

The file holds only this project's values. Readers find a value by its section and key name, so
keep those exact. A value in `.claude/sdd/config.local.md` wins. Fill in the paths and the
vocabulary sources by asking the user; a blank stays blank until they name a value.

**Plugin directory** is where this plugin lives; the commands and resources read it to find
the plugin's scripts and files. Init fills it in.

A **Setup script** (read by `protected/start_worktree.md`) runs when a worktree is created (dependency install, per-branch dev DB,
migrations, seed data); a **Teardown script** (read by `finish_worktree.md`) runs when one is finished (e.g. dropping that DB).
Both are blank by default, meaning "this project has no such step". If another plugin owns those scripts, the user points these keys at
them.

**Parallel batches** is read by `/sdd:implement_plan`. Blank or `1` runs batches one at a time
in the feature worktree. `n` of two or more lets it run up to `n` independent batches in batch
worktrees under `.claude/worktrees/`, each of which runs the Setup script before and the
Teardown script after its work. The Setup script must not depend on gitignored files, or the
project lists them in `.worktreeinclude`; the Teardown script must be safe to run twice.

**Memory capacity** is a command that takes a unit size in MB and prints how many units of that
size fit in free memory now. **Batch memory (MB)** is the size of one batch: its subagent, Setup
script and test run. **Worker memory (MB)** is the size of one fan-out worker.
`/sdd:implement_plan` starts no more batches than `Memory capacity` prints for `Batch memory (MB)`,
and fan-out commands start no more workers than it prints for `Worker memory (MB)`. A blank
`Memory capacity` or a blank size means no check.

A **Rebase command** value points at a file that rebases the branch onto main; the pre-step
rebase reads it and follows its steps inline. A **Front-end check** value points at a file that
verifies front-end pages after a rebase that changed them. Both are blank by default, meaning
"this project has no such step"; if another plugin owns those files, the user points these keys at them.

A **Design check** value points at a file that screenshots the running app for the design states
it is given and returns their paths; `/sdd:implement_plan` then compares those screenshots with
the design's. Blank means "this project has no such step", and the check is skipped.

An **App shells** value points at a file describing every page shell the app draws (top bar,
sidebar or outline, content column), its components, colours and the click paths to common
pages. `sdd:mockups` draws each mockup inside these shells. Blank means the skill reads the
project's base templates for the same facts.

A **Test runner** value points at a file that runs the project's tests. It takes the requests
`protected/run_tests.md` lists (`change`, `everything`, `before landing`, `one test`, `failed`)
and returns the `tests:` line that file defines. Another plugin or the project owns the file,
and the user points this key at it. Blank means every step that needs tests returns
`status: blocked`.

A **Pre-test rebuild** value points at a script that rebuilds generated assets (dependencies,
compiled CSS) the tests read. `/sdd:finish_worktree` hands it to the test runner, which runs it
before the landing run's tests. Blank means "this project has no such step".

A **Flaky test guide** value points at the file `/sdd:finish_worktree` hands the sub-agent that
fixes a flaky test. Blank means the sub-agent works without a guide.

A **Python with packages** value is a command that runs Python with an extra package installed.
`{packages}` in it is replaced by the package name and the Python arguments are appended.
`scripts/python_with.sh` reads it for the screenshot scripts, which need an image library and a
browser driver. Blank means plain `python3`, and a script whose package is missing stops
`blocked` and names this key.

**Plan Review Hooks** is an ordered list of `<label>: <path>` bullets, and **Documentation
Hooks** an ordered list of `<label>: <skill>` bullets, where `<skill>` is a plugin skill name
such as `<plugin>:<command>`. `/sdd:document` invokes each with the `Skill` tool, so the hook
runs with its own plugin root and tool grants. The label is for reporting and the order is the
contract. An empty list means "this project has no such hooks", and a non-empty list in
`config.local.md` replaces the whole list. If another plugin owns those hooks, the user lists them.

**Finish Hooks** is an ordered list of `<label>: <skill>` bullets in the same form.
`/sdd:finish_worktree` invokes each after its rebase and before its landing run, so the landing
run tests what the hooks leave on the branch. A hook that fails stops the command before
anything lands. It is the place for work that must be done once, on the finished branch: a
release of something the branch depends on, a generated file brought up to date.

**Review Hooks** is keyed. A **Comment standard** value points at a file that states the
project's comment rules, and a **Test standard** value points at a file that states its test
rules. A blank key skips that half of the batch review.

A **QA command** value is a skill name, `<plugin>:<skill>`, that executes a spec's QA plan.
`protected/setup_todo_list.md` writes it into `todo.md` as the QA step's slash command. Blank
means "this project has no QA command", and the checklist tells the user to run the QA plan by
hand.

**Playwright MCP** is the tool-name prefix of the browser server the QA command drives. Blank
means the QA command stops `blocked`. The commands pre-approve only `mcp__playwright__*`, so a
project with another prefix allows it in its own settings. **Screenshot directory** is where that server writes
screenshots, relative to the project root. Blank means screenshots are collected from the spec
directory only. **Port finder** is a command that prints a free port. **Dev server start** and
**Dev server stop** are shell commands with `<PORT>` and `<PROJECT_ROOT>` placeholders that the
QA command substitutes literally, for example `<command> <PORT>`. If the port finder or either
server command is blank, the QA command stops `blocked` and names the key. **Branch badge** is
the element id that names the served branch. Blank means the branch check is skipped. **Diff
scoping** is a file of diff classification rules. Blank means every diff is `FULL`. **Data helper
guide** is a file of the project's data-creation conventions that `sdd:qa-data-helper` reads.
Blank means it works from the codebase. **Screenshot prep** is a one-line instruction the QA
command carries out before each screenshot, to clear dev tooling (a debug toolbar, a cookie
banner) that would cover the page. Blank means no prep. **Layout regions** is a JSON object mapping
a region name to a CSS selector, for the QA command's layout probe: `header` and `content` are
checked for alignment and every region for overlap. Blank means the probe checks overflow only.

A blank **QA Login** value skips the login step and makes a test that needs a login PARTIAL. A
blank **QA Dev Data** value removes that rung of the reset ladder. **Testing Skills** is a list
of `<plugin>:<skill>` names, one per bullet, that the QA bug fixer loads before writing a test.
An empty list means none. A section whose list is a lone `-` is empty.

**Rule Files** is a list, not keyed. Each bullet is `<scope>: <path>`: a few words naming what
the file's rules cover (a brand's visual system, its voice, one UI framework's pages) and the
project file holding them. A file holds rules that hold across its whole scope; one feature's
details stay in that feature's spec. `sdd:capture-feedback` writes each rule into the file whose
scope fits it best, and the QA command walks the `## Visual checklist` section of every file listed.
An empty list means feedback is not captured, and the skill says so.

**Vocabulary Sources** is what the idea, spec and plan commands consult before coining a word for
a concept the project already names (see `domain_vocabulary.md` beside this file).
Write the heading with an empty list; each source later becomes one bullet holding a path, most
authoritative first. Do not guess the sources by
scanning the repo; naming them is the user's job. With the list empty the commands fall back to the code, where
model class names and field names are the vocabulary of last resort.
