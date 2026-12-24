# SDD Plugin Configuration

## Plugin

- Plugin directory: /home/sheena/workspace/control_plane_plugins/plugins/sdd

## Worktree Scripts

- Setup script: .claude/fls-dev/scripts/install_dev.sh
- Teardown script: .claude/fls-dev/scripts/dev_db_delete.sh
- Parallel batches: 3
- Memory capacity: .claude/ds/scripts/run_tests.sh --capacity
- Batch memory (MB): 3584
- Worker memory (MB):

## Rebase Hooks

- Rebase command: /home/sheena/workspace/control_plane_plugins/plugins/django-stack/commands/rebase_main.md
- Front-end check: claude_plugins/fls-dev/commands/protected/frontend_check.md

## Design Hooks

- Design check: claude_plugins/fls-dev/commands/protected/design_check.md

## Mockup Hooks

- App shells: claude_plugins/fls-dev/resources/mockup_shells.md

## Test Hooks

- Test runner: /home/sheena/workspace/control_plane_plugins/plugins/django-stack/resources/test_runner.md
- Pre-test rebuild: .claude/fls-dev/scripts/prepare_landing.sh
- Flaky test guide: claude_plugins/fls-dev/resources/flaky_tests.md

## Script Hooks

- Python with packages: uv run --with {packages} python

## Spec Review Hooks

- UX practice: /home/sheena/workspace/control_plane_plugins/plugins/ux-practice/skills/ux-practice/SKILL.md

## Plan Review Hooks

- Structure: claude_plugins/fls-dev/resources/plan_review_structure.md
- FLS threats: claude_plugins/fls-dev/resources/plan_review_fls_threats.md
- Plugin portability: claude_plugins/fls-dev/resources/plan_review_plugin_portability.md
- UX practice: /home/sheena/workspace/control_plane_plugins/plugins/ux-practice/skills/ux-practice/SKILL.md
- Engineering practice: /home/sheena/workspace/control_plane_plugins/plugins/eng-practice/skills/eng-practice/SKILL.md

## Review Hooks

- Comment standard: /home/sheena/workspace/control_plane_plugins/plugins/django-stack/skills/code-comments/SKILL.md
- Test standard: claude_plugins/fls-dev/skills/testing/SKILL.md

## Documentation Hooks

- App map: ds:app_map
- Upgrade notes: fls-dev:update_upgrade_notes
- Product docs: fls-dev:update_product_docs
- Course-author plugin: fls-dev:update_claude_plugin_fls_content
- User manual: user-docs:update_user_manual

## Finish Hooks

- Package release: xpkg:finish_packages

## QA Hooks

- QA command: sdd:do_qa
- Playwright MCP: mcp__plugin_ds_playwright__
- Screenshot directory: qa-screenshots
- Port finder: .claude/ds/scripts/find_available_port.sh
- Dev server start: uv run --directory <PROJECT_ROOT> python manage.py runserver <PORT>
- Dev server stop: .claude/ds/scripts/kill_runserver.sh <PORT>
- Branch badge: debug-branch-badge
- Diff scoping: /home/sheena/workspace/control_plane_plugins/plugins/django-stack/resources/qa_diff_scoping.md
- Data helper guide: claude_plugins/fls-dev/resources/qa_data_helper.md
- Screenshot prep: if #djDebugToolbar is visible, click #djHideToolBarButton so the Django debug toolbar collapses to its tab
- Layout regions: {"header": "#interface-main > div:first-of-type", "content": "#interface-main > :not(div:first-of-type)", "sidebar": "dialog.side-panel-dialog"}

## QA Login

These are the only QA login credentials. `uv run python manage.py qa_ensure_login` creates or
restores exactly this user on the dev site, and `Login setup` below runs it before a walk logs in,
so a fresh or reset dev database logs in first time. Don't override this section in
`config.local.md`.

- Admin email: demodev@email.com
- Admin password: demodev@email.com  # pragma: allowlist secret
- Base URL: http://127.0.0.1:8000

## QA Dev Data

- Content reset: uv run python manage.py danger_content_delete --yes
- DB drop: .claude/fls-dev/scripts/dev_db_delete.sh
- DB create: .claude/fls-dev/scripts/dev_db_init.sh
- Migrate: uv run python manage.py migrate
- Login setup: uv run python manage.py qa_ensure_login

## Testing Skills

- ds:testing
- fls-dev:testing
- ds:playwright-tests
- fls-dev:playwright-tests

## Rule Files

<!-- Generic panel-framework rules (how any panel-framework page looks and behaves) live in the
     django-panel-framework package, at a path that differs per machine. Each developer's
     config.local.md replaces this section with these lines plus "Panel-framework pages, generic look
     and behaviour: <package checkout>/claude_plugins/panel-framework/resources/visual_checklist.md".
     A rule captured there is a package change: make it in the paired package worktree, as
     Skill(xpkg:extracted-packages) says, never in the FLS skill below. -->

- Brand visual system: .claude/skills/brand-guidelines/visual.md
- Panel-framework pages, FLS specifics: claude_plugins/fls-dev/skills/panel-framework/SKILL.md
- Brand voice and copy: .claude/skills/brand-guidelines/voice.md
- Educator interface pages: claude_plugins/fls-dev/skills/educator-interface/SKILL.md
- UX practice, every page: /home/sheena/workspace/control_plane_plugins/plugins/ux-practice/skills/ux-practice/SKILL.md
- Engineering practice, all code: /home/sheena/workspace/control_plane_plugins/plugins/eng-practice/skills/eng-practice/SKILL.md
- Learner interface pages: claude_plugins/fls-dev/skills/learner-interface/SKILL.md
- User manual pages: /home/sheena/workspace/control_plane_plugins/plugins/user-docs/resources/page_standard.md
- Mockups (drawio page sketches for ideas and specs): /home/sheena/workspace/control_plane_plugins/plugins/sdd/skills/mockups/SKILL.md

## Vocabulary Sources

- claude_plugins/fls-dev/skills/domain-glossary/SKILL.md
- freedom_ls/*/models.py
- docs/app_structure.md

## Specs

- Spec root: /home/sheena/workspace/control_plane/managed_projects/freedom_ls/freedom_ls/specs
