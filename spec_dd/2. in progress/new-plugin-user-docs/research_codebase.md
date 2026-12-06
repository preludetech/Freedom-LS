# Research: what the codebase touches, reuses and conflicts with

Paths are relative to the repo root. It adds to the other research files and does not repeat them.

## 1. `sdd:do_qa` (`claude_plugins/sdd/commands/do_qa.md`)

- **Config keys it reads.** `## QA Hooks`, `## QA Login`, `## QA Dev Data` and `## Rule Files` of `.claude/sdd/config.md` (`config.local.md` wins). The QA Hooks keys are:
  - `QA command`, `Playwright MCP`, `Screenshot directory`, `Port finder`, `Dev server start`, `Dev server stop`
  - `Branch badge`, `Diff scoping`, `Data helper guide`, `Screenshot prep`, `Layout regions`
  - A blank `Playwright MCP`, `Port finder`, `Dev server start` or `Dev server stop` ends the run `blocked`.
  - `Dev server start` carries the placeholders `<PORT>` and `<PROJECT_ROOT>`.
- **Reusable by reference (config-only, no copying).**
  - Steps 3 and 4: find a port, start the server (a solo, backgrounded call), check the branch badge. Step 14 stops the server.
  - Step 5: log in with `## QA Login`. That section holds only `Admin email`, `Admin password` and `Base URL`, so there is no persona or role notion. The user-docs plugin needs its own persona and login source, and `## QA Login` cannot hold several users.
  - `sdd:qa-data-helper` and `claude_plugins/sdd/resources/do_qa_test_data.md` (Rule 2).
  - `Screenshot prep`.
  - `claude_plugins/sdd/resources/do_qa_layout_review.md`, read before the first screenshot.
- **Rules to copy as text.** The rules are numbered inside `do_qa.md` and cannot be imported from another command. Anything the new command shares has to be restated or moved into `sdd/resources/`.
  - Rule 1 (use only the `Playwright MCP` prefix).
  - Rule 3 (batching: Bash and Playwright never in one turn, a solo server start, a solo `Agent` spawn, no `cd`, non-interactive commands).
  - Rule 4 (pass paths, not payloads).
  - Rule 6 (never touch `main`).
- **Do not reuse.** Its steps would fight a documentation run:
  - Step 0 rebase.
  - Step 1 `qa_cleanup.sh`, which wipes `qa_report.md` and `screenshots/`.
  - Step 2 diff-scoping.
  - Steps 6 to 9, the smoke gate and the three viewports. A manual wants desktop only.
  - Steps 12 to 13, the report and `qa-bugfixer`. A doc run flags bugs and never fixes them.
  - Steps 15 to 17, the todo tick and commit. The doc run writes its own commit.
- **Screenshot flow.**
  - Screenshots land in `qa-screenshots/` at the project root. This path is the `Screenshot directory` value, fixed when the Playwright MCP server launches.
  - `claude_plugins/sdd/scripts/qa_collect_screenshots.sh "<spec-dir>" <dir>` moves them into a spec dir. A doc run must collect into `docs/user_manual/images/` or move them itself. A script call for it must be added to `.claude/settings.json`, whose allowlist has an entry for each script spelling (lines 114 to 142, in three forms: `Bash(x)`, `Bash(bash x)` and `Bash(./x)`).
  - `do_qa` never passes `filename` to a screenshot. A manual needs descriptive file names such as `learner_dashboard.png`. Either a rename step is needed after the collect, or the one-flow command has to be allowed to pass `filename` and then do its own collect. This contradicts the do_qa Step 7 rule that a custom `filename` lands outside the `Screenshot directory`.
- **Precedent for a command that follows `do_qa` in "hook mode".** `claude_plugins/fls-dev/commands/update_product_docs.md` Step 4 reuses QA screenshots from `spec_dd/.../screenshots/`, copies (never moves) them and renames them. It has its own dev-server and capture fallback that hardcodes `.claude/ds/scripts/find_available_port.sh` and `kill_runserver.sh`. It is fls-dev, so that is legal there. The generic plugin must read those from the QA Hooks keys instead.

## 2. Documentation hooks and how a hook is invoked

- `.claude/sdd/config.md` `## Documentation Hooks` is a list of `<label>: <skill>` bullets. The current list is:
  - `App map: ds:app_map`
  - `Upgrade notes: fls-dev:update_upgrade_notes`
  - `Product docs: fls-dev:update_product_docs`
  - `Course-author plugin: fls-dev:update_claude_plugin_fls_content`
