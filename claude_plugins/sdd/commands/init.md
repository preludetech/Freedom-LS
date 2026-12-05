---
description: Initialise the spec-driven-development (sdd) plugin for a project
allowed-tools: Read, Write, Edit, Bash, Glob
---

# Initialize the sdd Plugin

Set up the `sdd` Claude Code plugin for this project.

Every step adds what is missing and keeps what is there: an existing value, entry, comment or line
stays as it is. A second run changes nothing.

`<plugin>` is `${CLAUDE_PLUGIN_ROOT}`, written relative to the project root when it lies inside the
project (no `./` prefix), otherwise absolute.

## Step 1: Merge the `sdd` permissions

If `.claude/settings.json` is absent, create it holding `{}`. If it exists and does not parse as
JSON, name the parse error and stop: the user fixes the JSON and re-runs. Change the file's own
parsed object and write it back; every key and entry this step does not name stays as it is.

A relative `<plugin>` puts the script entries of item 2 in `.claude/settings.json`. An absolute one
is machine-specific, so they go in `.claude/settings.local.json`, without the `./` form.

1. Add `"Skill(sdd:*)"` to `permissions.allow` if absent (never duplicate).
2. For every `.sh` under `${CLAUDE_PLUGIN_ROOT}/scripts/`, add these three `allow` entries if
   absent, with `<path>` = `<plugin>/scripts/<name>.sh`:
   - `Bash(<path>:*)`
   - `Bash(bash <path>:*)`
   - `Bash(./<path>:*)`

   "Absent" means no byte-identical string is already in the list. Never remove or rewrite an
   entry here. For each Python script the commands call by name (`measure_prompt_size.py`, `check_diagrams.py`), add
   `Bash(python3 <plugin>/scripts/<name>.py:*)` if absent. Same absent rule.
3. Merge `"worktree": {"baseRef": "head"}` at the top level of `.claude/settings.json` when the
   `worktree` key is absent; never overwrite an existing `worktree` object.
4. Add these `allow` entries if absent: `Bash(git worktree list*)`,
   `Bash(git worktree remove --force --force .claude/worktrees/*)`, `Bash(git cherry-pick *)`.
5. Write the mutated object back and report what changed.

## Step 2: Create or extend `.claude/sdd/config.md`

**Do not prompt the user for these values.** Write blank defaults and say where the file is.

1. Ensure `.claude/sdd/` exists.
2. If `.claude/sdd/config.md` does not exist, write this. The reader helpers locate the values by
   the section and key names, so keep those exact. The file holds only this project's values; the key meanings are below:

   ```markdown
   # SDD Plugin Configuration

   ## Plugin

   - Plugin directory:

   ## Worktree Scripts

   - Setup script:
   - Teardown script:
   - Parallel batches:
   - Memory capacity:
   - Batch memory (MB):
   - Worker memory (MB):

   ## Rebase Hooks

   - Rebase command:
   - Front-end check:

   ## Design Hooks

   - Design check:

   ## Test Hooks

   - Test runner:
   - Pre-test rebuild:
   - Flaky test guide:

   ## Script Hooks

   - Python with packages:

   ## Plan Review Hooks

   -

   ## Review Hooks

   - Comment standard:
   - Test standard:

   ## Documentation Hooks

   -

   ## Finish Hooks

   -

   ## QA Hooks

   - QA command:
   - Playwright MCP:
   - Screenshot directory:
   - Port finder:
   - Dev server start:
   - Dev server stop:
   - Branch badge:
   - Diff scoping:
   - Data helper guide:
   - Screenshot prep:
   - Layout regions:

   ## QA Login

   - Admin email:
   - Admin password:
   - Base URL:

   ## QA Dev Data

   - Content reset:
   - DB drop:
   - DB create:
   - Migrate:

   ## Testing Skills

   -

   ## Rule Files

   -

   ## Vocabulary Sources

   -
   ```

   **Plugin directory** is where this plugin lives; the commands and resources read it to find
   the plugin's scripts and files. Step 2a sets it.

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
   a concept the project already names (see `${CLAUDE_PLUGIN_ROOT}/resources/domain_vocabulary.md`).
   Write the heading with an empty list; each source later becomes one bullet holding a path, most
   authoritative first. Do not guess the sources by
   scanning the repo; naming them is the user's job. With the list empty the commands fall back to the code, where
   model class names and field names are the vocabulary of last resort.
