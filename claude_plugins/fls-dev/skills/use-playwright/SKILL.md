---
name: use-playwright
description: Base URL and login credentials come from `## QA Login` in the sdd config. Use alongside ds:use-playwright when browsing the FreedomLS dev site.
allowed-tools: Read
---

# Use Playwright (FreedomLS overlay)

Read `Skill(ds:use-playwright)` first for the Playwright MCP mechanics. This overlay adds **only** the login-config location.

## Connection details

Wherever `ds:use-playwright` reads the project's dev-site config for the base URL and login credentials, FLS uses `## QA Login` in `.claude/sdd/config.md`, the one place the login lives (`config.local.md` never overrides it). Before logging in, run `uv run python manage.py qa_ensure_login`: it creates or restores that user on the dev site:

- **Connection Details** — read `## QA Login` (above) for the base URL and login credentials before using this skill.
- **Login Flow, step 1** — navigate to the login page (use the base URL from `## QA Login`).
- **Login Flow, step 2** — fill the form with the credentials from `## QA Login`.
