# user-docs config

Per-project values for the `user-docs` plugin. A `config.local.md` beside this file wins over it, key by key.
A command that needs a blank key ends `status: blocked` and names the key.

## Manual

Root directory of the manual, for example `docs/user_manual`.
- Manual directory:

Path of the flow map, the file listing each manual flow's seed and actors.
- Flow map: .claude/user-docs/flows.md

The branch a change's diff is taken against.
- Base branch:

Paths of the project's user-facing term lists, comma-separated. Pages use these terms.
- Vocabulary:

## Audiences

One line per audience as `- <folder> | <reader-facing name> | <description>`. The folder holds that audience's pages and index.

## Browser and server

Tool-name prefix of the browser MCP, for example the part before the tool name.
- Playwright MCP:

Directory where that MCP writes screenshots, relative to the project root.
- Screenshot directory:

Command that prints one free port.
- Port finder:

Command that starts the dev server in the background. Use `<PORT>` and `<PROJECT_ROOT>` as placeholders.
- Dev server start:

Command that stops the dev server. Use `<PORT>` and `<PROJECT_ROOT>` as placeholders.
- Dev server stop:

Address the browser opens, with `<PORT>` as the placeholder for the free port.
- Base URL:

What to hide before each capture, such as development-only overlays.
- Screenshot prep:

## Images

Command that shrinks images over the limit in a directory. Use `<KB>` for the limit and `<DIR>` for the directory. It may save a file under a new extension.
- Image compressor:

Hard limit per image, in kilobytes.
- Image size limit (KB):

## Project guides

Agent that creates test data, then the path of the guide to pass it, as `<agent name> | <guide path>`.
- Data helper:

Path of a project file that explains how to find the source files that render a URL path.
- Page sources guide:

## Commits and ideas

Command that commits the staged paths. Blank: a run stages exact paths and tells the owner to commit.
- Commit command:

Directory where bug ideas go.
- Idea folder:

Path of the file that defines the format of a bug idea.
- Idea standard:

## Upstream

Name of the vendored upstream project. Blank when the project vendors none.
- Upstream name:

Path of the vendored upstream project, relative to the project root. Blank when the project vendors none.
- Upstream path:

Path of a project file that says which side a bug's fix lands on. Blank when there is no upstream.
- Bug classification:
