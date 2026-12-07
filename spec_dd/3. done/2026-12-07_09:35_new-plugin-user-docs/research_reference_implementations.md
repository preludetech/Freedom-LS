# Research: reference implementations of screenshot-driven user docs

Only URLs actually fetched are cited. Several candidate URLs 404ed or returned 403 (listed at the end). Most tools found are script-based; few drive a browser by hand, so the borrowable parts are mostly conventions.

## Tools

### shot-scraper (Simon Willison, open source, Playwright-based)
- **Flows:** `shots.yml` is a list of items. Each item has `output:` and `url:`, plus `width`, `height`, `wait`, `wait_for`, `selector(s)`, `selector_all`, `padding`, `javascript:` (runs before the shot, for example to hide or reveal things), and `js_file:`. It runs with `shot-scraper multi shots.yml`.
- **Capture and storage:** one image file per item, at the `output:` path. `-n` skips existing files, and `-o` re-runs chosen outputs only. Format comes from the extension (png, jpeg, webp). `--retina` doubles the size.
- **Roles:** `shot-scraper auth <login-url> auth.json` saves one logged-in session, which is then passed with `-a auth.json`. Multiple users are not documented. The obvious reading is one auth file per account, which is unconfirmed.
- **Sync:** the YAML is the source of truth, and docs link to the output paths. Re-running regenerates the images. There is no drift detection beyond re-running.
- **Failures:** `--fail` exits non-zero on an HTTP error, and `--skip` skips those pages. A non-zero `sh:` or `python:` step stops the run. A `server:` process that dies before listening fails the run, and the tool waits up to 30 s for the URL to respond.
- **Borrow:** a per-shot spec of `output`, `wait_for` selector, `selector` crop and `padding`. Selective re-run by output name maps to "refresh the pages this spec touched". Treat a failed step as a stop, not a warning.

### WorkFlowDoc (nh0397, proof of concept)
- **Flows:** a plain-English task ("Create a new task in Asana"). No stored script. A Gemini agent picks each next step from the screenshot and DOM, in a loop of screenshot, goal check, next action, DOM snapshot, act, DOM diff.
- **Capture and storage:** `screenshot_step_N.png` plus `screenshot_final.png` in `captures/<task>/`, with a generated `documentation.html`. One persistent browser profile per app holds the login.
- **Roles:** not handled. One profile per app.
- **Sync:** none. It re-runs the task.
- **Failures:** it detects a logged-out page and waits for a human. It records prior actions and tries something different after a no-op click. It checks the goal each step to avoid stopping early. The README gives no retry policy for outright failure.
- **Borrow:** it is the closest to the hand-driven model. Useful points are the explicit "goal reached?" check each step, the no-op click detection, and one numbered screenshot per action. Its weakness is that screenshots are taken on every loop pass rather than at the moments worth documenting, so the plugin should capture only at documented steps.

### Playwright MCP, as used for docs (Debbie O'Brien article)
- **Flows:** a natural-language prompt ("go to the site, search X, screenshot"). It adds a red 3px border to each element it interacts with, through the MCP evaluate tool, before the screenshot.
- **Storage:** "descriptive filenames". The article gives no folder convention. It does not cover how the markdown is written or any pitfalls.
- **Borrow:** the highlight-before-shot trick (inject an outline style, shoot, remove it). It is usable by hand through `browser_evaluate`.

