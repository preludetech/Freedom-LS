---
description: Document one manual flow by driving it in the browser, writing manual pages with screenshots, fixing the small bugs it meets and turning the rest into ideas
argument-hint: <flow id or description> | mode: hook <flow id> base-url=<url> [render]
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, Agent, AskUserQuestion, Skill
---

Drive one manual flow in the browser and write it up as manual pages. This command runs at
depth 0, because Step 1 spawns an agent.

## Inputs

- **Standalone:** a flow id, or a description of the flow, in `$ARGUMENTS`.
- **Hook mode:** `mode: hook`, a flow id and `base-url=<url>`. The only caller is
  `update_user_manual`. It has started the server, run the baseline seed, the flow's seed and the
  after seed, and it files the bugs and commits once for its whole run. Hook mode runs neither the
  baseline seed nor the after seed. It skips every part marked *standalone*, and ends with
  `changed: <paths>` and the bugs it recorded.
- **Render:** hook mode plus `render`, from `render_manual`. Every image the page shows is taken
  again, even on a screen that did not change.

## Config

Read `.claude/user-docs/config.md`. `.claude/user-docs/config.local.md` wins key by key. Read it
once before Step 1, then run part 1 of the `Project data` section. When the file is missing, run `/user-docs:init` first. A step that needs a
blank key ends `status: blocked · needs: <key>`. `${CLAUDE_PLUGIN_ROOT}/resources/config_keys.md`
says what each key means.

Page shapes, how to explain a choice, writing rules, multi-actor rules, index rules and the
refresh rule are in `${CLAUDE_PLUGIN_ROOT}/resources/page_standard.md`. The flow map shape is in
`${CLAUDE_PLUGIN_ROOT}/resources/flow_map.md`. Read both before Step 1.

## Project data

The `Baseline seed`, `After seed` and `Persona map` keys give a project its own data. Hook mode
runs none of the three parts below, because its caller has run them. `render_manual` and
`update_user_manual` run them at the steps their own text names.

1. **Check the project data keys.** Run this at the start of every run, before Step 1. End
   `status: blocked`, naming the key and the token or path, when any of these holds:
   - `After seed` holds a `<[A-Z_]+>` token other than `<PERSONA_MAP>` and `<FLOW_ID>`.
   - `After seed` holds `<PERSONA_MAP>` while `Persona map` is blank.
   - `<PERSONA_MAP>` or `<FLOW_ID>` is written inside single or double quotes.
   - `Persona map` is a path that does not exist.
2. **Run the baseline seed.** Blank `Baseline seed`: skip. Otherwise run it from the project
   root. A non-zero exit ends the run `status: failed · reason: Baseline seed exited <code>`.
3. **Run the after seed.** Blank `After seed`: skip. Otherwise replace `<PERSONA_MAP>` and
   `<FLOW_ID>` with values the run shell-quotes itself (single quotes, as `shlex.quote` does),
   and run it straight after the flow's seed. For a flow with `Seed: none` it runs in the seed's
   place. It runs before the `Data helper` and before any sign-in. A non-zero exit fails the flow
   as a failed seed does.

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
   small fields. Snapshot trees, page HTML and screenshot bytes stay where the tool put them.
5. **A screenshot call takes no `filename`.** A custom name lands outside `Screenshot directory`
   and the collect script cannot find it.

Run every command from the project root, non-interactively.

## Step 1: Resolve the manual flow

1. Find the flow in the effective flow map, built as the `Layering on an upstream flow map`
   section of `resources/flow_map.md` says, then with the persona map applied as its `Persona map`
   section says. Note its source and whether it is an inherited flow.
2. When it is missing, write its entry from the description in the shape
   `resources/flow_map.md` defines. Each persona's audience must be a folder listed in
   `Audiences`. Ask the owner to confirm the entry in one `AskUserQuestion`, and fix it until
   confirmed.
3. For each `Uses` line of the flow, the used flow must sit earlier in the effective flow map and
   be neither omitted nor replaced. Otherwise end `status: needs-approval`, naming the used flow.

## Step 2: Start the server (*standalone*)

1. Run `Port finder` to get a free port. Check it is digits only.
2. Run `Dev server start` with `<PORT>` and `<PROJECT_ROOT>` filled.
   Open `Base URL` with `<PORT>` filled, and confirm the app answers.
3. Run the baseline seed, as part 2 of the `Project data` section says.
4. Run the flow's seed command, unless it is `none`. Then run the after seed, as part 3 of the
   `Project data` section says.
5. Set the browser viewport to 1280x800.

## Step 2.5: Create the data the seed does not

Run in both modes. Standalone, it follows the seed and the after seed. In hook mode the caller has
already run both.

Spawn the `Data helper` agent, with the guide path from that key in its prompt, asking it to
create the data the flow's seed does not. The brief names each persona by its mapped email from
the effective flow map.

## Step 3: Drive the flow

Before the first actor, read the files `Page sources guide` points to for the flow's `Start`
path, and the files that decide what each option on those screens does. List every choice the
flow makes: the control, each option, what the option allows or prevents, and where an inherited
or default value comes from. Add to the list as the run reaches later screens. Step 5 writes the
choice sections from it.

