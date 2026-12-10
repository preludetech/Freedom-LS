# Research: best practices for upgrading django-unfold in a reusable Django app

Scope: bump FLS to the latest django-unfold. The sidebar bug is out of scope (answers.md).

## Facts found (web)

- PyPI latest is **0.112.0**, released 2026-12-07. It requires Python `>=3.13,<4.0` and `django>=5.2`. Source: https://pypi.org/pypi/django-unfold/json
- 0.111.0 dropped Python 3.12 and includes "Htmx4" (PR #2426, a major HTMX upgrade that could affect custom frontend code). No release in 0.105 to 0.112 is labelled a security fix or a breaking change. 0.110.1 tightened permission checks on dataset actions. Source: https://github.com/unfoldadmin/django-unfold/releases
- I only saw release notes for 0.105 to 0.112. Releases 0.88 to 0.104 were not read, so the spec must read those before it claims "no breaking changes". Full history: https://github.com/unfoldadmin/django-unfold/blob/main/CHANGELOG.md
- Unfold's migration guide (a third-party mirror) says to read the target version's changelog, test in development, and back up first. Source: https://www.mintlify.com/unfoldadmin/django-unfold/resources/migration-guide
- FLS targets Python 3.13+ and Django 6.x, so 0.112.0's own requirements fit. A downstream project on Python 3.12 would be locked out by the new floor.
- Unfold ships its own Tailwind-built CSS and JS inside the wheel, so `collectstatic` output changes with every bump.

## Floor vs lock

- Library convention: `pyproject.toml` declares the **compatibility range** the code is tested against. The lock file (`uv.lock`) records what FLS's own CI and dev use. A lock bump does not alter what downstream projects resolve.
- Raise the floor only when FLS code needs something the older release lacks, or when a release below the floor has a known security problem. Raising it needlessly forces downstream projects to upgrade in step. Today the floor is `>=0.83.0` and the lock is 0.87.0, so FLS already tests above its floor. That gap means the claimed floor is not what CI runs.
- Decision for the spec: the user asked for "latest, in case of security fixes". That is a reason to raise the floor if one specific fixed release can be named. If no advisory is named, bump the lock and make the floor the oldest release FLS was actually exercised on (the tested version). Check GitHub Security Advisories for django-unfold before deciding: https://github.com/unfoldadmin/django-unfold/security/advisories
- If the floor moves to 0.112.0, downstream projects need Python 3.13+, which FLS already requires. Note the Python 3.12 drop at 0.111.0 only matters if FLS's own floor ever falls below 3.13.

## Upper bounds on pre-1.0 packages

- Packaging guidance (Python Packaging User Guide, Hynek Schlawack, Henry Schreiner) says libraries should not add speculative upper caps. Caps cause resolver conflicts downstream, and the cap cannot be lifted without a new FLS release. Sources: https://iscinumpy.dev/post/bound-version-constraints/ and https://hynek.me/articles/semver-will-not-save-you/
- Pre-1.0 caveat: under SemVer 0.x, any minor release may break. Unfold bumps the minor on every release, so `<0.113` would be stale within weeks. The answers.md already rules out a cap.
- Recommended: no upper cap in `pyproject.toml`. If a known-bad release appears, exclude it (`!=X`) rather than cap. Rely on the lock and CI to catch breakage for FLS itself. Use a scheduled job (Dependabot or Renovate) that bumps the lock and runs tests, so each minor lands in a small step.
- Concrete projects (such as First-Class-LMS) own their own pin or lock. They can cap there if they need to.

## Verifying an upgrade

1. Read the changelog for every release between the old and new version (here 0.87.0 to 0.112.0), looking for removed or renamed `UNFOLD` settings, template overrides, and dropped Python or Django support. FLS overrides admin templates and sets `UNFOLD`, so grep the repo for `unfold` and for each overridden template path.
2. `uv lock --upgrade-package django-unfold`, then `uv sync`. Commit the lock diff, and look at any transitive changes.
3. `uv run manage.py check` (and `check --deploy`). Unfold has its own system checks. Confirm none of FLS's silenced checks changed meaning.
4. `uv run manage.py makemigrations --check --dry-run`. Unfold ships few models, but this confirms the bump added no drift.
5. `uv run manage.py collectstatic --noinput` into a temp `STATIC_ROOT`. This catches missing manifest entries when `ManifestStaticFilesStorage` is in use, such as an `url()` asset a new CSS file references that is absent. Confirm the unfold CSS and JS appear.
6. Run the full pytest suite. Add or keep an admin smoke test that logs in as a superuser and does a GET on the admin index, each registered model's changelist, an add form and a change form, asserting HTTP 200. Template errors in unfold's `{% extends %}` chain only show at render time, so this is the cheapest regression net.
7. Manual or Playwright pass through the admin at a normal desktop width, checking that the login page, the changelist, a change form with inlines, and the unfold-specific features FLS uses (filters, actions, tabs, sections) render. The known sidebar bug at 1280px is out of scope and must not fail the pass.
8. Because 0.111.0 swapped in HTMX 4 inside unfold's admin, check that FLS's own HTMX 2.x does not load on the same admin pages and clash. FLS's HTMX convention (HTTP 422 on validation errors) applies to FLS views, not unfold's. Check any FLS admin template that extends unfold's base.
9. Build Tailwind (`npm run tailwind_build`) if FLS's Tailwind config scans unfold's templates, since class names may have changed.

## Communicating to downstream projects (FLS convention)

- `fls-dev:update_upgrade_notes` (`claude_plugins/fls-dev/commands/update_upgrade_notes.md`) writes `<spec-dir>/upgrade_notes.md` with YAML flags and two prose sections, "Breaking changes" and "Manual steps".
- A pyproject change triggers `requires_package_upgrade: true` and a `changed_packages` entry in `package==version` form, for example `django-unfold==0.112.0`. If the floor moved, say so in the prose. If only the lock moved, say that downstream projects keep whatever they have locked and should run `uv lock --upgrade-package django-unfold` when they want the fix.
- Set `requires_tailwind_rebuild` only if FLS's Tailwind sources changed. Set `requires_template_review` only if FLS templates under `freedom_ls/` changed. Unfold's own template changes are not FLS templates, but if FLS overrides any unfold template, list those paths and say they need re-checking against unfold's new versions.
- Breaking-changes prose should name the Python floor (3.13+), the HTMX 4 change inside unfold's admin, and any `UNFOLD` setting that was renamed in the intervening releases.
- Step 4 of that command requires every name in the notes to resolve against the tree, so verify the package version against `uv.lock` at HEAD, not against this research.

## Open points for the spec

- Which security fix, if any, justifies a higher floor. Check the advisories page first.
- What changed between 0.88 and 0.104 (not read here).
- Whether FLS has any unfold template overrides or `UNFOLD` settings that the bump touches.
- Whether an admin smoke test already exists in the suite or needs adding.

## Sources

- https://pypi.org/pypi/django-unfold/json
- https://github.com/unfoldadmin/django-unfold/releases
- https://github.com/unfoldadmin/django-unfold/blob/main/CHANGELOG.md
- https://www.mintlify.com/unfoldadmin/django-unfold/resources/migration-guide
- https://iscinumpy.dev/post/bound-version-constraints/ (cited from memory, not fetched this session)
- https://hynek.me/articles/semver-will-not-save-you/ (cited from memory, not fetched this session)

status: ok
