---
name: plugin-writing
description: Rules for a Claude Code plugin's structure, and the template files `/plugin-base:init` reads to initialise it. Use when creating a new plugin or cleaning up an existing one.
---

# Writing a plugin

A plugin does one job and depends on nothing but itself and `plugin-base`, which initialises it.

## One job

Build the smallest set of files that does the job. Add a command, script, config key or check only
when the job fails without it.

## Running means loaded

A plugin that is executing is installed. Its commands, skills and checks never test how Claude
Code was started or how any plugin was loaded.

## Follow conventions, never enforce them

Where the project already does something a standard way, the plugin does it that way too. If the
project lists its plugins in a script that starts Claude Code, init adds the plugin to that script.
If the project has no such script, init creates none, checks for none and asks for none.

The same holds for every project convention: follow it where it exists. Never require it, check
that it is followed, or make later work depend on it.

## Its own files

A plugin finds its own files through the `CLAUDE_PLUGIN_ROOT` variable, written `${...}` in a
command or skill. An install path is never hardcoded and never read out of another file.

## Its own config

Project values live in `.claude/<plugin>/config.md`. Machine-specific values go in
`config.local.md` beside it, which is gitignored. Each value has one home.

A plugin reaches another plugin through a key in this config or by skill name, never by path.

## Init

`/plugin-base:init <plugin>` initialises every plugin. A plugin says what it needs in files, and
ships only the ones it needs. `<name>` is the `name` in its `plugin.json`.

| File | What init does with it |
|---|---|
| `templates/settings.json` | merges it into `.claude/settings.json` |
| `templates/config.md` | creates `.claude/<name>/config.md`, or adds its missing sections and keys |
| `templates/config.local.md` | copies it to `.claude/<name>/config.local.md` when absent |
| `templates/gitignore` | adds each missing line to `.gitignore` |
| `templates/wrapper_scripts/*` | copies each to `.claude/<name>/scripts/` when absent, executable |
| `resources/init_checks.md` | follows it before anything is written |
| `resources/init_steps.md` | follows it after the merge |

- `{{plugin}}` in a template becomes the plugin's directory: relative to the project root inside
  the project, absolute outside it. A wrapper script handles both. List each script entry in
  `settings.json` by name: Claude Code does not expand `*` inside a `:*` rule.
- The merge adds what is absent and keeps what is there, so a second run changes nothing. It
  creates a missing file and stops only on a `.claude/settings.json` that is not valid JSON.
- `init_checks.md` holds every check the plugin makes, and only checks its job fails without. A
  check stops the init only when carrying on would damage the project; anything else is fixed in
  `init_steps.md` or reported at the end.
- `init_steps.md` holds what templates cannot express, such as filling another plugin's hook keys.
- What each config key means lives in one skill or resource of the plugin, and the config
  template points at it.
- A plugin's own `init` command is one line: run `/plugin-base:init ${CLAUDE_PLUGIN_ROOT}`.

## One copy

Each rule and procedure is written once. A section "shared with the other plugins, edit all
copies together" is a defect: each plugin says what it needs in its own words, briefly.

## Today's layout

Handle the layout the plugin has now. Write a migration from an older layout only when asked.

## Cleaning up an existing plugin

For every check, stop, step and file, ask in order:

1. Does the plugin's job fail without it? If not, delete it.
2. Does it name something outside the plugin: another plugin's path, a file the plugin does not
   own? Remove the dependency, or move the value into the plugin's config.
3. Is it a stop on something the plugin could create or fix? Make it create or fix it.
4. Does it require, check or depend on a project convention, such as how Claude Code is started?
   Make it follow the convention where it exists and do nothing where it does not.

Done when every remaining line passes all four.
