We need to make user-manual docs. These would be standard markdown files and should include pictures. Pictures should be taken using playwright.

We will document one feature / user flow at a time.
One manual document can refer to others. A user might need to follow a different document first, or list related documents.

We need to write this for simplicity, for a non-technical end user.

We might need to demonstrate how different users interact with each other. Messaging should show the experience of staff members and  educator staff.

While generating the doc: Use playwright to actually execute the flow. If any bugs are found then flag those. They will need to be fixed. Ask questions if needed then make a single spec/idea to fix the bugs.

This might be executed in concrete implementations. If bugs are found then the fix either needs to happen on FLS, or in the concrete project. In this case make at most 2 spec/ideas. One for FLS fixes and one for concrete fixes.

If you visit pages that have already been documented in the manual and things in other documents are out of date then update the other pages.

Organise like this:

docs/
   user_manual/
      images/ all the images
      index.md
      subfolders_as_needed
## What is settled

- **One spec.** The owner chose not to cut this. The plugin, the multi-user flows, the bug ideas
  and the documentation hook all ship in one SDD run.
- **A new generic plugin**, `user-docs`, beside `sdd`, `ds` and `productivity` in
  `claude_plugins/`. It carries no FLS name, path, role or value. Project values come through
  `.claude/user-docs/config.md`, which `fls-dev:init` fills for FLS and concrete projects, following
  the precedent where `fls-dev:init` fills the `sdd` hook keys. It gets its own portability test
  modelled on `tests/test_sdd_portability.py`, and CLAUDE.md's "Plugins" section lists it.
- **One run documents one flow.** A command takes a flow, starts its own dev server, drives the flow
  in the Playwright MCP, takes the screenshots and writes the page. It reuses what `sdd:do_qa`
  already provides through config hooks: port finder, dev server start and stop, screenshot prep and
  `sdd:qa-data-helper` for missing data.
- **Layout.** `docs/user_manual/index.md` is the entry page. Pages sit in one subfolder per role
  (learner, educator, admin in FLS words, supplied by config) with an index per role. Every image
  goes in `docs/user_manual/images/`. Links are relative. Each image stays under the 1024 KB
  pre-commit limit.
- **Page shape**, for a non-technical reader: a task title ("How to …"), one line on what the reader
  achieves, who it is for, **Before you start** linking prerequisite pages, numbered steps with one
  action and one screenshot each, the result, and **Related pages**. UI labels appear in bold,
  exactly as on screen.
- **Several users in one flow** (messaging between a learner and educator staff): one page per
  role, in the order things happen. Each page says which part of the flow it is and links the
  others, and every screenshot caption names the acting user.
- **Pages stay consistent.** When a run visits a page another manual page already shows, and that
  page is out of date, the run updates it.
- **Bugs.** A run that hits a bug flags it, asks the owner what it needs to, and writes one bug-fix
  idea in `spec_dd/1. next/`. In a concrete project it writes at most two: one for FLS fixes and
  one for concrete-project fixes. It uses the classification `fls-dev:update_concrete_projects`
  already applies, where an FLS code bug is an FLS fix and the project's own code, template override
  or theme is a project fix. The generic plugin names these two sides "upstream" and "this
  project", and config supplies the names. A run never writes inside the concrete project's
  `submodules/`, which its settings deny.
- **Concrete projects document the whole product** as that deployment shows it: every flow its
  users meet, with its own theme in the screenshots. A concrete manual does not depend on the FLS
  manual.
- **Upkeep.** The plugin becomes an sdd Documentation hook, like `Product docs`. After a spec ships,
  the hook re-runs the flows that spec touched and refreshes their pages.
- **Pilot.** The spec proves the command on one single-user FLS learner flow and on messaging
  between a learner and an educator. Running it on the rest of the manual happens later, outside SDD.

## Open until the spec

- How one run holds two logged-in users. The Playwright MCP runs `--isolated` with one browser
  profile, so tabs share cookies. The options are to log out and back in, to use a second origin
  (`localhost` beside `127.0.0.1`, which host-based site lookup may break), or to declare a second
  MCP server. `research_existing_tooling.md` sets out all three, and none has been tested.
- Which personas and seed data each flow uses. FLS has per-feature `qa_create_*` commands, for
  example `qa_create_direct_messaging_scenario`. A concrete project may have none, so the plugin
  has to manage without a seed command for a flow.
- How an FLS bug-fix idea found in a concrete run reaches the FLS repo, given that writes to
  `submodules/` are denied there.
- How the hook decides which flows a spec touched.

## Out of scope

- A published help site. The manual is markdown in the repo.
- Product docs (`docs/product/`), which serve evaluators and keep their own command.

## Resources

- `research_existing_tooling.md`: Playwright, QA and seed tooling to reuse, the multi-user options
  and candidate flows by role.
- `research_plugin_and_concrete.md`: plugin wiring, portability, the generic and overlay split,
  the concrete project's setup and the bug classification table.
- `research_comparable_systems.md`: page template, screenshot and plain-language conventions. Its
  URLs were not fetched in this session, so check them before quoting.
