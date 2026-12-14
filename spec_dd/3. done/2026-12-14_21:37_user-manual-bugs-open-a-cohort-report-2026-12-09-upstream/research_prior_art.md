# Prior art: organisation logo in the scope switcher

## Headline

The work this idea asks for appears to be already done and released. The idea file is stale. The next step should be to verify, then close the idea and the First Class LMS override, not to build.

## Here (FLS)

- Spec `spec_dd/3. done/2026-12-12_17:21_organisation-configuration-through-educator-interface/` carried this fix. Its `todo.md` (line 47) ticks "Fix the manual bug: the educator interface's organisation switcher showed initials for an organisation with a logo; scope switcher images in django-panel-framework". Line 50 ticks "Run /xpkg:finish_packages to release django-panel-framework with ScopeConfig.image_url_of and pin FLS to the release". Its `1. spec.md` (line 49) and `research_prior_art.md` (lines 93, 126) first listed the bug as an open idea and a scope question.
- FLS code in this worktree is already wired:
  - `freedom_ls/educator_interface/scoping.py`: `organisation_mark_url(scope)` returns `profile_logo.url`, else `logo.url`, else `None`. `EDUCATOR_SCOPE` sets `image_url_of=organisation_mark_url`. The same order as `<c-organisation-mark>`.
  - `freedom_ls/educator_interface/tests/test_scoping.py` (lines ~143-160) tests the profile logo, the logo, the no-logo `None`, and that the switcher shows the profile logo.
  - `pyproject.toml` pins `django-panel-framework` at `v0.12.0`.
- Not covered: the dark-mode logo (`logo` for dark backgrounds). `organisation_mark_url` ignores it. Check whether `<c-organisation-mark>` uses it. The idea mentions it.
- Earlier switcher spec: `spec_dd/3. done/2026-12-08_16:13_panels-framework-add-organisation-switcher/` (spec, plan, upgrade notes). It built the switcher with initials only.
- `spec_dd/1. next/roadmap.md` line 94 lists this spec as in progress.
- Seed data for QA: `freedom_ls/qa_helpers/management/commands/qa_create_organisations.py` ("six Organisations for QA of the switcher and logo/monogram rendering") and `freedom_ls/qa_helpers/your_brand.py`.
- No spec found for the PDF cohort report cover logo or the course organisation chip beyond `spec_dd/3. done/2026-10-30_19:36_design_learner_course_organisations/` (learner course organisations, with a research_best_practices on logos).

## Here (django-panel-framework, /home/sheena/workspace/software_factory/django-panel-framework.git/main)

- `CHANGELOG.md` 0.12.0 (2026-12-12): `ScopeConfig.image_url_of` takes a scope and returns an image URL. The switcher draws it on the trigger and on each option in place of the initials tile. `ScopeSwitcher.image_url` and `ScopeOption.image_url` carry it. Unset keeps initials. Flags: `requires_template_review: true`, changed path `panel_framework/partials/scope_switcher.html`, `requires_tailwind_rebuild: true`.
- `panel_framework/CUSTOMISING.md` line ~110 documents `image_url_of`. `docs/reference.md` and `scoping.py` cover the switcher.
- Open questions to check in the 0.12.0 partial: how it sizes a wide logo, and whether it uses the dark logo.

## Here (First Class LMS, /home/sheena/workspace/first_class/First-Class-LMS.git/main)

- Override: `templates/panel_framework/partials/scope_switcher.html` (loads `scope_logos`; a `scope_tile` partialdef draws `<img class="size-full object-contain p-px">` in a `size-6` rounded tile with ring, else initials). Its comment: "This project override adds the logo; the framework's own partial draws initials only."
- Tag: `apps/project_setup/templatetags/scope_logos.py`, `scope_logo(request, option_url="")`. It maps an option URL back to a scope by rebuilding `scope_url` for every accessible scope. Fragile, and 0.12.0 makes it unnecessary. Tests: `apps/project_setup/tests/test_scope_logos.py`.
- `spec_dd/fls_integration/2026-12-11_06:56/integration_report.md` line 65: the tag was "Deferred (ask again next run)" on the FLS integration. Several frontend_qa files note the project shadows the partial, and the 2026-12-08 one noted it did not. Several manual pages list the override and the tag in their source lists (`docs/user_manual/educator/open-a-cohort-report.md` lines 34-35, others).
- Consequence: First Class LMS's override shadows the 0.12.0 partial. When First Class LMS moves to 0.12.0 or later, delete the override and tag, and re-render the pages whose source lists name them.
- The agent-memory note (`.claude/agent-memory/sdd-qa-data-helper/notes.md` line 170) says switcher logos are `profile_logo`, else `logo`, and that a QA check must check the field set.

## Elsewhere

No web search was run. Recurring issues with logos in switcher avatars, from general knowledge and not verified against sources: wide or non-square logos squashed or cropped (use object-contain with padding, as both FLS and First Class LMS do); dark-mode logos invisible on dark surfaces (a light tile behind the image helps, or a dark variant); missing or broken image URLs (fall back to initials); layout shift from images without fixed size.

## Recommendation for the spec

1. Run the reproduce steps in the idea against the current FLS build. If the logo shows, the bug is fixed. Close the idea and note it in the manual bug list.
2. Remaining work is likely in First Class LMS, not FLS: delete the override and `scope_logo` tag, and re-render the manual pages.
3. Decide whether the dark logo matters in the switcher.

status: ok
