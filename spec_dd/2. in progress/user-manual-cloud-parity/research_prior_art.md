# Research: prior art for user-manual-cloud-parity

Scope: what FLS and First-Class-LMS have already tried for a concrete project's manual on its own data, and what others report. No shell was available, so `git log` was not read. History is read from spec files, config and source only. Commit SHAs below come from files, not from `git log`.

## 1. Here (FLS)

### The plugin and manual were built in two specs, neither covers project data

- `spec_dd/3. done/2026-12-07_09:35_new-plugin-user-docs/` built the plugin and manual. `spec_dd/3. done/2026-12-08_22:19_improve-user-docs-plugin/` (FLS commit `2ce7834c7` closed it out) reworked it. Its `research_prior_art.md` records the earlier decisions.
- Both set the rule that a concrete project's manual "stands alone" and links nothing in the FLS manual. A project inherits flows through the `Upstream flow map` and `upstream_flow` front matter, with sections that Override, Replace or Omit (`claude_plugins/user-docs/resources/flow_map.md`, lines 63 and 72).
- The merge rules only replace whole fields. An override with a `Seed` or a `Personas` list replaces the upstream value, and a list field replaces the whole upstream list. So the only route to project data today is the per-flow override this idea names. Nothing in either spec tried a project-wide baseline, an after-seed step or a persona map. This idea is the first attempt.
- Each flow's seed is a `qa_create_*` command, for example `qa_create_direct_messaging_scenario`, `qa_create_course_player_learner`, `qa_create_question_access_scenario` and `qa_create_quiz_declaration_scenario --extra-course-slug functionality-demo-shuffled-quiz` (`.claude/user-docs/flows.md`). Several flows use `Seed: none`.
- `document_flow.md` (line 67) and `render_manual.md` (line 40) run the flow's seed "unless it is `none`". There is no baseline step today.

### Site default `DemoDev` and `FORCE_SITE_NAME`

- `qa_create_*` seeds default to `DemoDev`. The code has the default at `--site-name` options (for example `freedom_ls/qa_helpers/management/commands/qa_create_dev_org_baseline.py:374`) and at positional site arguments (agent memory notes `qa_create_course_access_types DemoDev`, `qa_create_application_docs_scenario DemoDev`). A grep found 121 `qa_helpers` command and test files that mention `DemoDev` or `FORCE_SITE_NAME`.
- No seed resolves its default from `FORCE_SITE_NAME`. Searches of `claude_plugins/fls-dev/resources/qa_data_helper.md` and the plugin found no record of that being tried or rejected.
- The earlier `FORCE_SITE_NAME` specs are different problems. `spec_dd/3. done/2026-03-13_12:53_bug-FORCE_SITE_NAME-is-ignored-for-existing-sites/` fixed the forced site being ignored for existing Sites. Open ideas in `spec_dd/1. next/`:
  - `forced-site-name-for-host-based-site-lookup/idea.md`: make the forced site reach Django's host-based lookup. First-Class-LMS's `ForcedSiteHostMiddleware` is the reference.
  - `dev-site-bootstrap-command/idea.md`: a `make_dev_site` command that creates or renames the Site named by `FORCE_SITE_NAME`, with a duplicate-name check.
  Both are open and nothing is built. A seed default taken from `FORCE_SITE_NAME` would sit on the same setting these two touch, and would share `get_cached_site`.
- `qa_data_helper.md` ("A demo site with courses and no users", lines 23-29) is the nearest recipe: skip `create_demo_data`, get or create the `Site` with the DemoDev domain, call `ensure_demo_organisations(site)`, then run `content_save demo_content DemoDev`. It is the pattern a project baseline seed would copy, with the project's own site and content.

### Persona and seed naming in FLS

