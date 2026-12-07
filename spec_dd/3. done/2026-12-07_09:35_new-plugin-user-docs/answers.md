# Answers: new-plugin-user-docs

Asked by `/sdd:start` before the spec was written.

- Q: How should one run hold two logged-in users (e.g. learner and educator messaging), given the Playwright MCP runs `--isolated` with one browser profile so tabs share cookies? → A: Log out and log in per role, sequentially. No second MCP server, no second origin. (asked up front)
- Q: Where do personas and seed data for a flow come from, given a concrete project may have no seed commands? → A: Config points at a project-owned file mapping each flow to its seed command and personas; a flow with no entry goes to the project's data-helper agent to create the data, and the run adds the entry to the map. (asked up front)
- Q: In a concrete project run (writes to `submodules/` denied), how does an upstream (FLS) bug-fix idea reach the FLS repo? → A: Write it to the concrete project's own `spec_dd/1. next/` with an "upstream" marker; `fls-dev:update_concrete_projects`' pull-in scan carries it into FLS. No writes outside the repo. (asked up front)
- Q: As an sdd Documentation hook after a spec ships, how does it decide which manual flows the spec touched? → A: Each manual page records the URL paths / templates its flow visits in front matter; the hook matches those against the spec branch's diff and re-runs the matching flows, then lists any new flow the spec adds as a suggestion. (asked up front)
- Q: When a re-run refreshes a manual page a person has since edited by hand, what should it do? → A: Rewrite the page from the new run but keep any existing sentence that still matches the screen; the git diff shows every change for review. No marker syntax. (asked while research ran)
