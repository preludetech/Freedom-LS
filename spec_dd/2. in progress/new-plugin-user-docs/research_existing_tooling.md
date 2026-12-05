# Research: existing tooling the user-docs plugin can reuse

Repo-only findings; nothing web-sourced. Paths from the project root.

## 1. Playwright by Claude today (`sdd:do_qa`)

- The Playwright MCP server is declared in `claude_plugins/django-stack/.mcp.json`. It runs `@playwright/mcp@0.0.83` with `--headless --isolated --output-dir ${CLAUDE_PROJECT_DIR}/qa-screenshots --image-responses omit --caps testing --idle-timeout 600000`. Tools are named `mcp__plugin_ds_playwright__*` (`.claude/sdd/config.md`, `Playwright MCP`).
- `claude_plugins/sdd/commands/do_qa.md` already does the following, driven by `.claude/sdd/config.md` hooks:
  - Port finder: `.claude/ds/scripts/find_available_port.sh`.
  - Dev server start: `uv run --directory <PROJECT_ROOT> python manage.py runserver <PORT>`, backgrounded.
  - Dev server stop: `.claude/ds/scripts/kill_runserver.sh <PORT>`.
  - Branch badge check (`debug-branch-badge`), to catch port collisions.
  - Login with `## QA Login`: `demodev@email.com`, password the same, on the DemoDev site. This is one admin user only.
  - Screenshot prep: collapse the Django debug toolbar (`#djHideToolBarButton`).
  - Screenshot collection: `claude_plugins/sdd/scripts/qa_collect_screenshots.sh` moves PNGs out of `qa-screenshots/`.
  - Screenshot compression: `compress_screenshots.sh`, which scans `spec_dd/` only.
  - Layout checks: `claude_plugins/sdd/resources/do_qa_layout_review.md`.
  - Smoke gate, a structured JSONL scratch file, a report worker and a bug-fix loop.
- `do_qa` rules to copy:
  - Never pass `filename` to `browser_take_screenshot`, because it lands outside `qa-screenshots/`.
  - Drive the MCP by hand; do not write scripts.
  - No Bash in the same turn as a Playwright call.
  - Start your own server on your own port.
  - Fix broken data yourself.
- `do_qa` has a `project-root:` mode that runs a plan against a concrete project's server. Login comes from `<project-root>/.claude/sdd/config.md`, bugs are only filed (never fixed), and `.sdd-work/` is used for scratch. This matches the idea's "concrete implementation" case.
- `sdd:qa-data-helper` (`claude_plugins/sdd/agents/qa-data-helper.md`) creates or resets dev data. It reads `claude_plugins/fls-dev/resources/qa_data_helper.md`:
  - Factories first (factory_boy).
  - New commands go in `freedom_ls/qa_helpers/management/commands/`.
  - Data must belong to the Site being browsed.
  - Its report lists credentials (simple passwords), entities, relationships and URL paths.
- Free: server lifecycle, one admin login, screenshots with prep, data creation by agent, a bug list. **Not free**: a screenshot step that targets one element or crops, per-role logins, a doc writer, cross-doc links, or any "write for non-technical users" voice. `do_qa` screenshots are QA evidence in `spec_dd/<spec>/screenshots/`, not doc assets.

## 2. How `docs/product/screenshots/*.png` are made (about 60 files)

- `claude_plugins/fls-dev/commands/update_product_docs.md`, Step 4:
  - 4b: reuse `/sdd:do_qa` screenshots from `spec_dd/2. in progress/<feature>/screenshots/` and copy them in under a role-prefixed name (`learner_*`, `educator_*`, `admin_*`, `cohort_report_*`). No server is started if QA images suffice.
  - 4c: for gaps only, start a dev server and capture with Playwright MCP at desktop size on the **DemoDev** site and demo content. Missing data goes to `sdd:qa-data-helper`.
  - 4d: every image must be under the 1024 KB pre-commit limit. `compress_screenshots.py` does not scan `docs/`, so oversize files are re-captured smaller or downscaled by hand.
  - 4e: reference them as `![](screenshots/<file>.png)`.
- No standalone script exists. Screenshots are by-products of QA.
- Related commands that mention screenshots: `claude_plugins/fls-dev/commands/sales_feature_doc.md` and `update_concrete_projects.md`.

## 3. Multiple users

- Existing seed commands (all in `freedom_ls/qa_helpers/management/commands/`, plus `freedom_ls/dev_tools/management/commands/create_demo_data.py`):
  - `create_demo_data`: DemoDev and other sites. Admin is `<sitename>@email.com`, learners are `<prefix>_s<i>@email.com`, password equals email, email verified. Marked dev-only, loopback sites.
  - `qa_create_direct_messaging_scenario`: the closest fit for the messaging example. It creates personas on DemoDev, Northside and Southside:
    - `l1@qa.test`, `l2@qa.test`, `l3@qa.test`: learners in Cohort A.
    - `edu`: cohort_admin on Cohort A.
    - `edu2`: cohort_admin on Cohort B.
    - `viewer`: cohort_viewer.
    - `org.admin`: organisation_admin on Northside.
    - `south.admin`: organisation_admin on Southside.
    - Seeded conversations exist, including 35 messages between edu and l1, and unread state. Idempotent; password equals email.
  - `qa_create_permissions_scenario`, `qa_create_organisations`, `qa_create_organisation_scenarios`, `qa_create_single_org_educator`, `qa_create_educator_interface_seed`, `qa_create_learner_administration_scenario`, `qa_create_cohort_administration_scenario`, `qa_create_course_player_learner`, `qa_create_report_course` and many more, each seeding one feature's personas.
  - `demo_content/` is course content (loaded by the content CLI), not users.
