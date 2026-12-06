# fls-dev init: extra steps

`<plugins>` is the directory that holds `<plugin>`.

## 1. Point at the other plugins

Under `## Plugins` in `.claude/fls-dev/config.md`, a blank key takes the value below when that
directory exists. A non-blank key stays as it is.

- `sdd directory: <plugins>/sdd`
- `ds directory: <plugins>/django-stack`
- `xpkg directory: <plugins>/extracted-packages`

List each of `sdd directory` and `ds directory` still blank as an outstanding action: "set
`<key>` in `.claude/fls-dev/config.md` to where that plugin lives". `xpkg directory` may stay
blank.

`<ds>` below is the `ds directory` value.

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
- `Comment standard: <ds>/skills/code-comments/SKILL.md`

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
- `Diff scoping: <ds>/resources/qa_diff_scoping.md`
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
