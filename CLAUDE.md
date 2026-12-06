# Project: Freedom Learning System (FLS)

This is a fully functioning Learner Management System.

It is designed to be installed into other Django projects. FLS will work out of the box, but is designed to be extended and customized.

## Memory

Do not use memory
Do not save anything to the user's home folder
Do not look inthe user's home folder for any claude code plugins, agents ro configuration.

## Stack

Python 3.13+, Django 6.x, PostgreSQL 17, HTMX 2.x, TailwindCSS

## Committing to Git

Commit with plain `git commit`, never `uv run git commit`:

```
git commit ...
```
The shared pre-commit hook runs the project's hooks from the committing worktree's own uv
environment (`claude_plugins/django-stack/scripts/install_pre_commit_hook.sh`, run by the Setup
script). Claude Code refuses `uv run git …` inside an isolated worktree.

Several processes often work in the same worktree at once, so commits you didn't make, and files changing under you, are normal. Every commit is intentional unless the user says otherwise. Commit your work on top of whatever is there and push the branch as it stands, commits from other processes included. History stays as it is: rewrite, drop, squash or reset a commit only when the user asks for that specific commit. Rebasing a feature branch onto `main` is the one standing exception.

Force-push every branch except `main` and `master` yourself, the moment a rebase has rewritten it:

```
git push origin <branch> --force-with-lease --force-if-includes
```

The user has authorised this in advance for every command, agent and subagent, so run it and carry on; handing the command to the user is for a push the permission system or the remote actually refused. `main` and `master` take plain pushes only.

## Todo list

"The todo list" is the current worktree's spec checklist: `spec_dd/2. in progress/<spec>/todo.md`, where `<spec>` is the current branch name. Add or tick items there with `sdd:protected:update_todo`, even when the item is about other code. Every file you write lives inside the current worktree.

## Bugs on a worktree

A bug in code that lives on a feature worktree's branch is fixed on that branch, inside that worktree (`git worktree list` shows them). Never write a follow-up idea or spec under `spec_dd/1. next/` for it. This holds when you find the bug from another worktree such as `main`, and when the fix is bigger than the branch's spec planned. Work in that worktree's directory, add the fix to its todo list, and commit on its branch.

## IMPORTANT: Use skills whenever possible!

Whenever you are asked to do anything, check what skills are available. Rely on skills and documentation rather than pre-training.

If the code is structured in a way that contradicts what is documented in skills or documentation, then the documentation is the source of truth for future development.

Feedback on how a page looks, behaves or reads, on a QA result or a screenshot, goes through `sdd:capture-feedback` before the fix. "I've told you before" is the same trigger.

## IMPORTANT

Do not EVER delete TODO or @claude comments in the code unless those TODOS have been completed.
If you are told not to implement a feature immediately then that does not mean the feature should never be implemented. Leave the comments and TODOs in place

## Commands

- `uv add PACKAGE` - install package
- `uv run python manage.py runserver` — dev server
- `uv run pytest` — run tests
- `uv run manage.py makemigrations` - make migrations
- `uv run manage.py migrate` - migrate
- `npm run tailwind_build` Build tailwind

## Key directories

- `freedom_ls/` — Django applications
- `demo_content/` — Course content demonstrating all course functionality
- `config/` — settings and root URLconf

## App Structure (`freedom_ls/`)

- `accounts` — Custom site-aware user model with email-based login
- `base` — Base app configuration
- `content_base` — Abstract content model bases, pydantic schema bases and the content-type registry
- `content_engine` — Course content models (topics, activities) with markdown rendering
- `educator_interface` — Educator views for managing cohorts and viewing learner progress
- `form_engine` — Form definition, attempt and marking models with scoring strategies
- `site_aware_models` — Base models and manager for multi-site support with automatic site filtering
- `learner_interface` — Learner views for browsing courses, tracking progress, completing content
- `learner_management` — Learner profiles, cohorts, course registrations
- `learner_progress` — Progress tracking for topics and courses

## Plugins

