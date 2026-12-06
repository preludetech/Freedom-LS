# user-docs init: extra steps

## 1. Create the flow map

Read `Flow map` from `.claude/user-docs/config.md`, with `.claude/user-docs/config.local.md`
winning. When the file it names does not exist, create it with one heading line that points at
`<plugin>/resources/flow_map.md`, and no flow sections. An existing flow map is never changed.

## 2. Outstanding actions

List every blank key in `.claude/user-docs/config.md` by name. Say that the project's own config
step fills them, and that it must also add a `permissions.allow` entry for the `Playwright MCP`
prefix so the browser tools run without a prompt.

Done when the flow map file exists and every blank key is listed.