### An inherited flow

An inherited flow was written for the upstream project. This project may have changed any of its
screens, so the upstream page tells the run where to look, never what it must find.

1. **Mark the customised screens.** A screen is **customised** when any file the page sources
   guide lists for it sits outside `Upstream path`: a template the project shadows, its own view,
   its own URL route, a swapped setting. Styling files never count. Record each customised screen
   with the project file that makes it so.
2. **Read the draft.** The draft is `<Upstream manual>/<audience folder>/<page-slug>.md` for each
   actor, when it exists. Read its choice sections and steps before driving.
3. **Drive what each screen offers.** On a customised screen, a control, step or label that differs
   from the draft is this project's design: follow the screen, and note the change for Step 5. On a
   screen that is not customised, a difference from the draft is a candidate bug.
4. **A flow that cannot start or finish here is the owner's call.** When the `Start` path is
   missing, or the screens offer no way through, stop the flow and ask the owner in one
   `AskUserQuestion`:
   - **Omit:** write an `Omit:` section for the flow into the file named by `Flow map`. Delete
     any page this manual already has for the flow, its images and its index lines.
   - **Replace:** write a `Replaces:` section the owner confirms, then document that flow.
   - **Bug:** record a candidate bug, and leave the page unwritten.

Then run a Bash-only turn:
`${CLAUDE_PLUGIN_ROOT}/scripts/collect_images.sh --set-aside <Screenshot directory> earlier-<flow id>`.
It moves captures an earlier run left into that subfolder, so this run collects only its own.

Take the actors in flow-map order. For each actor, log in as the persona, then reach the flow's
`Start` path, or the screen the previous actor left, through the navigation from the screen the
persona lands on: that navigation is the page's first step. An actor with a `Uses` entry instead
reaches the used flow's `ends_on` screen by that flow's route, capturing nothing on the way. That
route is the page's first step, a linked step, and the run goes on from that screen. When the used
flow has no page yet, end `status: blocked`, naming it. Then perform the steps. To switch actors, sign out
through the UI, then sign in as the next persona, in the same browser context.

An actor whose persona has `none` for email and password works outside the browser, and gets a
settings page (`resources/page_standard.md`, "Settings page shape"). Read its settings from the
source files and the project's authoring docs: for each one, its type, what it does, its default
when left out, and the values the project's validator accepts. Check each limit against the
validator's source, or by running the validator where it changes no shared data. List what each
setting changes on screen for the other actors; while driving their parts, capture each such
screen that their own steps do not already show, as an extra numbered capture on this actor's
stem. Skip the collect script after this actor's own part.

For each browser step:

1. Apply `Screenshot prep`.
2. Wait for a selector that proves the screen is ready.
3. Take a `browser_snapshot`. Outline the control the step acts on by its ref, with a fixed 3px
   outline, through the browser's evaluate tool. Outline the whole area that responds: when a
   card or row is the link, outline the card or row. Note any control inside it that goes
   somewhere else.
4. Screenshot the ref of the container the step concerns. A page's first step, or a step with no
   fitting container, gets a viewport screenshot. A step where nothing changes may skip it,
   except under `render` when the page already shows an image for it.
5. Remove the outline.

Note each visited URL path, with ids written as `<id>`, and the step numbers that have a capture.

A step whose result differs from what the flow expects, an error page or a server error is a
candidate bug. Record each one as it happens: the step, the acting persona, the expected result,
the actual result and the step's capture. The step's own capture is the evidence: take no extra
screenshot for a bug.

After each actor's part, run a Bash-only turn: `${CLAUDE_PLUGIN_ROOT}/scripts/collect_images.sh`
with `Screenshot directory`, `<Manual directory>/images`, the stem `<audience folder>-<page-slug>`
and the step numbers that have a capture. That way the screenshot directory never holds two
pages' captures. Record each bug's evidence as the collected image path.

When a bug stopped the flow during the actor's part, run
`collect_images.sh --set-aside <Screenshot directory> bugs-<flow id>` in place of the collect, and
record each bug's evidence as its file in that subfolder.

## Step 4: Compress the images

Run `Image compressor` with `<KB>` set to `Image size limit (KB)` and `<DIR>` set to
`<Manual directory>/images`. Delete the image of any step a refreshed page no longer has.

## Step 5: Write each manual page

For each actor, write `<Manual directory>/<audience folder>/<page-slug>.md` by
`resources/page_standard.md`. Fill `source_files` from `Page sources guide`, and `captured` from
`git rev-parse --short HEAD`. Follow the refresh rule when the page exists.

For an inherited flow, start from the draft. The refresh rule decides what stays: keep each
sentence that still matches what this run saw, and rewrite the rest from the run. Then:

- Put this project's `Vocabulary` terms in place of the upstream ones.
- Link only within this manual. Point a link into `Upstream manual` at this manual's page for the
  same flow, or drop it.
- Take every image from this run. An upstream image is never copied.
- Set `upstream_flow` to the flow id.
- A concept page the flow names starts from `<Upstream manual>/reference/<page-slug>.md` the same
  way.