- Persona emails in the FLS flow map are demo-seed users (`demodev_s1` style names, per the First Class idea's evidence). `claude_plugins/fls-dev/resources/user_manual_page_sources.md` has no hit for `demodev_s1`, so the map is not documented there.
- The user-manual bugs ideas (`spec_dd/1. next/user-manual-bugs-*`) show a full render produces bug ideas but not data problems. None records a seed or persona override.

## 2. Here (First-Class-LMS)

### What the project has actually done

- `.claude/user-docs/config.md` sets only the standard keys. It sets `Upstream flow map: submodules/Freedom-LS/.claude/user-docs/flows.md`, `Upstream manual`, `Bug classification`, and a `Screenshot prep` that collapses the debug toolbar and hides `#debug-branch-badge`. `config.local.md` is empty.
- `.claude/user-docs/flows.md` holds only the header line. No flow is overridden or replaced. So every flow runs with the FLS seed, the FLS personas and the FLS demo data. The three new keys are the first attempt at project data, and the per-flow override route was never started.
- `docs/user_manual/` has 38 files. Its pages carry `upstream_flow:` front matter (for example `continue-a-course.md`, with `source_files` under `submodules/Freedom-LS/...`).
- First Class's own spec idea `spec_dd/1. next/user-manual-cloud-parity/idea.md` is the only manual idea in its `spec_dd`. It records the result: the render has the right theme and logo, but screenshots show "Functionality Demo - Course Parts", "Welcome back, demodev_s1" and the DjDT tab (`docs/user_manual/images/learner-continue-a-course-01.png`).

### How the render got past DemoDev (answer: it used its own Site, with seeds adapted by hand)

The manual render itself left no written record of the site handling. The closest evidence is from FLS QA runs in First-Class-LMS under `spec_dd/fls_integration/`:

- The project's dev Site is "First Class" (`config/settings_dev.py:22`, `FORCE_SITE_NAME = "First Class"`), created by `apps/project_setup/management/commands/make_dev_site.py` (renames the `127.0.0.1:8000` Site, creates a verified dev admin). `apps/project_setup/middleware.py` (`ForcedSiteHostMiddleware`, tests in `apps/project_setup/tests/test_forced_site_middleware.py`) makes the forced Site reach Django's own host lookup, so login works on any port.
- Frontend QA plans for FLS specs were "adapted" by the QA agent, not by code. `spec_dd/fls_integration/2026-10-30_17:58/.../2026-10-20_13:37_educator-interface-7-learner-administration/frontend_qa.md` (lines 41-42) says: the dev site is First Class, not DemoDev, so use that name wherever the plan says DemoDev. The 9-educator-administration plan (lines 24-25, 54-59) says the same and adds `--site-name "First Class"`.
- Two things broke on the way, both fixed by hand:
  - The FLS scenario command required a `demodev@email.com` superuser on the site and stopped with "Superuser demodev@email.com not found". The agent added that user with an inline `manage.py shell -c` and used the dev admin to log in.
  - The QA qa_report notes one default leaked: "Dee Default (default org DemoDev)". Seeds with an explicit `--site-name` still created the `demodev` default organisation, because the organisation name comes from the seed, not the Site.
- So the working method was: pass the seed's site option (or positional) explicitly, patch missing hard-coded users, and leave the persona and course names as they were. Nothing automated this. For the manual render, the same seeds with the Site passed explicitly seems the only way to get data onto "First Class". The record does not say which of the 25-odd manual flows needed it.
- The FLS integration reports for the manual work are `spec_dd/fls_integration/2026-12-07_12:27`, `2026-12-08_13:20` and `2026-12-09_05:48`. The latest says the operator handles manuals in the project, so the plugin's QA walk was skipped ("No manual in this project was regenerated or edited"). The 12-08 report records one handover to FLS (`user-manual-bugs-render-2026-12-08-upstream`, FLS commit `1177dc4d`).
- Reading these together: the render got past DemoDev by running each seed with the site set explicitly or by hand, with demo names left in the screenshots. This idea moves that handling into one baseline command.

## 3. Elsewhere

- A search for per-tenant white-label doc screenshots found no automated tool. Results were white-label documentation platforms and per-tenant branding in application UI, not generated screenshots. Docsie describes isolated branded workspaces with their own logos, colours and domains, and suggests per-client guides may include screenshots of the client's own interface, as a manual practice. https://www.docsie.io/blog/glossary/white-labeled-documentation/ and https://www.docsie.io/blog/glossary/white-label-white-label-branding/
- A Filament plugin does per-tenant branding of the UI (logo, colours, fonts) but not docs. https://filamentphp.com/plugins/ashrafic-white-label
- A post on writing docs once and branding many times is the nearest article, about single-source docs with per-brand variables. https://rhyannonjoy.github.io/fake-financial-engineering-hub/docs/blogs/writing-once-branding-many (only the search summary was seen, the page was not fetched).
- The Tallyfy audit work cited by the earlier `improve-user-docs-plugin` research supports a single captured recipe per screenshot, so a baseline seed plus map is in line with that. https://tallyfy.com/engineering-docs-screenshot-maintenance/
- Pydantic Logfire and Debbie O'Brien's Playwright MCP write-ups cover only short single-user flows on one dataset. https://pydantic.dev/articles/automating-logfire-docs.md and https://debbie.codes/blog/automate-your-screenshot-documentation-with-playwright-mcp
- No report of an agent-driven manual re-rendered on a tenant's own data and personas was found. This design is untested elsewhere as far as these searches show.

## 4. What this means for the spec

- Nothing was tried before for the baseline, after-seed or persona-map keys. The only precedent is the per-flow override route, which no project has used, and which the idea judges too heavy.
- Persona override via per-flow `Personas` replaces the whole list. A persona map must edit the list's entries in the effective flow map, so `flow_map.md` needs a rule for it (and a rule for a persona the map lists that the flow does not use).
- The `DemoDev` default in 121 `qa_helpers` files was never changed. A change to read `FORCE_SITE_NAME` touches the `--site-name`/positional defaults only, and must not change test behaviour. The evidence says the explicit site option already works, so the benefit is saving the hand adaptation.
- A seed run with `FORCE_SITE_NAME` pointing at another site still creates a DemoDev-style default organisation (`demodev`) and expects `demodev@email.com`. A baseline plus an after-seed rename is a better fit than resolving the Site alone.
- The two open FLS ideas (`forced-site-name-for-host-based-site-lookup`, `dev-site-bootstrap-command`) are what a project needs for a working dev Site. The baseline command can reasonably depend on `make_dev_site` for the Site and leave the plugin free of that.

## References

Repo: `claude_plugins/user-docs/{commands/document_flow.md,commands/render_manual.md,resources/flow_map.md}`; `claude_plugins/fls-dev/resources/qa_data_helper.md`; `.claude/user-docs/flows.md`; `spec_dd/3. done/2026-12-08_22:19_improve-user-docs-plugin/research_prior_art.md`; `spec_dd/1. next/{forced-site-name-for-host-based-site-lookup,dev-site-bootstrap-command,user-manual-bugs-render-2026-12-08-upstream}/idea.md`; `freedom_ls/qa_helpers/management/commands/qa_create_dev_org_baseline.py`. First-Class-LMS (`/home/sheena/workspace/first_class/First-Class-LMS.git/main`): `.claude/user-docs/{config.md,config.local.md,flows.md}`, `spec_dd/1. next/user-manual-cloud-parity/idea.md`, `spec_dd/fls_integration/*/integration_report.md`, the two `frontend_qa.md` files under `spec_dd/fls_integration/2026-10-30_17:58/`, `apps/project_setup/{middleware.py,management/commands/make_dev_site.py}`, `config/settings_dev.py`.

Not checked: `git log` in either repo (no shell), the contents of every `qa_create_*` seed, and the images in First Class's `docs/user_manual/images/`.

status: ok