### Screenshots skill (antigravity-awesome-skills `screenshots/SKILL.md`, a generic Claude skill)
- **Flows:** the agent reads README, docs and route files, proposes a list of screenshot-worthy features, and the user confirms. Each entry has a name, a path, an optional wait selector and optional pre-capture actions. It generates a throwaway Node script, which is the opposite of the no-scripts constraint.
- **Storage:** numeric-prefixed kebab-case names such as `01-dashboard-overview.png`. Viewport 1440x900 at 2x. The script verifies the files exist afterwards. It never overwrites existing files.
- **Roles and auth:** credentials come from environment variables, a secret manager or an existing session, never from chat. It confirms login locators before submitting, and waits for an authenticated route to confirm the login worked.
- **Failures:** a troubleshooting list (page won't load, so check the dev server; login fails; element not found, so fall back to full page). Guardrails: use demo data, inspect and redact each image, check filenames stay inside the output directory, close the browser in `finally`.
- **Borrow:** the confirm-the-flow-list step, the "network idle alone does not prove ready, wait for a selector" rule, demo data only, a review pass for redaction, and verifying the login by landing on an authenticated page.

### Self-updating screenshots article (ericwoooo_kr, dev.to)
- **Flows:** a fixed sequence of authenticate, navigate to the state, wait, capture. It recommends waiting on an explicit marker such as `data-screenshot-ready`, and targeting `data-screenshot` attributes, so CSS changes do not break flows.
- **Sync:** CI on push to `main` regenerates the images and opens a PR. It suggests putting images on a separate branch to limit history churn. Doc generation always publishes the latest images (no diff). Snapshot tests that fail on pixel change are a separate tool.
- **Roles:** only "authentication state is a determinism factor". It recommends seeded fixtures, or mocking API responses with `page.route()`.
- **Failures:** 5 s waits so a broken capture fails loudly. It warns that a tool failing silently reads as a pass.
- **Borrow:** stable hooks for selectors, deterministic seed data, and "fail loudly". The image-churn warning matters here because the pre-commit limit is 1024 KB per image, and regenerated PNGs will show as changed in git.

### Playwright MCP capabilities (microsoft/playwright-mcp README)
Not a docs tool, but it is the substrate. Relevant to the open multi-user question:
- `browser_tabs` with `new` takes an `isolatedContext` name. Tabs in the same named context share cookies, and tabs in different contexts are fully isolated. This is a fourth option for two simultaneous logged-in users inside one MCP server: one named context per role. It is documented but not tested here, so check it against the version installed.
- `--isolated` keeps the profile in memory. `--storage-state` loads cookies, and `browser_storage_state` / `browser_set_storage_state` (with the `storage` capability) save and restore a login. That gives a log-in-once, restore-per-role pattern.
- `browser_find` finds an element ref by text or regex, which is cheaper than a full snapshot. `browser_snapshot` can write to a `filename`.
- `--test-id-attribute` configures which attribute counts as a test id.
- `browser_run_code_unsafe` and recording/codegen exist, but they are RCE-equivalent or script-producing, so skip them for a no-scripts plugin.

## Cross-cutting findings for a hand-driven plugin
- **Flow definition:** every scripted tool uses a declarative list (name, URL or action, wait condition, optional crop). Agent-driven ones use a plain-language goal. A hand-driven plugin can write the flow as a short numbered "flow card" (persona, seed command, steps, expected result) and then drive it.
- **Naming:** `NN-kebab-description.png` is the common convention. It orders images and survives edits.
- **Readiness:** wait on a specific element or text. Network idle is not enough.
- **Multi-role:** none of the tools found handles it well. The named-context `browser_tabs`, or storage-state save and restore per persona, are the most promising untested routes.
- **Sync:** nobody diffs the docs semantically. The practical pattern is re-run the flow, regenerate the images, and let git show what changed. Selective re-run by output name (shot-scraper `-o`) is the closest to "refresh the flows a spec touched".
- **Failures:** the good ones stop on a failed step and say so. The plugin must treat a step that does not match the expected result as a candidate bug, not silently continue. The bug report needs the step, the expected result and the actual result, ideally with the screenshot.
- **Review:** a search result and the skill both stress a human review for redaction and accuracy. The owner's step "ask questions if needed" fits this.

## Not fetched (404 or 403)
github.com/shot-scraper/shot-scraper, github.com/mxschmitt/playwright-docs-screenshots, simonwillison.net 2022/Oct/14 post, dev.to jakexkim article, npm visual-docs-playwright (403). Also seen only as search snippets and not fetched: Scribe, the claudepluginhub `app-guide-generator` skill, the mcpmarket "playwright guide generator" skill, and the agileway "generate user guide" article. They could be worth a later look.

## References
- https://github.com/simonw/shot-scraper
- https://shot-scraper.datasette.io/en/stable/multi.html
- https://shot-scraper.datasette.io/en/stable/authentication.html
- https://github.com/nh0397/WorkFlowDoc
- https://debbie.codes/blog/automate-your-screenshot-documentation-with-playwright-mcp
- https://raw.githubusercontent.com/sickn33/antigravity-awesome-skills/HEAD/skills/screenshots/SKILL.md
- https://dev.to/ericwoooo_kr/self-updating-screenshots-in-your-docs-how-to-stop-doing-it-by-hand-2bbd
- https://github.com/microsoft/playwright-mcp

status: ok