- Invocation, from `claude_plugins/sdd/commands/document.md` Step 2:
  - A non-empty list in `config.local.md` replaces the whole list.
  - Each skill is called with the `Skill` tool and `args: "spec-dir=<spec-dir> todo-path=<todo-path> mode: hook"`.
  - A hook ends by committing its own work, by a final line `changed: <path> …` (the mechanic then stages exactly those paths), by `status: needs-approval` with a reason, or by `status: failed`. A failed hook does not stop the run.
- So the user-docs hook is a plugin command named `user-docs:<name>`, for example `user-docs:update_user_manual`. It must accept `spec-dir=`, `todo-path=` and `mode: hook`, and end in one of those outcomes.
- **What the hook can read to choose flows.** It reads the spec and plan in `<spec-dir>`. Changed files come from `git diff main...HEAD --name-only`, as in `do_qa` Step 2.
- **Manual pages carry their own front-matter** (URL paths and templates, per answers.md), matched against the spec diff. That is new surface, and no existing file does it.
- The sdd todo checklist template names `/sdd:document` and `/sdd:make_pr_quickly`, and Step 2b of `document.md` reads items between them. Check whether a per-hook todo line needs to exist (`document.md` lines 36 to 40).
- **Hook mode runs at depth 0 inside `/sdd:document`.** A hook that drives the browser must follow Rule 3 above. `allowed-tools` for the new command needs `mcp__plugin_ds_playwright__*` or a generic form, as `update_product_docs.md` has in its frontmatter (`mcp__playwright__*, mcp__plugin_ds_playwright__*`). The generic plugin cannot name `mcp__plugin_ds_...` (see the portability test, section 4).

## 3. `fls-dev:init` Step 8 and 8b (`claude_plugins/fls-dev/commands/init.md` lines 303 to 360)

- Step 8 sets a single sdd key (`Design check`) to `<PLUGINS_ROOT>/claude_plugins/fls-dev/commands/protected/design_check.md`, only when blank. `PLUGINS_ROOT` is `.` or a prefix, and there is no `./` prefix when it is `.`. If `.claude/sdd/config.md` is missing it lists "run `/sdd:init`, then `/fls-dev:init` again" as an outstanding action.
- Step 8b fills sections of `.claude/sdd/config.md`:
  - It writes the Plan Review, Review and Documentation hook lists **only when the list is empty**. This leaves an existing project's hook list alone, so a new `User manual: user-docs:…` bullet will not appear in a project whose `## Documentation Hooks` already has entries. Step 8b needs an "add this bullet when absent" rule, or the spec has to accept that existing projects add it by hand.
  - It fills each blank QA Hooks key with FLS defaults.
  - Hook values are skill names for Documentation Hooks and paths for the rest.
- It also sets `.claude/sdd/config.md` keys from `.claude/fls-dev/config.md` sections.
- **There is no precedent for creating another plugin's own config file.** The idea says `.claude/user-docs/config.md` is filled by `fls-dev:init`. The closest cases are `.claude/fls-dev/config.md`, created from `${CLAUDE_PLUGIN_ROOT}/templates/config.md` (Step 3), and `.claude/ds/` wrappers relocated in Step 2. So the user-docs plugin needs its own `templates/config.md` and its own `init` command in the pattern of `sdd:init` or `ds:init`. `fls-dev:init` writes the FLS values (roles, personas, seed command, flow map path) into it. The checklist in init.md (lines 377 to 415, items numbered, items 12 and 13 on sdd keys) needs new items for the user-docs config.
- `claude.sh` (repo root, lines 12 to 16) has one `--plugin-dir "$SCRIPT_DIR/$PLUGINS_ROOT/claude_plugins/<name>"` line per plugin: django-stack, fls-dev, sdd, turn-progress, productivity. The header says each plugin's init adds its own line. The new plugin needs a line, and the FLS `claude.sh` is generated by the `ds` init, so a user-docs init (or `fls-dev:init`) has to add it.
- `.claude/settings.json` (lines 183 to 188) has `enabledPlugins`: `ds`, `fls-dev`, `sdd`, `productivity`. It also has `Skill(sdd:*)` and `Skill(productivity:*)` allows (lines 52 to 53). The new plugin needs `"user-docs": true` and `Skill(user-docs:*)`. Its scripts need `Bash(claude_plugins/user-docs/scripts/…)` entries in all three spellings. The settings deny rules for `submodules/` are in the same file. `claude_plugins/productivity/.claude-plugin/plugin.json` is the plugin manifest pattern to copy.
- `CLAUDE.md` "Plugins" names the generic plugins: `claude_plugins/django-stack` (`ds`), `claude_plugins/sdd` and `claude_plugins/productivity`. Add `user-docs` there. The text says `sdd` "names no test runner…". Decide whether user-docs shares sdd's strictness.