Write each choice section from the Step 3 list. Every option a step names has its explanation
above the steps, and every example value is marked as an example. A settings page writes its
settings table from the same list.

Write an orientation sentence in the step that first brings the reader to each screen. On a page
whose audience folder is in `Role table audiences`, write the roles table from the file
`Permission sources guide` names, and add each file it was read from to `source_files`. A blank
`Permission sources guide` ends `status: blocked · needs: Permission sources guide`. Set `ends_on`
on a page other flows name under `Uses`. Apply the repeat-or-link rule: a route the run is about
to write that a shared page holds becomes a linked step, wherever it sits in the steps.

Where the page standard asks for a diagram, invoke `Skill(<Diagram skill>)` and save the diagram
under the diagram file name the standard gives. With `Diagram skill` blank, write the process as a
numbered list instead.

Write or refresh each concept page the flow's `Concepts` line names, from the source files and
the project's existing documentation on the subject. A subject the page standard sends to a
concept page that the flow map does not name yet gets a `Concepts` entry and a page. A concept
page goes in `<Manual directory>/reference/`. Its `audience` names every audience whose pages
link it or whose readers make the choices it explains; add this flow's audiences to an existing
page's list.

Create `<Manual directory>/index.md`, `<Manual directory>/reference/index.md` and the `index.md`
of every audience in `Audiences`, where missing. Then list each page by the index rules: a
concept page in `reference/index.md` and under `## Reference` in each audience index it names,
and every page in `index.md` under its flow's `Topic`, a multi-part flow as a numbered sequence.

A bug that stops the flow leaves that page unwritten, or unchanged on a refresh.

## Step 6: Check other pages

For each other manual page whose `url_paths` lists a path this run visited, compare its steps and
images for that screen with what the run saw. Refresh what is out of date under the refresh rule.

When this run changed a shared page's `ends_on`, edit the linked step on each page that links it
so it names the new value. Those pages are not re-run.

## Step 7: Fix the small bugs and write up the rest (*standalone*)

1. Read `Bug classification`, when it is set. Ask the owner in a single `AskUserQuestion` batch
   about each bug whose classification or expected behaviour the code cannot settle.
2. Fix each small bug now. A bug is small when all of these hold:
   - its fix lands on this project's side, never under `Upstream path`
   - it has one cause, and its fix can be stated in one sentence
   - the fix touches a handful of files, needs no migration and no new dependency, and asks for
     no decision about how the product should behave

   On `Base branch`, follow the file `Hotfix command` names once per small bug, with the bug's
   observed result, expected result and reproduction steps as its argument. A bug that command
   stops on without a commit stays open.

   On any other branch, the branch's own work fixes it. With a `todo-path` from the caller, add
   `- [ ] Fix the manual bug: <observed result> (<flow id>)` to it by following the file
   `Todo helper` names; a blank `Todo helper` writes the line into `<todo-path>` directly. With
   no `todo-path`, the bug stays open.

   When a fixed bug stopped the flow, its page is unwritten: tell the owner to run
   `/user-docs:document_flow <flow id>` again. A blank `Hotfix command` fixes nothing, and every
   bug stays open.
3. Write every bug still open into an idea, whether or not it stopped the flow:
   - **No `Upstream path`:** one idea, `<Idea folder>/user-manual-bugs-<flow id>-<date>/idea.md`.
   - **With `Upstream path`:** at most two ideas, one per side as `Bug classification` decides:
     `<Idea folder>/user-manual-bugs-<flow id>-<date>-upstream/idea.md` and
     `<Idea folder>/user-manual-bugs-<flow id>-<date>-project/idea.md`.

   `<date>` is today as `YYYY-MM-DD`, so each day's run has its own idea. When the idea exists, add
   the new bugs to it and keep the bugs already in it.

Each idea follows the file named by `Idea standard`:

- It records the observed behaviour and the reproduction steps, and leaves the fix to whoever
  picks the idea up.
- Before an evidence line goes into an idea, redact any value on a line matching
  `KEY|SECRET|TOKEN|PASSWORD|DATABASE_URL`.
- An upstream idea's first line after its `# title` reads `Fix in: upstream (<Upstream name>)`.
- The run never writes under `Upstream path`.

## Step 8: Check the manual and commit

1. Run `${CLAUDE_PLUGIN_ROOT}/scripts/check_manual.sh <Manual directory>` followed by one
   `--role-table-audience "<folder>"` per `Role table audiences` entry, and none when the key is
   blank. Fix every line it prints, and run it again until it prints nothing. An image no page
   links is deleted by name. In `render` mode, fix only the lines that name a page or image this
   flow wrote; `render_manual` Step 5 fixes the rest.

The rest is *standalone*:

2. Stop the server with `Dev server stop`, with `<PORT>` and `<PROJECT_ROOT>` filled.
3. Stage the manual changes, the flow map and any ideas, each by exact path.
4. Commit the staged paths through `Commit command`. A blank `Commit command` leaves them staged:
   tell the owner which paths are staged and that they need to commit.
