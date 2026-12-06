# fls-dev init: extra steps

`<plugins>` is the directory that holds `<plugin>`.

## 1. Install the wrapper scripts

For each file in `<plugin>/templates/wrapper_scripts/` with no file of that name in
`.claude/fls-dev/scripts/`: copy it there, replace `__PLUGINS_ROOT__`, and `chmod +x`. A script
already there stays as it is.

A wrapper finds the plugin at `<project root>/<PLUGINS_ROOT>/claude_plugins/fls-dev`.
`__PLUGINS_ROOT__` becomes `<plugin>` with that trailing `claude_plugins/fls-dev` removed, or `.`
when nothing is left. For a plugin installed anywhere else, set `PLUGIN_DIR` in each new wrapper
to `<plugin>` instead.

Done when every template has a script of its name in `.claude/fls-dev/scripts/`.

## 2. Fill the sdd hooks

`fls-dev` supplies the FreedomLS values for the hook keys in `.claude/sdd/config.md`. Without that
file, list "run `/sdd:init`, then `/fls-dev:init` again" as an outstanding action and skip this
step.

A blank key takes the value below. An empty list takes the bullets below, in this order. A
non-blank key and a non-empty list stay exactly as they are.

`## Design Hooks`

- `Design check: <plugin>/commands/protected/design_check.md`

`## Plan Review Hooks`

- `Structure: <plugin>/resources/plan_review_structure.md`
- `FLS threats: <plugin>/resources/plan_review_fls_threats.md`

`## Review Hooks`

- `Test standard: <plugin>/skills/testing/SKILL.md`
- `Comment standard: <plugins>/django-stack/skills/code-comments/SKILL.md`

`## Documentation Hooks`, skill names that `/sdd:document` invokes with the `Skill` tool

- `App map: ds:app_map`
- `Upgrade notes: fls-dev:update_upgrade_notes`
- `Product docs: fls-dev:update_product_docs`
- `Course-author plugin: fls-dev:update_claude_plugin_fls_content`

`## QA Hooks`

- `QA command: sdd:do_qa`
- `Playwright MCP: mcp__plugin_ds_playwright__`
- `Screenshot directory: qa-screenshots`
- `Port finder: .claude/ds/scripts/find_available_port.sh`
- `Dev server start:` set to `uv run --directory <PROJECT_ROOT> python manage.py runserver <PORT>`
- `Dev server stop: .claude/ds/scripts/kill_runserver.sh <PORT>`
- `Branch badge: debug-branch-badge`
- `Diff scoping: <plugins>/django-stack/resources/qa_diff_scoping.md`
- `Data helper guide: <plugin>/resources/qa_data_helper.md`
- `Screenshot prep: if #djDebugToolbar is visible, click #djHideToolBarButton so the Django debug toolbar collapses to its tab`
- `Layout regions: {"header": "#interface-main > div:first-of-type", "content": "#interface-main > :not(div:first-of-type)", "sidebar": "dialog.side-panel-dialog"}`

`## QA Login` and `## QA Dev Data`, the dev defaults; `Content reset` has none and stays blank

- `Admin email: demodev@email.com`
- `Admin password: demodev@email.com  # pragma: allowlist secret`
- `Base URL: http://127.0.0.1:8000`
- `DB drop: .claude/fls-dev/scripts/dev_db_delete.sh`
- `DB create: .claude/fls-dev/scripts/dev_db_init.sh`
- `Migrate: uv run python manage.py migrate`

`## Testing Skills`

- `ds:testing`
- `fls-dev:testing`
- `ds:playwright-tests`
- `fls-dev:playwright-tests`

Done when each key and list above holds that value or the one it already had.