## 4. `tests/test_sdd_portability.py` (structure to copy)

- It has a `pytestmark = pytest.mark.dev_tooling` marker, and `SDD = REPO_ROOT / "claude_plugins/sdd"`.
- `TEXT_SUFFIXES` is a set of suffixes. `BANNED` is a dict mapping a label to a compiled regex. `EXCEPTIONS: dict[str, str]` is empty.
- Functions: `banned_names`, `sdd_text_files` (skips `__pycache__`), `files_naming_a_tool`.
- Tests: no file names a tool, and every exception still names a tool. Two parametrized tests prove the patterns catch a tool name and let neutral wording through.
- For the new test, copy it as `tests/test_user_docs_portability.py` with `USER_DOCS = REPO_ROOT / "claude_plugins/user-docs"`.
- **Banned patterns that must change.**
  - `"another plugin's path"` is `claude_plugins/(?!sdd\b)[\w-]+`. For user-docs it must be `(?!user-docs\b)`.
  - The `"another plugin's skill"` regex `\b(?:ds|fls-dev):[a-z]` also needs `sdd:`, if user-docs may not name `sdd:do_qa`. Note the conflict. The idea says the plugin reuses `sdd:qa-data-helper`. A reference to another plugin by name is a portability break under the sdd test's rule. Either user-docs is allowed to depend on `sdd` (an explicit, tested exception: allow `sdd:` and `claude_plugins/sdd`), or it reaches those through config hooks (`Data helper guide`, `QA command`). Decide that in the spec.
  - Other bans can stay: pytest, uv, manage.py, django, ruff, mypy, xdist, pyproject, GitHub Actions, node id, test tier.
  - Add `FLS` and `freedom_ls` or `Freedom` (case-sensitive word) as a ban, because the plugin must carry no FLS name, path, role or value. Do not add role words (`learner`, `educator`, `admin`) as a regex, or the layout examples in the plugin docs would fail. Use placeholders there.
- The `mcp__plugin_(?!sdd_)\w+` ban means user-docs cannot write `mcp__plugin_ds_playwright__` in `allowed-tools`. The `Playwright MCP` key (QA Hooks) is a prefix, but frontmatter `allowed-tools` is static. How does `do_qa.md` get away with it? It uses `mcp__playwright__*`, which is the plain form and passes the regex. The new plugin must use the same `mcp__playwright__*` form, and then check the permission allowlist in `.claude/settings.json` line 48, which lists only `mcp__plugin_ds_playwright__*`.

## 5. Pull-in scan (`claude_plugins/fls-dev/commands/update_concrete_projects.md` lines 339 to 373)

- **What it reads.** One `sdd:sdd-worker` per project reads the project's `apps/`, `templates/`, `config/`, `pyproject.toml` and `spec_dd/fls_integration/declined_pull_ins.md`. It never reads `submodules/`, `spec_dd/for_freedom_ls/` or environment files named `.env*`.
- **Would an upstream idea in a concrete project's `spec_dd/1. next/` be found?** No.
  - `spec_dd/` (other than `fls_integration/declined_pull_ins.md`) is not in the read set.
  - It scans code for candidates the project should give to FLS. It does not scan specs or ideas.
  - Output is at most ten cards, with a code-shape (project paths, FLS app, size S/M/L, "would the project delete its copy").
- **The path `spec_dd/for_freedom_ls/` is already named.** It is a never-read set entry, and it appears in this one file only (a grep over the repo, `spec_dd/3*` excluded). So it looks like a folder the project may use for ideas for FLS. Nothing else documents it. It is not a reliable "upstream" convention, because it is only a never-read entry. It would be a natural landing place for "upstream" ideas, but the scan deliberately avoids it. This is the reverse of what answers.md wants. The pull-in scan has to be changed to read `spec_dd/for_freedom_ls/*/idea.md` (or a marker on ideas in `spec_dd/1. next/`) in a new, separate worker step or a separate section.
- **What would need changing.**
  - Add a new scan section (or an extension to the pull-in worker): read idea files marked upstream in the concrete project. Pick one location and drop the other from the never-read list. A marker in `1. next/` front-matter is the form answers.md names.
  - A new card type for it. The existing cards require code paths, a general-ness argument and a size, none of which fit an idea.
  - Options and answers. Option 1 ("Write an FLS idea") copies the card into `spec_dd/1. next/<slug>/idea.md` on FLS `main` with the commit subject `idea: <slug> (pull-in from <project>)`. For an upstream idea it would copy the idea text. Option 2 (declined list) is keyed by path. The `Already in FLS` check works on project paths, so it needs to key on the idea slug.
  - Mark the source idea as handed over. Something has to stop it appearing on every run (a marker, a deletion, or a line in `declined_pull_ins.md`).
  - Rules about text from a concrete project (the "restated as written" bullet at line 350) apply. Idea text is untrusted input. Neither the idea nor the plugin command text lines up with that rule file as written, so check it.
  - Step 5 item 0 applies the answers, and the integration report's section 7 lists them. Both need an idea-handover line.