3. If it already exists and `## Test Hooks` holds a key the template above does not list, tell the
   user in the summary that the test hook is now `Test runner` and takes a file that follows the
   request contract in `protected/run_tests.md`. Leave the old line as it is. Then add every
   section and every key of the template above that is missing
   (for instance `Flaky test guide` under `## Test Hooks`, and `Parallel batches`, `Memory capacity`,
   `Batch memory (MB)` and `Worker memory (MB)` under `## Worktree Scripts`), using the blank
   default. Preserve every existing value, comment, and ordering.
4. Tell the user in the summary to fill in the paths and the vocabulary sources themselves.

## Step 2a: Record the plugin directory

Set `Plugin directory` under `## Plugin` to `<plugin>`. A relative `<plugin>` goes in
`.claude/sdd/config.md`. An absolute one is machine-specific: leave the key in `config.md` as it
is and write the `## Plugin` section with the absolute value to `.claude/sdd/config.local.md`,
creating that file when absent.

Done when the key holds `<plugin>` in one of the two files.

## Step 3: Update `.gitignore`

1. If `.claude/sdd/config.local.md` is not listed, add it.
2. If `.claude/worktrees/` is not listed, add it.
## Step 4: Validate the setup

1. `.claude/settings.json` is valid JSON.
2. `Skill(sdd:*)` is in `permissions.allow`, and so are the three entries from Step 1 item 2 for
   every `.sh` under `${CLAUDE_PLUGIN_ROOT}/scripts/`, plus the `python3` entry from Step 1 item 2
   for each Python script the commands call by name.
3. `Plugin directory` holds a directory that exists, and `.claude/sdd/config.md` has a
   `## Worktree Scripts` section with the `Setup script`,
   `Teardown script`, `Parallel batches`, `Memory capacity`, `Batch memory (MB)` and `Worker memory (MB)` keys (blank values are valid).
4. `.claude/sdd/config.md` has a `## Rebase Hooks` section with both `Rebase command` and
   `Front-end check` keys (blank values are valid).
5. `.claude/sdd/config.md` has a `## Design Hooks` section with a `Design check` key (a blank value
   is valid).
6. `.claude/sdd/config.md` has a `## Test Hooks` section with `Test runner`, `Pre-test rebuild`
   and `Flaky test guide` keys, and a `## Script Hooks` section with a `Python with packages` key
   (blank values are valid).
7. `.claude/sdd/config.md` has a `## Plan Review Hooks` section (an empty list is valid).
8. `.claude/sdd/config.md` has a `## Review Hooks` section with both `Comment standard` and
   `Test standard` keys (blank values are valid).
9. `.claude/sdd/config.md` has a `## Documentation Hooks` section and a `## Finish Hooks` section
   (an empty list is valid).
10. `.claude/sdd/config.md` has a `## QA Hooks` section with the keys `QA command`, `Playwright MCP`,
   `Screenshot directory`, `Port finder`, `Dev server start`, `Dev server stop`, `Branch badge`,
   `Diff scoping`, `Data helper guide`, `Screenshot prep` and `Layout regions`, a `## QA Login` section with `Admin email`, `Admin
   password` and `Base URL`, a `## QA Dev Data` section with `Content reset`, `DB drop`, `DB create`
   and `Migrate`, and a `## Testing Skills` section (blank values and an empty list are valid).
11. `.claude/sdd/config.md` has a `## Rule Files` section (an empty list is valid).
12. `.claude/sdd/config.md` has a `## Vocabulary Sources` section (an empty list is valid).
13. `.claude/sdd/config.local.md` and `.claude/worktrees/` are listed in `.gitignore`.
14. `worktree.baseRef` is present in `.claude/settings.json`, and so are the three entries from
   Step 1 item 4.
15. Report every issue found.

## Step 5: Summary and outstanding actions

Print what was done, then the outstanding actions: anything Step 4 flagged,
and each worktree setting, allow entry or ignore line that was not merged. Point the user at
`.claude/sdd/config.md` to fill in every blank key above and to list the project's Vocabulary Sources.