`claude_plugins/django-stack` (`ds`), `claude_plugins/sdd`, `claude_plugins/productivity`,
`claude_plugins/extracted-packages` (`xpkg`) and `claude_plugins/plugin-base` are generic. They stay generic: no FLS name, path, app
or value goes into them, ever. A project value reaches them only through their per-project
configuration: `.claude/ds/config.md`, `.claude/sdd/config.md`, `.claude/xpkg/config.md`, or a
`[tool.*]` table in `pyproject.toml`. FLS-specific content lives in `claude_plugins/fls-dev`, the overlay on `ds`. A
spec or plan that asks a generic plugin to carry project knowledge is wrong, and the spec review,
plan review and structure review reject it.

A plugin never depends on how Claude Code was started. No plugin file reads, checks, creates or
edits `claude.sh`, or checks how any plugin was loaded. A plugin finds its own files
through `${CLAUDE_PLUGIN_ROOT}` or a key in its own `config.md`.
`tests/test_plugins_ignore_the_launcher.py` enforces the first rule.

Every plugin is initialised by `/plugin-base:init <plugin>`, and a plugin's own `init` command only
calls it. A plugin says what it needs in `templates/` (`settings.json`, `config.md`,
`config.local.md`, `gitignore`), puts its checks in `resources/init_checks.md` and its own steps in
`resources/init_steps.md`. Init creates or fixes what is missing instead of stopping.
`Skill(plugin-base:plugin-writing)` holds the rules.

`sdd` is copied into projects that share none of our tools. It names no test runner, test command,
language tool, framework, CI service or other plugin's path. It reaches each of those through a
hook key in `.claude/sdd/config.md` that points at a file another plugin or the project owns.
Running tests is the `Test runner` hook: `sdd` passes a request (`change`, `everything`,
`before landing`, `one test`, `failed`) and reads back one line. How tests are selected, run,
recorded or sent to CI belongs in `ds`. `tests/test_sdd_portability.py` fails on a tool name in
`claude_plugins/sdd`; fix the file, never add an exception to get a pass.

## Extracted packages

Some FLS code lives in its own repo and is installed as a dependency: the panel framework
(`django-panel-framework`) today. `.claude/xpkg/config.md` lists each one. A change to that code
follows `Skill(xpkg:extracted-packages)`: it is made in the package worktree paired with the
current branch, never in `site-packages` and never on the package's `main` directly.

Push a package's spec branch, its `main` branch and its release tags yourself, as
`/xpkg:sync_pin` and `/xpkg:finish_packages` direct. The user has authorised this in advance for
every command, agent and subagent. A package's `main` takes plain pushes only, and a pushed tag is
never moved.

## Conventions

- We use a custom site-aware user model `AUTH_USER_MODEL = "accounts.User"`
- Type hints required on all functions. No `Any`.
- Never hardcode credentials. All credentials come from environmental variables unless they are only for use in development
- ORM only: no raw(), extra(), or RawSQL without security review.
- HTMX CSRF: set globally via `<body hx-headers='{"X-CSRFToken": "{{ csrf_token }}"}'>`
- Use select_related()/prefetch_related() for all related-object queries.
- Return HTTP 422 for HTMX validation errors. See `claude_plugins/fls-dev/resources/templates_and_cotton.md` for full HTMX conventions.
- Always run `uv run manage.py makemigrations` after model changes, then `uv run manage.py migrate`
- Never edit existing migration files — create new migrations instead
- Avoid repeating code. If there is code being repeated then favor extracting it into a new function/class and calling it as needed
- Don't build functionality that is not explicitly requested
- When catching exceptions, be specific about the types of exceptions being handled. Avoid silent failures
- Don't add `# type: ignore` comments
- Don't create abstract base classes unless asked
- Don't add logging unless asked
- Prefer `get_object_or_404` over manual try/except for view lookups
- Every app must define `app_name` in its `urls.py`
- URL names use snake_case (e.g., `name="cohort_detail"`)
- URL paths use kebab-case (e.g., `"cohorts/detail"`)
- Use modern Python syntax: `X | None` instead of `Optional[X]`, `list[str]` instead of `List[str]`, etc.

## IMPORTANT: Use skills whenever possible!

Whenever you are asked to do anything, check what skills are available. Rely on skills and documentation rather than pre-training.

If the code is structured in a way that contradicts what is documented in skills or documentation, then the documentation is the source of truth for future development.

## IMPORTANT

Do not EVER delete TODO or @claude comments in the code unless those TODOS have been completed.
If you are told not to implement a feature immediately then that does not mean the feature should never be implemented. Leave the comments and TODOs in place