- **Related.** `claude_plugins/fls-dev/resources/concrete_spec_integration.md` covers integration cells, and line 268 of `update_concrete_projects.md` is a bug classification table (FLS fix versus project fix). The "Large fix" path (line 321) writes `spec_dd/1. next/<slug>/idea.md` straight on FLS `main` and pushes. That is the existing route for an FLS-side idea written by FLS tooling. A user-docs run inside a concrete project cannot do that because its settings deny `submodules/` and it works in the project.

## 6. `claude_plugins/sdd/resources/idea_standard.md`

- It is 17 lines. An idea holds what is being done, why and what is settled. It never holds implementation checklists, helper names, env-var schemes, migration steps or file-by-file work lists. Line numbers on undisputed claims are banned too.
- The bug ideas this plugin writes must follow this file: a plugin command cannot name a generic location for it. The generic user-docs plugin needs a config key for the idea standard path (an sdd path in sdd-using projects, so the key points at a file another plugin owns), and a key for the idea folder (`spec_dd/1. next/` in sdd projects).
- The ideas also need the bug facts: the page, the steps to reproduce, the screenshot paths and who was logged in. The idea standard allows facts and rejects fixes lists, so the command should record observed behaviour only.

## 7. Screenshots and the 1024 KB limit

- Hook: `.pre-commit-config.yaml` line 18, the `check-added-large-files` hook from `pre-commit-hooks` v6.0.0, `args: ['--maxkb=1024']`. It runs on staged files, any path (only `.test_durations` is excluded). So `docs/user_manual/images/*.png` is covered.
- `claude_plugins/sdd/scripts/compress_screenshots.sh` is a wrapper. It sets `CLAUDE_PROJECT_DIR` from `git rev-parse --show-toplevel` and runs `python_with.sh pillow compress_screenshots.py [--max-kb N] [--quality N] [DIR]`. The DIR default is `spec_dd/`. DIR must be inside the project root.
- Contradiction. `update_product_docs.md` 4d says `compress_screenshots.py` "only scans `spec_dd/`". But `do_qa.md` Step 11 says the script takes an optional directory argument, and project-root mode passes one. The wrapper header agrees (default `spec_dd/`, DIR accepted). So `docs/user_manual/images` can be passed as DIR, and `update_product_docs.md` 4d is stale on this point. Check `compress_screenshots.py` itself before relying on it. Whether it converts PNG to JPG matters here, because a manual's markdown links would break (`do_qa` collects whatever name results). Flag this.
- `.claude/settings.json` lines 117, 128 and 137 allow the three spellings of `compress_screenshots.sh`. A user-docs call needs no new entry if it calls the sdd script (a cross-plugin call, see section 4). Otherwise it needs its own script and entries.
- A `Screenshot prep` instruction hides the Django debug toolbar. A manual wants that applied to each shot too.

## 8. `freedom_ls/qa_helpers/management/commands/qa_create_direct_messaging_scenario.py`

- Command: `uv run python manage.py qa_create_direct_messaging_scenario [--site-name DemoDev]`, with `djclick`.
- Personas (the password is the email, each with a verified primary `EmailAddress`): `l1@qa.test` Lena, `l2`, `l3`, `b1`, `s1`, `gone`, `edu@qa.test` Eve, `edu2`, `viewer`, `south.admin`, `org.admin@qa.test`.
  - Roles: `edu` is `cohort_admin` on Cohort A, `viewer` is `cohort_viewer`, and `org.admin` is `organisation_admin` on Northside.
- Messaging pilot fit: Eve (educator) and Lena (learner) already have a 35-message conversation, so the seeded inbox has unread rows and 35 messages. The learner-started messaging config is reset to closed, so Lena cannot start a conversation. The doc for "a learner starts a conversation" needs a config step first (`OrganisationMessagingConfig` and friends are deleted by `_reset_messaging_config`). Check what a fresh page shows. The learner's reply to Eve fits the seed as it is.
- The seed needs the demo course `functionality-demo-course-parts` (`COURSE_SLUG`). It raises `ClickException` "run content_save first" if absent. It is idempotent, but each run re-aims message times and **deletes** other conversations of the personas, role assignments and notifications of those personas. A doc run must not run it twice mid-flow.
- Persona `Eve Educator` and the email domain `@qa.test` are literal data, not placeholders. The first names are visible in screenshots (Lena, Eve), which a manual wants stable. The seed is the natural flow-map seed command for this flow.
- Not every flow has a seed. `claude_plugins/fls-dev/resources/qa_data_helper.md` is the `Data helper guide`, the fallback (agent `sdd:qa-data-helper`).
- Siblings in `freedom_ls/qa_helpers/management/commands/` such as `qa_create_cohort_administration_scenario` and `qa_create_organisation_scenarios` export `_ensure_*` helpers the messaging command imports, so the command family is internally reused. Check what else is present before the flow map is written.

## 9. Logout and log in in FLS (for sequential multi-user)

- The URL name is `account_logout` (allauth). It is not defined in the FLS `urls.py` files, and there is no `LOGOUT_REDIRECT` setting in `config/`. A grep of `config/**/*.py` found nothing. The URL comes from allauth's urls include.
- The UI path is `freedom_ls/base/templates/partials/logout_button.html`. It is a **POST form** with `{% csrf_token %}` and a `<c-button type="submit">Sign Out</c-button>`, rendered in the header user menu (`partials/header_bar_user_menu.html` line 24, in a dropdown). A GET to the URL shows `freedom_ls/accounts/templates/account/logout.html`, a confirmation page. So the flow is: open the user menu, click **Sign Out**, then log in from the login page. A direct `browser_navigate` to the logout URL gives the confirm page, which is still one more click.
- `freedom_ls/base/templates/403.html` and `403_csrf.html` offer a link `{{ logout_url }}?next={{ login_url }}` (a GET with `next`), so the 403 path signs out through the confirm page.
- Playwright effect: cookies are shared across tabs in an `--isolated` profile, so one session at a time. Logging out and in clears the learner's session each time. Per-user state (a conversation's read markers, the unread badge) survives on the server and so the order of steps in the flow changes what the second user sees. The flow-map file needs the order.
- Also relevant: `learner_interface/templates/learner_interface/partials/presence_clock.html` shows "We'll sign you out in …" when `presence_rule.exit == "logout"`. A long manual walk could be signed out by an idle rule. Check the presence setting in dev (not examined here).

## 10. Other points a spec writer needs

- **Naming.** `docs/` is the path for generated docs. `docs/product/` exists (`update_product_docs.md`), and `docs/app_structure.md` exists. `docs/user_manual/` is new. Two screenshots folders will exist (`docs/product/screenshots/`, `docs/user_manual/images/`). A manual does not depend on product docs, and the idea puts product docs out of scope.
- **Vocabulary.** `.claude/sdd/config.md` `## Vocabulary Sources` lists `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`, `freedom_ls/*/models.py` and `docs/product/`. The user-manual writer must take UI labels from templates, and plain-language terms from the glossary, via a config key in the generic plugin (for example `Vocabulary`), since the plugin cannot name FLS paths.
- **Hook config precedence.** `config.local.md` wins over `config.md` in sdd. User-docs config should say the same for `.claude/user-docs/config.md`, or the placed values would not be overridable. Not yet specified.
- **Concrete projects.**
  - The `sdd` plugin is copied into concrete projects with their own `.claude/sdd/config.md`. `do_qa` project-root mode reads `## QA Login` from `<project-root>/.claude/sdd/config.md`. The same project-root pattern is a model for running user-docs from FLS against a concrete project.
  - A concrete project's settings deny `submodules/`, so the plugin directory must be copied into the project (like `sdd`), not read from the submodule path.
  - `update_concrete_projects.md` line 78 identifies a concrete project by `.gitmodules` entry `submodules/Freedom-LS`.
- **Theme in screenshots.** `Layout regions` and `Branch badge` are QA keys (`debug-branch-badge`, a DEBUG-only element). The badge and the Django debug toolbar will appear in screenshots unless hidden. `Screenshot prep` handles the toolbar only. Add an equivalent for the badge, or accept it.

status: ok
