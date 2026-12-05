---
description: Document one manual flow by driving it in the browser, writing manual pages with screenshots and turning bugs into ideas
argument-hint: <flow id or description> | mode: hook <flow id> base-url=<url>
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, Agent, AskUserQuestion
---

Drive one manual flow in the browser and write it up as manual pages. This command runs at
depth 0, so its `Agent` spawn is legal. It uses no script to drive the browser.

The browser tools are not in `allowed-tools`: the project's `permissions.allow` grants the
`Playwright MCP` prefix.

## Inputs

- **Standalone:** a flow id, or a description of the flow, in `$ARGUMENTS`.
- **Hook mode:** `mode: hook`, a flow id and `base-url=<url>`, from a caller that already started
  the server. See "Hook mode".

## Config

Read `.claude/user-docs/config.md`. `.claude/user-docs/config.local.md` wins key by key. Read it
once before Step 1. A step that needs a blank key ends `status: blocked · needs: <key>`.
When the file is missing, end `status: failed` with the reason "run `/user-docs:init`".

Page shape, writing rules, multi-actor rules, index rules and the refresh rule are in
`${CLAUDE_PLUGIN_ROOT}/resources/page_standard.md`. The flow map shape is in
`${CLAUDE_PLUGIN_ROOT}/resources/flow_map.md`. Read both before Step 1. This file does not
restate either.

## Browser rules

These hold at every step.

1. **One browser server.** Use only tools whose names start with the `Playwright MCP` value, and no
   other browser server. Only that server writes screenshots to `Screenshot directory`. If it is
   unavailable, say why, say how to fix it, and stop.
2. **Bash and browser calls never share a turn.** A turn holds Bash calls or browser calls, never
   both. A denied sibling cancels the whole batch.
3. **The server start is a solo, backgrounded call.** Issue `Dev server start` alone, run in the
   background, and wait for it before anything else. Every `Agent` spawn is also a solo call.
4. **Pass paths, never contents.** Between steps and into every spawn prompt, pass file paths and
   small fields. Never pass or replay snapshot trees, page HTML or screenshot bytes.
5. **A screenshot call takes no `filename`.** A custom name lands outside `Screenshot directory`
   and the collect script cannot find it.

Never `cd` before a command, and make every command non-interactive.

## Step 1: Resolve the manual flow

1. Find the flow in the file named by `Flow map`.
2. When it is missing, write its entry from the description in the shape
   `resources/flow_map.md` defines. Ask the owner to confirm it in one `AskUserQuestion`. Fix the
   entry until confirmed. Each persona's audience must be a folder listed in `Audiences`.
3. Spawn the `Data helper` agent as a solo call, with the guide path from that key in its prompt,
   asking it to create the data the flow's seed does not. A flow already in the map skips both
   the entry and the confirmation.

## Step 2: Start the server

Skip this step in hook mode, which uses the `base-url=` it was given.

1. Run `Port finder` to get a free port. Check it is digits only.
2. Run `Dev server start` with `<PORT>` and `<PROJECT_ROOT>` filled, as a solo background call.
   Open `Base URL` with `<PORT>` filled, and confirm the app answers.
3. Run the flow's seed command, unless it is `none`.
4. Set the browser viewport to 1280x800.

## Step 3: Drive the flow

Take the actors in flow-map order. For each actor, log in as the persona at the flow's `Start`
path, or at the screen the previous actor left, and perform the steps. To switch actors, sign out
through the UI, then sign in as the next persona. Never open a second browser context or server.

For each step:

1. Apply `Screenshot prep`.
2. Wait for a selector that proves the screen is ready.
3. Take a `browser_snapshot`. Outline the control the step acts on by its ref, with a fixed 3px
   outline, through the browser's evaluate tool.
4. Screenshot the ref of the container the step concerns. A page's first step, or a step with no
   fitting container, gets a viewport screenshot. A step where nothing changes may skip it.
5. Remove the outline.

Note each visited URL path, with ids written as `<id>`, and the step numbers that have a capture.
Record candidate bugs as "Bugs" describes, as they happen.

After each actor's part, run a Bash-only turn: `${CLAUDE_PLUGIN_ROOT}/scripts/collect_images.sh`
with `Screenshot directory`, `<Manual directory>/images`, the stem `<audience folder>-<page-slug>`
and the step numbers that have a capture. That way the screenshot directory never holds two
pages' captures.

## Step 4: Compress the images

Run `Image compressor` with `<KB>` set to `Image size limit (KB)` and `<DIR>` set to
`<Manual directory>/images`. It may save a file under a new extension: link whichever file name
resulted. Delete the image of any step a refreshed page no longer has.

## Step 5: Write each manual page

For each actor, write `<Manual directory>/<audience folder>/<page-slug>.md` by
`resources/page_standard.md`. Fill `source_files` from `Page sources guide`, and `captured` from
`git rev-parse --short HEAD`. Follow the refresh rule when the page exists.

Create `<Manual directory>/index.md`, and the `index.md` of every audience in `Audiences`, when
missing, with heading and intro only. Then add each page to its audience index and to
`index.md`.

A bug that stops the flow leaves that page unwritten, or unchanged on a refresh.

## Step 6: Check other pages

For each other manual page whose `url_paths` lists a path this run visited, compare its steps and
images for that screen with what the run saw. Refresh what is out of date under the refresh rule.

## Step 7: Handle bugs

See "Bugs" below.

## Step 8: Check the manual and commit

1. Run `${CLAUDE_PLUGIN_ROOT}/scripts/check_manual.sh` with `<Manual directory>`. Fix every line
   it prints, and run it again until it prints nothing. An image no page links is deleted by name.
2. Stop the server with `Dev server stop`, with `<PORT>` and `<PROJECT_ROOT>` filled. Skip this
   in hook mode.
3. Stage the manual changes, the flow map and any ideas, each by exact path. Never `git add .`.
4. Commit the staged paths through `Commit command`. A blank `Commit command` leaves them staged:
   tell the owner which paths are staged and that they need to commit.

## Bugs

A step whose result differs from what the flow expects, an error page or a server error is a
candidate bug. Record, per candidate: the step, the acting persona, the expected result, the
actual result and the screenshot path.

At the end, ask the owner in a single `AskUserQuestion` batch about each bug whose classification
or expected behaviour the code cannot settle. Read `Bug classification` first, when it is set.

- **No `Upstream path`:** write one idea, `<Idea folder>/user-manual-bugs-<flow id>/idea.md`.
- **With `Upstream path`:** write at most two ideas, one per side as `Bug classification`
  decides: `<Idea folder>/user-manual-bugs-<flow id>-upstream/idea.md` and
  `<Idea folder>/user-manual-bugs-<flow id>-project/idea.md`.
- Each idea follows the file named by `Idea standard`. It records the observed behaviour and
  reproduction steps, never a list of fixes.
- Before an evidence line goes into an idea, redact any value on a line matching
  `KEY|SECRET|TOKEN|PASSWORD|DATABASE_URL`.
- An upstream idea's first line after its `# title` reads `Fix in: upstream (<Upstream name>)`.
- The run never writes under `Upstream path`.
- A bug that does not stop the flow (wrong label, layout fault) goes into the idea too, and the
  page is still written.

A blank `Idea folder` or `Idea standard` ends `status: blocked · needs: <key>` when a bug has to
be written up.

## Hook mode

The caller is `update_user_manual`, the only hook-mode caller. It commits once for the whole run.
In hook mode this command:

- skips the server start and stop, and uses `base-url=`;
- writes no idea, and makes no commit;
- ends with `changed: <paths>` and its bug list, for the caller to file.