- Ideas still unbuilt: `spec_dd/1. next/demo-cohorts-seed-command/idea.md` (generic demo cohorts and learners) and `spec_dd/1. next/dev-site-bootstrap-command/idea.md` (Site for `FORCE_SITE_NAME` plus a verified dev superuser). Both come from First-Class-LMS (`apps/project_setup/management/commands/`) and are aimed at concrete projects. A concrete project has no `qa_helpers` guarantee, so the plugin must tolerate "no seed command for this flow".
- No single "one user per role" seed exists. Personas are per-feature, so the plugin would pick or create per-flow personas through `sdd:qa-data-helper` or a project hook.
- Two sessions at once: the MCP is launched `--isolated`, which gives one in-memory browser profile per server process. All tabs in it share cookies, so tabs cannot hold two logins on the same host.
  - Workable options, **not verified here**:
    1. Log out and log in per role: sequential, always works, and fine for "learner sends, then educator replies" flows.
    2. Use two origins for the same server (`127.0.0.1:<PORT>` and `localhost:<PORT>`). Cookies are host-scoped, so each origin keeps its own session. This could break if the site lookup is host-based (multi-site; see the `forced-site-name-for-host-based-site-lookup` idea), so test it.
    3. Declare a second Playwright MCP server in the plugin's `.mcp.json` (as `ds` does), giving a separate browser per role. This needs a distinct tool prefix and a second `--output-dir`.
  - Hook-key style config in `.claude/sdd/config.md` is the existing way to supply the prefix.

## 4. Candidate manual topics, from `docs/product/README.md`

- **Anonymous / learner** (`learner-experience.md`, `authentication.md`, `learner-tracking.md`, `notifications.md`, `messaging.md`):
  - Sign up and verify email, log in, reset password.
  - Browse the catalogue and a course page; enrol or apply (with application status).
  - Express interest in a coming-soon course.
  - Dashboard and resume.
  - Take a course: topics, multi-page forms, quizzes with feedback and attempt limits, deadlines.
  - Notification bell.
  - Messaging an educator.
  - Legal consent.
- **Educator, cohort admin / viewer** (`educator-interface.md`, `reports.md`):
  - Educator panel and dashboard.
  - Cohort overview and learner page.
  - Messages tab: reply to a learner.
  - Add or remove learners, bulk actions, CSV import.
  - Register a cohort for a course.
  - Generate and download the cohort PDF report.
  - Read the History.
- **Organisation admin**:
  - Staff section: add or deactivate staff, assign roles.
  - Switch organisation.
  - Audit log.
  - Read other educators' conversations (audited).
  - Create, edit and deactivate cohorts.
- **Site admin / operator** (`admin-interface.md`, `referral-codes.md`, `signup-attribution.md`, `hr-attributes.md`, `registration-rules.md`, `webhooks.md`): Django admin tasks, referral codes, HR attributes, registration rules with preview, webhooks, API keys, outgoing email. These are the most technical. `content-editing-workflow.md` covers course authoring by git and CLI (not browser).
- Multi-user flows: messaging (learner and educator, plus org-admin audit read), registration notifications, application review, cohort registration then learner sees the course.

## 5. Existing docs versus a user manual

- `docs/product/*` is for evaluators, operators and integrators. It states what is built, operational or not built, is not a how-to, and carries a roadmap. Screenshots are illustrations of features.
- `docs/how tos/*` (`landing-pages.md`, `google-analytics-and-ads.md`, `meta-and-tiktok-pixels.md`, `theme-fls.md`, `custom-content-widgets.md`) are for operators and developers.
- `docs/sales/features.md` is marketing. `docs/api.md`, `docs/app_conventions.md` and `docs/app_structure.md` are developer reference.
- Nothing is task-based for end users. A user manual would be per-flow and step-by-step in plain language. It would link prerequisites and related docs, use role-based screenshots with annotations of what to click, and omit status labels and security detail. It would also be generated by running the flow, which makes it a bug-finding pass.
- Where it would live and who owns it is open. `docs/product/` is the evaluator set, and the plugin must stay generic (no FLS paths in `claude_plugins/sdd`, `ds` or `productivity`). Output dir, screenshot dir, login personas and seed commands must come from a per-project config, as `.claude/sdd/config.md` hooks do. An FLS overlay in `fls-dev` would hold the FLS-specific values.
- Screenshot size: reuse the 1024 KB limit and the compression approach; `compress_screenshots.sh` does not scan `docs/`.

## Gaps the plugin must build

- Per-flow orchestration: run a flow, write the markdown, and record bugs.
- Role-based login and multi-user strategy, including how to log out and in.
- A bug list that ends in at most two ideas (FLS and concrete project).
- A doc index and cross-links.
- Plain-language style rules.
- Element-level screenshot and annotation conventions.

status: ok
