# user-docs config

Per-project values for the `user-docs` plugin. A `config.local.md` beside this file wins over it, key by key.
A command that needs a blank key ends `status: blocked` and names the key.

## Manual

Root directory of the manual, for example `docs/user_manual`.
- Manual directory: docs/user_manual

Path of the flow map, the file listing each manual flow's seed and actors.
- Flow map: .claude/user-docs/flows.md

The branch a change's diff is taken against.
- Base branch: main

Paths of the project's user-facing term lists, comma-separated. Pages use these terms.
- Vocabulary: claude_plugins/fls-dev/skills/domain-glossary/SKILL.md

Comma-separated audience folders whose task pages also show each step that looks different on a phone. Blank: no phone pass.
- Phone audiences: learner, educator

Comma-separated audience folders whose task pages carry a roles table. Blank: no page gets one.
- Role table audiences: educator

## Audiences

One line per audience as `- <folder> | <reader-facing name> | <description>`. The folder holds that audience's pages and index.
- learner | Learner | People taking courses: finding their courses, working through content, tracking progress and messaging.
- educator | Educator | Staff who run cohorts: following learners' progress, sending messages and managing registrations.
- author | Course author | People who write and publish course content: quiz settings, presence rules and publishing or retiring content.
- admin | Administrator | People who set up and look after the learning system: sites, users, content and settings.

## Browser and server

Tool-name prefix of the browser MCP, for example the part before the tool name.
- Playwright MCP: mcp__plugin_ds_playwright__

Directory where that MCP writes screenshots, relative to the project root.
- Screenshot directory: qa-screenshots

Command that prints one free port.
- Port finder: .claude/ds/scripts/find_available_port.sh

Command that starts the dev server in the background. Use `<PORT>` and `<PROJECT_ROOT>` as placeholders.
- Dev server start: uv run --directory <PROJECT_ROOT> python manage.py runserver <PORT>

Command that stops the dev server. Use `<PORT>` and `<PROJECT_ROOT>` as placeholders.
- Dev server stop: .claude/ds/scripts/kill_runserver.sh <PORT>

Address the browser opens, with `<PORT>` as the placeholder for the free port.
- Base URL: http://127.0.0.1:<PORT>

What to hide before each capture, such as development-only overlays.
- Screenshot prep: hide `#djDebug` (set its `display` to `none`), so neither the Django debug toolbar nor its collapsed DjDT tab shows; hide `#debug-branch-badge`

Command that writes one image per page of a downloaded document into the screenshot directory. Use `<FILE>` for the document and `<DIR>` for the directory. Blank: a page that tours a document ends `status: blocked`.
- Document pages command: pdftoppm -png -r 110 <FILE> <DIR>/document-page

## Images

Command that shrinks images over the limit in a directory. Use `<KB>` for the limit and `<DIR>` for the directory. It may save a file under a new extension.
- Image compressor: /home/sheena/workspace/control_plane_plugins/plugins/sdd/scripts/compress_screenshots.sh --max-kb <KB> <DIR>

Hard limit per image, in kilobytes.
- Image size limit (KB): 1024

## Project guides

Agent that creates test data, then the path of the guide to pass it, as `<agent name> | <guide path>`.
- Data helper: sdd:qa-data-helper | claude_plugins/fls-dev/resources/qa_data_helper.md

Path of a project file that explains how to find the source files that render a URL path.
- Page sources guide: claude_plugins/fls-dev/resources/user_manual_page_sources.md

Path of a project file that says, for a screen or action, which roles can use it and their limits.
- Permission sources guide: claude_plugins/fls-dev/resources/user_manual_permission_sources.md

## Commits and ideas

Command that commits the staged paths. Blank: a run stages exact paths and tells the owner to commit.
- Commit command: git commit

Path of the file a run follows to add a line to the todo list it is given. Blank: the run writes the line into that todo list itself.
- Todo helper: /home/sheena/workspace/control_plane_plugins/plugins/sdd/commands/protected/update_todo.md

Path of the file a run follows to fix one small bug it met, test it and commit it on the base branch. Blank: every bug goes into an idea.
- Hotfix command: /home/sheena/workspace/control_plane_plugins/plugins/sdd/commands/hotfix.md

Directory where bug ideas go.
- Idea folder: /home/sheena/workspace/control_plane/managed_projects/freedom_ls/freedom_ls/specs/1_next
- Idea commit command: /home/sheena/workspace/control_plane_plugins/plugins/sdd/scripts/commit_paths.sh

Path of the file that defines the format of a bug idea.
- Idea standard: /home/sheena/workspace/control_plane_plugins/plugins/sdd/resources/idea_standard.md

## Diagrams

Name of the skill that draws a diagram file. Blank: no diagrams.
- Diagram skill: drawio:drawio-diagrams

## Project data

Command that builds the project's data. A run executes it once, before any flow's seed. It must be safe to re-run. Blank: no baseline step.
- Baseline seed:

Command run after every flow's seed, and for a flow whose seed is `none` too. It must be safe to re-run. Use `<PERSONA_MAP>` and `<FLOW_ID>` as placeholders, written bare, never inside quotes. Blank: no after-seed step.
- After seed: uv run python manage.py qa_apply_persona_map <PERSONA_MAP>

Name of the organisation the manual shows wherever a screen or document carries the using organisation's branding, then how the data gets it, as `<name> | <how a seed creates or selects it>`. Blank: a page that shows such branding ends `status: blocked`.
- Example organisation: Your Brand | a flow's seed calls `ensure_your_brand_organisation` (freedom_ls/qa_helpers/your_brand.py), as `qa_create_question_access_scenario --organisation-slug your-brand` does; the Data helper puts other flows' branded data in that organisation, and gives it the `your-brand-*.png` logos in `freedom_ls/qa_helpers/fixtures/` where a flow needs them already set; the demo organisations (Harbour College, Northwind Logistics) get theirs from `freedom_ls/dev_tools/fixtures/` (`harbour-college-*.png`, `northwind-logistics-*.png`)

Path of the project's persona map, which replaces personas' emails, passwords and display names in the effective flow map. Blank: personas are used as the flow map gives them.
- Persona map: .claude/user-docs/personas.md

## Upstream

Name of the vendored upstream project. Blank when the project vendors none.
- Upstream name:

Path of the vendored upstream project, relative to the project root. Blank when the project vendors none.
- Upstream path:

Path of a project file that says which side a bug's fix lands on. Blank when there is no upstream.
- Bug classification:

Path of the upstream project's flow map. Blank when there is no upstream.
- Upstream flow map:

Path of the upstream project's manual directory. Blank when there is no upstream.
- Upstream manual:
