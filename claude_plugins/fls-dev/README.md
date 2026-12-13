# fls-dev (`fls-dev`) plugin

FreedomLS product-specific development tooling for Claude Code. Everything here is tied to how *this*
product works: multi-tenant / site-aware conventions, the custom user model, registration, markdown
content, admin, icons, brand, the FLS-specific SDD steps, and the downstream-distribution machinery.
Portable stack conventions live in the `ds` (django-stack) plugin, and the generic SDD workflow lives
in `sdd`. Where a portable skill carried an FLS-specific layer, `fls-dev` keeps a **thin overlay
skill** that references the `ds` (or `sdd`) skill and adds only the FLS delta.

Manifest name: `fls-dev`. Namespace: `/fls-dev:*`, `Skill(fls-dev:*)`. Config dir: `.claude/fls-dev/`.

## Other plugins

`fls-dev` builds on `sdd` and `ds`, and on `xpkg` in a project with extracted packages. It reaches
each one by skill or agent name, or through a key under `## Plugins` in
`.claude/fls-dev/config.md`, which `/fls-dev:init` fills. Its files write `<sdd>` and `<ds>` for
the first two values.

| Key | What reads it |
|---|---|
| `sdd directory` | The commands, for `sdd`'s helpers, resources and scripts. |
| `ds directory` | `install_dev.sh` (the pre-commit hook installer), `ds_runner.py` (the test runner) and the files that cite a `ds` resource. |
| `xpkg directory` | `rebuild_after_rebase.sh` (links paired package worktrees) and `prepare_landing.sh` (the landing pin check). Blank skips both. |

## What's inside (counted from disk)

### Skills (18)

FLS-specific: `domain-glossary`, `educator-interface`, `learner-interface`, `file-storage`, `icon-usage` (+2 resources), `markdown-content`,
`multi-tenant`, `notifications`, `registration`.

Thin overlays (reference the `ds`/`sdd` skill, add only the FLS delta): `admin-interface`, `alpine-js`,
`app-settings`, `frontend-styling`, `playwright-tests`, `template`, `testing`, `use-playwright`
(all → `ds:*`), `git-worktree-setup` (→ `sdd:git-worktree-setup`), and `panel-framework`
(FLS delta over the `panel-framework` plugin).

### Commands (9 files)

Top level: `init`, `update_claude_plugin_fls_content`, `update_concrete_projects`
(run from the FLS `main` worktree: integrates completed specs into each concrete project listed in
`.claude/fls-dev/config.local.md`), `update_product_docs`, `update_upgrade_notes`,
`sales_feature_doc` (regenerates `docs/sales/features.md`, the sales-level list of built features,
from `docs/product/`).
`concrete/`: `README`, `update_fls`.
`protected/`: `design_check`, `frontend_check` (helpers read by path, not advertised as slash commands).

The three `update_*` commands (`update_upgrade_notes`, `update_product_docs`,
`update_claude_plugin_fls_content`) run as hooks of `/sdd:document`: `## Documentation Hooks` in
`.claude/sdd/config.md` names them as skills (`fls-dev:update_upgrade_notes`, …), after
`ds:app_map`. They stay runnable alone. They produce the upgrade notes for downstream projects, the
product docs under `docs/product/`, and the sync of the course-author plugin.

`/fls-dev:init` runs `/plugin-base:init`, which merges `templates/` into the project (permissions,
the `.claude/fls-dev/` config, the `.gitignore` line) and then follows `resources/init_steps.md`:
point `.claude/fls-dev/config.md` at the other plugins and fill the hook keys in
`.claude/sdd/config.md`.

### Scripts (7)

`dev_db_delete.sh`, `dev_db_init.sh`, `install_dev.sh` — per-branch dev/test database
setup and teardown. The databases are `db_<DB_PREFIX>_<branch>` and `test_db_<DB_PREFIX>_<branch>`;
every wrapper in the project's `.claude/fls-dev/scripts/` exports `DB_PREFIX`, and the plugin's
`dev_db_init.sh` and `dev_db_delete.sh` refuse to run without it.
`rebuild_after_rebase.sh` — dependency and database rebuild after a rebase. After `uv sync` it
links paired package worktrees again.
`prepare_landing.sh` — that rebuild, then the extracted-package pin check, run with `--landing`.
`config_value.sh` — prints one key of `.claude/fls-dev/config.md`.
All of them run from the project root.
`concrete_pointer_move.sh`, `concrete_projects.sh`, `concrete_rollback.sh` — the concrete-project
integration run.

The project's `.claude/settings.json` allow-list names every script under `.claude/ds/scripts/`
and `.claude/fls-dev/scripts/` so they run prompt-free during a QA session. **Adding a script
there and listing it is equivalent to granting it prompt-free execution with arbitrary arguments
in every QA session.** Review any new script with the same care as a new allow-list entry: confirm
it validates its arguments, does not write outside the project, and does not execute its
arguments as shell code.

### Resources (20)

FLS-specific: `email_templates`, `markdown_content`, `multi_tenant`, `concrete_spec_integration`
(the per-spec integration procedure a concrete project follows; `concrete/update_fls` follows it).
Plan review briefs, reached through `## Plan Review Hooks`: `plan_review_structure`,
`plan_review_fls_threats`.
FLS delta addenda (extend the matching `ds` resource): `admin_interface` (extends `ds`'s
`admin_unfold` + `admin_guardian`, the pair FLS's config selects), `factory_boy`, `frontend_styling`,
`qa_data_helper` (the conventions `sdd:qa-data-helper` reads), `templates_and_cotton`, `testing`,
`playwright-testing`.
`init_steps` (what `/fls-dev:init` does after the template merge).
`user_manual_page_sources` (how `user-docs` finds the files that render a URL path).
`user_manual_permission_sources` (how `user-docs` finds which roles can use a screen, read through its `Permission sources guide` key).
`user_manual_bug_classification` (FLS fix or project fix, read by the integration run and by `user-docs` through its `Bug classification` key).
`mockup_shells` (the FLS page shells `sdd:mockups` draws inside, reached through `App shells`).

### Templates

`settings.json`, `config.md`, `config.local.md` and `gitignore` (merged into the project by
`/plugin-base:init`), and `wrapper_scripts/` (`dev_db_delete.sh`, `dev_db_init.sh`,
`install_dev.sh`, `prepare_landing.sh`, `rebuild_after_rebase.sh`).

## Why it works this way

Rationale cut from the prompt files an agent reads at run time.

- **Educator interface placement.** The Course registrations list is the only place an inactive
  registration is shown, so Reactivate has no other home.
- **Testing skill.**
  - Every new test directory needs an `__init__.py` because pytest runs in `prepend` import mode,
    and same-named modules in different directories collide without it.
  - The role layer of `role_based_permissions` is transparent at check time: its README says the
    role system manages what permissions a user should have, and guardian enforces them.
  - `_panel_test_tables` unblocks the database only around the schema work, because holding the
    unblock open across the `yield` would let an unmarked test write rows outside a transaction.
  - `--dist loadfile` keeps a module's tests on one worker under `-n auto`, so a module-scoped
    fixture such as the demo-content import runs once per module.
  - No FLS factory breaks the factory cross-app direction rule today and none uses the
    dotted-string form yet, so that section is new guidance rather than a description of existing
    code.
