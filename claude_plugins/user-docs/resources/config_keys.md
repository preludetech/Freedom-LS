# What each key in `.claude/user-docs/config.md` means

The file holds only this project's values. Readers find a value by its section and key name, so
keep those exact. A value in `.claude/user-docs/config.local.md` wins, key by key. A command that
needs a blank key ends `status: blocked` and names the key.

## Manual

- **Manual directory**: root directory of the manual, for example `docs/user_manual`.
- **Flow map**: path of the flow map, the file listing each manual flow's seed and actors. Its
  shape is in `flow_map.md` beside this file.
- **Base branch**: the branch a change's diff is taken against.
- **Vocabulary**: paths of the project's user-facing term lists, comma-separated. Pages use these
  terms.
- **Role table audiences**: comma-separated audience folders whose task pages carry a roles
  table. Blank: no page gets one.

## Audiences

One line per audience as `- <folder> | <reader-facing name> | <description>`. The folder holds
that audience's pages and index.

## Browser and server

- **Playwright MCP**: tool-name prefix of the browser MCP, the part before the tool name. The
  project's `permissions.allow` needs an entry for it so the browser tools run without a prompt.
- **Screenshot directory**: directory where that MCP writes screenshots, relative to the project
  root.
- **Port finder**: command that prints one free port.
- **Dev server start**: command that starts the dev server in the background. `<PORT>` and
  `<PROJECT_ROOT>` are placeholders.
- **Dev server stop**: command that stops the dev server. `<PORT>` and `<PROJECT_ROOT>` are
  placeholders.
- **Base URL**: address the browser opens, with `<PORT>` as the placeholder for the free port.
- **Screenshot prep**: what to hide before each capture, such as development-only overlays.

## Images

- **Image compressor**: command that shrinks images over the limit in a directory. `<KB>` is the
  limit and `<DIR>` the directory. It may save a file under a new extension.
- **Image size limit (KB)**: hard limit per image, in kilobytes.

## Project guides

- **Data helper**: agent that creates test data, then the path of the guide to pass it, as
  `<agent name> | <guide path>`.
- **Page sources guide**: path of a project file that explains how to find the source files that
  render a URL path.
- **Permission sources guide**: path of a project file that says, for a screen or action, which
  roles can use it and their limits. It also names the permission source files, the concept page
  that explains the roles, and the page that gives a role. Blank while `Role table audiences` is
  set: a run ends `status: blocked · needs: Permission sources guide`.

## Commits and ideas

- **Commit command**: command that commits the staged paths. Blank: a run stages exact paths and
  tells the owner to commit.
- **Todo helper**: path of the file a run follows to add a line to the todo list it is given.
  Blank: the run writes the line into that todo list itself.
- **Hotfix command**: path of the file a run follows to fix one small bug it met, test it and
  commit it on `Base branch`. The run passes the bug's observed result, expected result and
  reproduction steps. Blank: every bug goes into an idea.
- **Idea folder**: directory where bug ideas go.
- **Idea standard**: path of the file that defines the format of a bug idea.

## Diagrams

- **Diagram skill**: name of the skill that draws a diagram file, such as `drawio:drawio-diagrams`.
  Pages get diagrams where the page standard asks for one, and the skill applies the project's
  own theme. Blank: pages explain those processes as numbered lists instead.

## Project data

An absent key line reads as blank, so a config that predates this section needs no change.

- **Baseline seed**: command that builds the project's data. A run executes it once, before any
  flow's seed, from the project root. It must be safe to re-run. Blank: no baseline step.
- **After seed**: command run after every flow's seed, and for a flow whose seed is `none` too.
  It must be safe to re-run, including when a user it renames to already exists from an earlier
  flow. `<PERSONA_MAP>` is the `Persona map` path and `<FLOW_ID>` is the flow's id. Write each
  bare, never inside quotes, because the run quotes the value itself. The command reads the map
  by the parse rule in `flow_map.md`, dropping each line's trailing `  # ...` comment before it
  splits the fields. Blank: no after-seed step.
- **Persona map**: path of the project's persona map, whose shape is in `flow_map.md` beside this
  file. It replaces a persona's email, password and display name in the effective flow map. Its
  passwords are throwaway values for development only, so the file may be committed. Blank:
  personas are used as the flow map gives them.

## Upstream

All five stay blank when the project vendors no upstream project.

- **Upstream name**: name of the vendored upstream project.
- **Upstream path**: path of the vendored upstream project, relative to the project root.
- **Bug classification**: path of a project file that says which side a bug's fix lands on.
- **Upstream flow map**: path of the upstream project's flow map. The project's own flow map
  layers on top of it, as `flow_map.md` beside this file says.
- **Upstream manual**: path of the upstream project's manual directory. An inherited flow's page
  starts from the upstream page of the same audience folder and slug.
