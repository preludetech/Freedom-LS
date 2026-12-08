# user-docs init: extra steps

## 1. Create the flow map

Read `Flow map` from `.claude/user-docs/config.md`, with `.claude/user-docs/config.local.md`
winning. When the file it names does not exist, create it with one heading line saying its shape
is defined in the user-docs plugin's `resources/flow_map.md`, and no flow sections. An existing
flow map is never changed.

## 2. Outstanding actions

List every blank key in `.claude/user-docs/config.md` by name, and point at
`<plugin>/resources/config_keys.md` for what each one means. Once `Playwright MCP` is set, the
project's `permissions.allow` needs an entry for that prefix so the browser tools run without a
prompt. `Role table audiences` and `Permission sources guide` are blank together in a project whose
manual carries no roles table, and are then not outstanding.

Done when the flow map file exists and every blank key is listed.
