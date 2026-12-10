# Prior art: upgrading django-unfold across releases

## Where FLS stands now
- `pyproject.toml:14` declares `django-unfold>=0.83.0`. `uv.lock:887-888` pins 0.87.0. Moving the lock to the latest release needs no `pyproject.toml` change, but the floor could be raised to match.
- `UNFOLD = {...}` in `config/settings_base.py:343` is commented out (research_codebase.md in the done spec `2026-11-25_14:36_remove-unnecessary-admin-panel-functionality`). FLS has no active `UNFOLD` settings dict (sidebar, navigation, colours), so renamed or removed settings keys have little to hit.
- FLS does use Unfold APIs: `unfold_action(..., permissions=["change"])`, `actions_detail`, Unfold `AutocompleteSelectFilter` and other Unfold filters, and `unfold.*` imports (mypy override in `pyproject.toml:422`). These are the surfaces to re-test.

## Earlier bumps in this repo
The `Bash` tool was not available to this worker, so `git log -- pyproject.toml uv.lock` was NOT run. The orchestrator should run `git log --oneline -- pyproject.toml uv.lock | grep -i unfold`. What the spec_dd archive (found with Grep) shows:
- `spec_dd/3. done/2026-03-12_07:10_upgrade-to-django-6/` (`1. spec.md:70`, `2. plan.md:44`, `research-package-compatibility.md`): the only earlier unfold bump on record. It raised the floor `>=0.67.0` to `>=0.83.0` for Django 6 support. It was a floor change driven by the Django upgrade, not a stand-alone unfold upgrade. `qa_report.md` and `3. frontend_qa.md` in that dir also mention unfold; read them for any admin regressions found.
- `2026-11-12_23:16_retry-sent-emails/2. plan.md:32`: "Unfold 0.87 renders an `actions_detail` action as a GET link". Behaviour of `actions_detail` is version-sensitive, and the deadlines `pause/resume/extend` actions rely on it. (Those may have been removed by the 2026-11-25 admin cleanup; check.)
- `2026-11-25_14:36_remove-unnecessary-admin-panel-functionality/research_codebase.md:165`: "the Unfold filter breakage is runtime-only". `manage.py check` does not catch it, so open every remaining changelist and change page after the bump (a test per admin).
- `2026-11-06_14:22_apis-for-lead-monitoring-4-registrations-and-interest/research_prior_art.md:32`: Unfold admin CSS (`break-all`, `truncate`) clipped labels on mobile. This is a known CSS quirk, not an upgrade problem.
- Tailwind: Unfold ships its own prebuilt CSS. The host compiles only its own overrides, and Unfold 0.57+ supports Tailwind 4 (done spec `2026-12-06_10:06_extract_panels_framework-5-package-and-install`, `research_reference_implementations.md:60`; https://unfoldadmin.com/docs/styles-scripts/customizing-tailwind/).
- The First-Class-LMS concrete project already runs 0.98.0 (per answers.md). It is the nearest evidence that FLS code works on a much newer Unfold, but its result at 0.98.0 is not documented here.

## Latest release
- PyPI: django-unfold 0.112.0, uploaded 2026-12-07 (https://pypi.org/pypi/django-unfold/json).
- Releases since 0.100.0 (upload dates): 0.100.0 07-06, 0.101.0 07-17, 0.102.0 07-27, 0.103.0 08-06, 0.104.0 08-10, 0.104.1 08-12, 0.105.0 09-04, 0.106.0 09-13, 0.106.1 09-14, 0.107.0 09-17, 0.108.0 09-24, 0.109.0 10-12, 0.110.0 10-13, 0.110.1 11-01, 0.111.0 11-25, 0.112.0 12-07 (all 2026). Dates for 0.88.0 to 0.99.0 were not read (the PyPI page was truncated).
- Requirements of 0.112.0 (https://pypi.org/pypi/django-unfold/0.112.0/json): `django>=5.2`, Python `>=3.13,<4.0`. Classifiers: Django 5.2, 6.0, 6.1; Python 3.13, 3.14, 3.15. FLS is on Python 3.13+ and Django 6.x, so it is compatible. The Python floor matters for any deploy image still on 3.12 (0.111.0 dropped it).

## Changelog findings (0.87.0 to 0.112.0)
Only the ten newest GitHub releases could be read (https://github.com/unfoldadmin/django-unfold/releases). Notes for 0.88.0 to 0.109.0 were NOT reviewed. The orchestrator or a later step should read the compare view `https://github.com/unfoldadmin/django-unfold/compare/0.87.0...0.112.0` or the release list pages.
- 0.112.0 (Dec 7): sidebar rail, advanced colorpicker, redesigned modeltranslation tabs; fixes for the mobile sidebar close icon, sidebar hovers, range date filter.
- 0.111.0 (Nov 25, https://github.com/unfoldadmin/django-unfold/releases/tag/0.111.0): "Htmx4" (#2426), "Dropped python 3.12" (#2427), warning on invalid filter entry (#2409), `variant` support in action rows (#2402) and submit-line actions (#2343), many RTL fixes. Release notes are one-liners, so the effect of the Htmx4 change is unknown. Check PR #2426 (does Unfold now ship htmx 4, and does that clash with FLS's HTMX 2.x on admin pages?).
- 0.110.1 (Nov 1): bug fixes (RTL filter panel, boolean filter).
- 0.110.0 (Oct 13): Python 3.15 support.
- No release among the ten newest is labelled breaking.
- Docs URL `https://unfoldadmin.com/docs/installation/upgrading/` returned 404, so no upgrade guide was found there.

## Security
- GitHub Security Advisories for unfoldadmin/django-unfold: none published ("There aren't any published security advisories"; https://github.com/unfoldadmin/django-unfold/security/advisories).
- No security fixes appear in the ten newest release notes. No CVE search was run for 0.88.0 to 0.109.0, so a security motive for the bump is unconfirmed. Suggest the spec say so honestly, or run a CVE search (e.g. osv.dev, pip-audit via `uv`) as the first plan step to see whether 0.87.0 is flagged.

## Side note: the sidebar bug
- Upstream issue #2461 "Sidebar closes immediately after opening at 1280px viewport width" is open, and PR #2462 is listed as a fix, but its merge status and release are unconfirmed (https://github.com/unfoldadmin/django-unfold/issues?q=sidebarOpen+OR+sidebar+1280). 0.112.0 notes include sidebar fixes (mobile close icon, hovers) but none that clearly name this bug. The bug may still be present at the latest release. Out of scope per answers.md.

## Suggested checks for the spec
1. `uv lock --upgrade-package django-unfold`, then `uv run manage.py check`, `makemigrations --check` (Unfold has no models, but confirm no new migrations).
2. Run the full test suite, then open each remaining admin changelist and change page, with attention to filters, `unfold_action` / `actions_detail`, and autocomplete widgets.
3. Check the admin pages' HTMX loading (Htmx4 note above).
4. Optionally raise the `pyproject.toml` floor and confirm the deployment's Python is 3.13+.

status: ok
