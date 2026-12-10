# Research: reference implementations of the django-unfold dependency

Date: 2026-12-09. Topic: how other projects declare and upgrade django-unfold.

## Latest release (what the bump targets)

- PyPI shows django-unfold **0.112.0**, uploaded 2026-12-07. `requires-python >=3.13,<4.0`, `django>=5.2`; classifiers list Django 5.2, 6.0, 6.1. FLS is on Python 3.13+ and Django 6.x, so it is compatible.
- Unfold's own pyproject: `dependencies = ["django>=5.2"]`, optional extras `jsonschema` and `pygments`. Nothing else is pulled in.
- Sources: https://pypi.org/pypi/django-unfold/json, https://raw.githubusercontent.com/unfoldadmin/django-unfold/main/pyproject.toml

## Release notes seen (0.105.0 to 0.112.0 only; earlier pages not read)

From https://github.com/unfoldadmin/django-unfold/releases (summarised by the fetch tool, so treat as approximate):
- No release is labelled breaking or security.
- 0.111.0: "Dropped python 3.12", "Htmx4", many RTL fixes. Python 3.13+ is already FLS's floor.
- 0.110.1: permission fixes ("Check dataset action permissions", "Action check permission if table does not exists"), impact not described.
- 0.112.0: new sidebar rail, modeltranslation tabs. Template-level UI change.
- A web search for django-unfold advisories (CVE/GHSA) found none. The only evidence of "security fixes" is the user's belief and the 0.110.1 permission fixes. The spec should cite OSV/GitHub advisory pages if it wants to name one; not confirmed here.
- Releases 0.99 to 0.104 were not retrievable. A step-by-step changelog read for 0.87 to 0.112 is still needed (13 release pages on GitHub).
- unfoldadmin.com quickstart (https://unfoldadmin.com/docs/installation/quickstart/) and blog have no version guidance, pin advice or upgrade notes.

## Reference implementations: how they bound the version

| Project | Declaration | Style |
|---|---|---|
| unfold "turbo" starter (https://github.com/unfoldadmin/turbo, `backend/pyproject.toml`) | `"django-unfold>=0.43.0"` with `"django>=5.1"` | floor only, stale (floor far below current) |
| unfold "formula" demo | Could not fetch: `unfoldadmin/formula` returned 404 on github.com and raw (main and master). Not verified. | unknown |
| Freedom-LS (this repo) `pyproject.toml:14` | `"django-unfold>=0.83.0"`; `uv.lock` resolves 0.87.0 | floor only, lock holds the real version |
| First-Class-LMS (`/home/sheena/workspace/first_class/First-Class-LMS.git/main/pyproject.toml:14`) | `"django-unfold>=0.83.0"`; `uv.lock:936` resolves **0.98.0**; lock also records freedom-ls's own `django-unfold>=0.83.0` specifier (`uv.lock:1414`) | floor only, lock holds the real version |

Pattern: every project found uses a floor-only specifier and leaves the real version to the lockfile. No upper bound and no exact pin was found in any of them. An upgrade is therefore `uv lock --upgrade-package django-unfold`, with the floor raised only if the code needs a feature or fix from the newer release.

First-Class-LMS and Freedom-LS share the same floor, and the concrete project already runs 0.98.0 on top of FLS (editable submodule). So FLS code already runs against 0.98.0 in production; the spec's bump brings FLS's own lock and tests in line and past it.

## What First-Class-LMS overrides that is unfold-related

- `config/settings_base.py:84-102`: same INSTALLED_APPS list as FLS, including `unfold.apps.BasicAppConfig` (not the default `unfold` config) and `freedom_ls.base.admin_config.FreedomLSAdminConfig`. The comment explains the reason: unfold's default config rebuilds the admin site on app-registry repopulation, breaking `admin:*` reversing under `override_settings(INSTALLED_APPS=...)`.
- `config/settings_base.py:353`: a `UNFOLD = {...}` dict (own settings; contents not inspected).
- `templates/admin/index.html`: extends `admin/index.html` (unfold's) and overrides `{% block content %}` to include `admin_dashboard/dashboard.html` then `{{ block.super }}`. This is the only unfold-template override in the project's own tree. It depends on unfold's `admin/index.html` having a `content` block, so it is the thing to re-check on each unfold upgrade.
- Project apps `apps/admin_dashboard/templates/...` use unfold components (many `unfold` matches); `forms.py` and `views.py` import from unfold. Unfold's component templates (`unfold/components/*`) are used directly.
- No copy or override of unfold's `app.js` or sidebar templates.

## What FLS overrides (this repo)

- `config/settings_base.py:97-110`: the same contrib app list and `BasicAppConfig` plus `FreedomLSAdminConfig`, with comments that `import_export` must come after `unfold.contrib.import_export`.
- `config/settings_base.py:347-350`: commented-out `get_unfold_value(...)` UNFOLD keys (SITE_TITLE, SITE_HEADER, COLORS).

## Implications for the spec

1. Declare: keep the floor-only style used everywhere else. Optionally raise the floor in `pyproject.toml` (a floor of `>=0.112.0` or a number just under it) so the lock cannot resolve back below the security fixes; this is a decision for the plan, since First-Class-LMS also carries `>=0.83.0` and would still resolve fine against a raised FLS floor only if its lock already satisfies it (0.98.0 would NOT satisfy a floor above 0.98, so First-Class-LMS needs its own lock bump when it next syncs the submodule).
2. Upgrade: `uv lock --upgrade-package django-unfold`, then `uv run pytest`. Re-check the risk points: `BasicAppConfig` and `unfold.contrib.*` app labels still exist, `unfold.contrib.import_export` ordering still avoids `TemplateDoesNotExist`, and the admin site class setup in `FreedomLSAdminConfig`.
3. Template risk: 0.112.0 changed the sidebar (rail). FLS has no sidebar override, so no FLS change expected; First-Class-LMS's `templates/admin/index.html` depends on the `content` block surviving.
4. Python 3.13+ only from 0.111.0; matches FLS.
5. The 0.98.0 sidebar bug is out of scope per answers.md; 0.112.0's sidebar rework may or may not affect it. Not tested.

status: ok
