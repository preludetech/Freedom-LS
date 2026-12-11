# Research: codebase (security-ci-checks-pass)

Reasoned from file reads only (no Bash). Line numbers are from this worktree.

## 1. Workflows

`.github/workflows/security.yml` (88 lines), four jobs:
- `bandit` (l.12-29): `uv sync --dev`, then l.24 `uv run bandit -r . -x ./tests,./.venv -f sarif -o bandit.sarif --severity-level medium`. No `-c`, so the `[tool.bandit]` section is ignored. `-x ./tests` excludes only the repo-root `tests/`. Then `upload-sarif@v4` with `if: always()`. Needs `security-events: write` (already set).
- `pip-audit` (l.31-42): `uv sync` (uv's default includes the `dev` dependency group, so dev deps are already audited), then l.42 `uv run pip-audit --ignore-vuln CVE-2026-3219`. The comment on l.41 is the convention for an ignore: CVE id, package/version, reason.
- `semgrep` (l.44-59): passes, leave alone.
- `django-check-deploy` (l.61-87): job `env` (l.64-72) sets SECRET_KEY, WEBHOOK_ENCRYPTION_SALT, HOST_DOMAIN, DB_NAME/USER/PASSWORD, HSTS_INCLUDE_SUBDOMAINS, HSTS_PRELOAD. Steps: `uv sync`, setup-node 20 with npm cache (l.79-83), `npm ci` (l.84-85), then l.86-87 `manage.py check --deploy --fail-level WARNING --settings=config.settings_prod`. Dummy secrets carry `# pragma: allowlist secret` (detect-secrets convention). No `npm run tailwind_build` step, no AWS vars.

`pyproject.toml` has BOTH `[project.optional-dependencies].dev` (l.51-82) and `[dependency-groups].dev` (l.239-271). The two lists are near-duplicates (the group adds `pyyaml>=6.0.3`), so a bound raised for `pypdf` must be edited in both places (l.76 and l.264) or they drift.

`.github/workflows/tests.yml` is the model for Node/Tailwind: every job does `setup-node@v6` (node 20, `cache: npm`), `npm ci`, then "Build Tailwind CSS" `npm run tailwind_build` (l.98-108, 178-188, 256-266). It uses `uv sync --locked`, `uv python install 3.13`, `setup-uv` with `enable-cache: true`, and top-level `permissions: contents: read`. It sets NO S3/AWS env: tests run under `config.settings_dev`/pytest, not `settings_prod`. So there is no S3 dummy-env precedent in CI; the security job is the first. Other workflows: `claude.yml`, `claude-code-review.yml` (out of scope). `security.yml` uses `uv sync` without `--locked`; `--locked` would make a stale lock fail loudly.

## 2. package.json

`package.json` l.9-11: `_write_active_theme` runs `uv run manage.py write_active_theme_css && uv run manage.py write_panel_framework_css`; `tailwind_build` (l.11) = `npm run _write_active_theme && npx @tailwindcss/cli -i ./tailwind.input.css -o ./static/vendor/tailwind.output.css`. Consequences for the deploy-check job: `tailwind_build` calls `uv run manage.py ...` under manage.py's default settings, so Python deps must be installed first (the `uv sync` step precedes it already). Order: uv sync, setup-node, npm ci, `npm run tailwind_build`, then the check. Do not export `DJANGO_SETTINGS_MODULE=config.settings_prod` at job level, as that would change what `tailwind_build` runs under (the check passes `--settings` explicitly, which is correct). Job-level env (HOST_DOMAIN etc.) is visible to `tailwind_build`; confirm `manage.py`'s default settings do not need a DB for these two commands (they write CSS files).

## 3. Deploy check: E002 and W002

- `freedom_ls_deployment.E002`: `freedom_ls/deployment/checks.py` l.200-240, `check_media_aliases_not_on_local_disk`. Registered `Tags.security, deploy=True`. Returns [] if `settings.DEBUG` (settings_prod sets DEBUG False). For each alias in `_configured_media_aliases()` it resolves `storages[alias]` and errors when `_storage_identity` is `("fs", ...)`, i.e. FileSystemStorage. Satisfied when each alias's STORAGES entry is `storages.backends.s3.S3Storage`.
- Bucket resolution: `freedom_ls/deployment/storage.py`. `bucket_name_for(purpose)` (l.82-91): `AWS_S3_{purpose}_BUCKET_NAME`, else `AWS_STORAGE_BUCKET_NAME` (flagged "shared"). `_alias_entry` (l.171-206): no bucket gives FileSystemStorage (l.179-183). Purposes (l.11-17): PUBLIC (alias `public`), COURSE_MEDIA (`course_media`), USER_UPLOADS (`user_uploads`), CERTIFICATES (`certificates`), PROFILE_PICTURES (`profile_pictures`), GENERATED (`reports`), DEFAULT (`default`).
- Minimum env to clear E002: `AWS_S3_PUBLIC_BUCKET_NAME`, `AWS_S3_COURSE_MEDIA_BUCKET_NAME`, `AWS_S3_USER_UPLOADS_BUCKET_NAME`, `AWS_S3_CERTIFICATES_BUCKET_NAME`, `AWS_S3_PROFILE_PICTURES_BUCKET_NAME`, `AWS_S3_GENERATED_BUCKET_NAME`. Also set `AWS_S3_DEFAULT_BUCKET_NAME` (the `default` alias). E001 (checks.py l.140-200) compares each alias to `default`, so use distinct bucket names for all seven; read E001 before choosing values.
- Do NOT set `AWS_STORAGE_BUCKET_NAME` (E003, l.243-289, errors when an alias inherits the shared name).
- Credentials: `_credential_pair` (storage.py l.94-116) reads `AWS_S3_{PURPOSE}_ACCESS_KEY_ID` / `..._SECRET_ACCESS_KEY`, falling back to `AWS_S3_ACCESS_KEY_ID` / `AWS_S3_SECRET_ACCESS_KEY`; both may be None with no error. A half-set pair raises ImproperlyConfigured. Dummies are optional; if added they need `# pragma: allowlist secret`.
- E004 (checks.py l.292-357, signed URLs): `querystring_auth` defaults True (storage.py l.197-199), so do NOT set `AWS_QUERYSTRING_AUTH=False` or an `AWS_S3_CUSTOM_DOMAIN` that reaches private aliases. SIGNED_URL_PURPOSES (storage.py l.34-41) = COURSE_MEDIA, USER_UPLOADS, GENERATED, PROFILE_PICTURES. Region/endpoint vars are optional (`region_name or "auto"`; no endpoint means plain AWS). Read E005 (l.409), E006 (l.449), E008 (l.510) before finalising in case any read S3 vars; the idea says only E002 and W002 fail now.
- `config/settings_prod.py` env reads: l.10 `HOST_DOMAIN` (required, `os.environ[...]`); l.30 `HSTS_SECONDS` (default 3600), l.32 `HSTS_INCLUDE_SUBDOMAINS`, l.34 `HSTS_PRELOAD`; l.60 `fls_defaults.require_secret_key()` (SECRET_KEY); l.61 `require_webhook_encryption_salt()`; l.68-78 `DB_USER/NAME/PASSWORD/HOST/PORT/SSLMODE` (defaults exist); l.80 `DB_CONN_MAX_AGE`; l.107-114 `EMAIL_*` (all defaulted); l.132 `TRUSTED_CLIENT_IP_HEADER`; l.147-152 `build_storages(...)`, which reads the AWS_* vars above. Storage is the only gap in the job's env.
- `freedom_ls_reports.W002`: `freedom_ls/reports/checks.py` l.34-47. Passes iff `finders.find("vendor/tailwind.output.css") is not None`. It uses the staticfiles *finders* (not STATIC_ROOT, not collectstatic), so `collectstatic` is NOT needed; the file must exist at `static/vendor/tailwind.output.css` (the `tailwind_build` output, package.json l.11) under a finder-visible static dir (verify `STATICFILES_DIRS` in `config/settings_base.py`). W004 (l.50-68) checks `REPORTS_FONT_FACES` paths the same way; it passes today.
- Both checks are correct; do not modify.

## 4. Dependencies (pyproject.toml, uv.lock)

| Package | Locked | pyproject | Notes |
|---|---|---|---|
| django | 6.0.4 (lock l.628) | direct `django>=6.0.4,<6.1` (l.9) | cap `<6.1`: a fix only in 6.1 would need the cap lifted |
| pillow | 12.3.0 (l.2125) | direct `pillow>=11.0` (l.37) | floor is 11.0, far below the lock; raise the floor to the fixed release |
| weasyprint | 69.0 (l.3442) | direct `weasyprint>=69.0` (l.38) | fix in 70; see section 8 |
| cryptography | 46.0.7 (l.463) | direct `>=46.0.7` (l.28) | |
| pyjwt | 2.12.1 (l.2506) | direct `>=2.12.0` (l.29) | |
| sqlparse | 0.5.5 (l.3112) | direct `>=0.5.4` (l.30) | |
| urllib3 | 2.6.3 (l.3352) | direct `>=2.6.3` (l.31) | |
| pymdown-extensions | 10.21.3 (l.2520) | direct `>=10.21.3` (l.33) | |
| pypdf | 6.16.1 (l.2542) | dev only `>=6.16.1` (l.76 and l.264) | used by tests only |
| filelock | 3.25.2 (l.1078) | transitive | cachecontrol (pip-audit), python-discovery, virtualenv |
| virtualenv | 21.2.0 (l.3361) | transitive | pre-commit (dev) |
| msgpack | 1.1.2 (l.1924) | transitive | cachecontrol via pip-audit (dev) |
| setuptools | 82.0.1 (l.3085) | transitive | pbr via stevedore/bandit (dev) |
| pip | 26.0.1 (l.2187) | transitive | pip-api / pip-audit (dev); CVE-2026-3219 already ignored |
| anyio | 4.13.0 (l.19) | transitive | httpx/httpcore, watchfiles |
| brotli | 1.2.0 (l.168) | transitive | fonttools (CPython marker), via weasyprint |
| certifi | 2026.2.25 (l.244) | transitive | httpx/httpcore, requests, sentry-sdk |
| idna | 3.11 (l.1508) | transitive | httpx, requests |
| dnspython | 2.8.0 (l.948) | transitive | django-health-check |

Direct runtime: django, pillow, weasyprint, cryptography, pyjwt, sqlparse, urllib3, pymdown-extensions. Direct dev-only: pypdf. The rest are transitive. Per answers.md, run `uv lock --upgrade-package X` for each; transitive ones need no pyproject edit unless a direct dependency caps them. File convention: floors equal a released fixed version (e.g. `cryptography>=46.0.7`), so raise the direct floors to the fixed releases. That also is what makes the downstream-visible change (section 9).

`django-panel-framework` is a git dependency (pyproject l.8, locked 0.7.0 at lock l.799); pip-audit skips it. `bandit>=1.9.4` is locked at 1.9.4 (l.110) with `[sarif,toml]`; `pip-audit>=2.10.0`.

Fixed-release numbers are not in the repo. The planner needs them from `uv run pip-audit` output or the job log of run 48363237277.

## 5. Bandit config

`pyproject.toml` l.443-445:
```
[tool.bandit]
exclude_dirs = ["tests", "*/tests/*", "*/migrations/*"]
skips = []
```
Semantics (from knowledge of bandit; confirm with a local run): `exclude_dirs` entries are fnmatch-style patterns tested against paths found while walking the target, which for `-r .` look like `./freedom_ls/x/tests/test_a.py`. In fnmatch `*` also matches `/`, so `*/tests/*` should match every nested `tests/` file, and `*/migrations/*` likewise. Bare `"tests"` matches only the exact path. So the existing globs probably already work and the real defect is that the CI job never passes `-c pyproject.toml`. Verify with `uv run bandit -r . -c pyproject.toml --severity-level medium` and check no `tests/` path appears. Gaps:
- `.venv`, `node_modules`, `staticfiles` and `spec_dd` are not in `exclude_dirs`. Today `-x ./.venv` covers `.venv`. A CLI `-x` overrides the config's `exclude_dirs`, so either drop `-x` and add `.venv` (and `node_modules`) to the config, or the config's test exclusions are lost.
- Test-style code outside a `tests/` dir (e.g. `conftest.py`, `freedom_ls/contrib/conformance/**`, which ruff treats as production code with test style) is not excluded.
- Python files under `spec_dd/`, `claude_plugins/`, `scripts/`, `dev_db/` are scanned.
- Bandit exits non-zero on any finding at or above the severity level, regardless of confidence. SARIF needs `bandit[sarif]` (present).

Ruff S rules (`pyproject.toml` l.298 `"S"` in `select`): per-file ignores at l.322 `**/tests/**/*.py` = S101, N802, N806, B011, S106 (not S108, hence the `# noqa: S108` in the test). Ruff `noqa` and Bandit `nosec` are separate; the codebase writes both on one line (below).

## 6. Test-file findings

- `freedom_ls/deployment/tests/test_config.py` l.28: `assert config.WORKER_HEARTBEAT_PATH == "/tmp/heartbeat"  # noqa: S108`; l.46-48: `config.HOUSEKEEPING_HEARTBEAT_PATH == "/tmp/housekeeping-heartbeat"  # noqa: S108`. These assert the declared default string of a setting (declared at `freedom_ls/deployment/config.py` l.40 and l.53, both `# noqa: S108  # nosec B108`). The `/tmp` is the value under test, not a file the test writes, so `tmp_path` does not obviously fit: it would change what the test proves. Options for the planner: (a) compare against the declared `Setting(default=...)` from the config declaration rather than repeating the literal; (b) keep the literal and add `# nosec B108` plus a reason, matching `config.py` l.40/53 and `dev_db/diagnose.py` l.463; (c) set the setting to a `tmp_path` value and assert it is honoured (changes the test's meaning). answers.md says `tmp_path`; flag this tension for the spec. Since `*/tests/*` is excluded once `-c` is used, this is a belt-and-braces fix.
- `freedom_ls/form_engine/tests/test_phone_numbers.py` l.43-45: comment "An invisible direction mark, as a contacts app puts before a copied number", then l.44 and l.45 are the two parametrize rows `("<bidi>+27 82 123 4567", "", "+27821234567")` and `(..., "US", "+27821234567")`. The first character inside each string is a literal invisible bidi control (probably U+202A; confirm the codepoint with a grep for it). Fix: replace it with a `U+202A` escape (use the confirmed codepoint), giving `"U+202A+27 82 123 4567"`. Grep the repo for other literal U+202A-U+202E / U+2066-U+2069 first; `freedom_ls/form_engine/phone_numbers.py` presumably handles stripping them.

## 7. Non-test application code, Bandit medium+

Bandit was not run. From grep, existing suppressions:
- `freedom_ls/base/context_processors.py:14` md5 with `# noqa: S324  # nosec B324` (no reason).
- mark_safe / SafeString (B308/B703, medium) with `# nosec`: `base/templatetags/fls_base_filters.py:102,117`, `content_engine/templatetags/content_tags.py:75,79,83`, `icons/render.py:81,128,139,175`, `icons/templatetags/icon_tags.py:20`, `markdown_rendering/markdown_utils.py:122,125`, `webhooks/forms.py:64`. Only `icons/render.py` and `webhooks/forms.py` give a reason (`# nosec B703 - build_svg escapes attrs and validates body`).
- `freedom_ls/form_engine/models.py:808,810,814` B608 SQL string build, `# nosec B608`, no reason.
- `freedom_ls/deployment/config.py:40,53` and `dev_db/diagnose.py:463` B108, nosec'd.
- Subprocess use (`freedom_ls/accounts/legal_docs.py:75`, `accounts/management/commands/build_legal_docs_manifest.py:35,53`, `dev_db/*`, `scripts/rank_test_costs.py`, `claude_plugins/**`) maps to B404/B603/B607, which are LOW severity and filtered by `--severity-level medium`. My grep found no `shell=True`, `verify=False` or `md5` outside the one above, but its output was truncated at 60 lines by the subprocess hits, so re-grep for unsafe deserialisation, dynamic code execution, `tempfile.mktemp`, `urlopen`, `requests` without timeout and `jinja2` `autoescape` separately.
- Convention: `# noqa: Sxxx  # nosec Bxxx` on one line, rule id always named; reason text is present only in a minority. The idea's done-when ("no finding silenced without a comment that gives the reason") applies to anything new; the planner should decide whether to retrofit the existing ones.
- Run `uv run bandit -r . -c pyproject.toml --severity-level medium` once locally to get the full list, since CI scans the whole checkout.

## 8. Version-specific API risk on upgrade

- weasyprint 69 to 70: `freedom_ls/reports/render.py` is the only importer (lazy imports at l.34, 239, 308, 325-326). It uses `weasyprint.urls.URLFetcherResponse` (type), `FatalURLFetchingError`, `default_url_fetcher`, and `weasyprint.HTML(string=, base_url=, url_fetcher=).write_pdf()`. The docstring at l.272-283 records 69.0-specific behaviour (fetcher exceptions are logged and swallowed unless they are `FatalURLFetchingError`, a `BaseException`; `URLFetcher(allowed_protocols=[...])` renders silently without resources). 70 may change this and the docstring then needs updating. The SSRF/local-file guard in `_restrictive_url_fetcher` (l.263-320) is security-critical: after upgrading, re-run the weasyprint-marked tests. Those tests are `@pytest.mark.weasyprint` in `freedom_ls/reports/tests/test_render.py` (from l.317) and `freedom_ls/educator_interface/tests/playwright/test_cohort_report_layout.py:239`; `pyproject.toml` l.97 deselects them by default, and CI's Tests workflow does not run them (markers `not playwright`, with the default addopts deselect). Run `uv run pytest -m weasyprint freedom_ls/reports` locally (needs Pango, cairo, HarfBuzz; tests.yml l.110-111 lists the apt packages). `render.py` l.136-148 also hand-parses Tailwind's compiled CSS because WeasyPrint cannot parse `@theme`; a CSS parser change in 70 could affect it. `freedom_ls/base/images.py:72-81` compensates for WeasyPrint's import flipping Pillow's `LOAD_TRUNCATED_IMAGES` (tests: `base/tests/test_images.py`, `content_engine/tests/test_images.py:256-268`), so a Pillow or WeasyPrint change to that global shows there.
- Django 6.0.4 to a newer 6.0.x: low risk. If a fix exists only in 6.1+, the `<6.1` cap, `django-stubs[compatible-mypy]>=5.2.9`, `django-unfold`, allauth, `django-tasks-db==0.12.0` (exact pin, pyproject l.36) and `django-panel-framework` v0.7.0 all need checking.
- Pillow: image optimiser in `content_engine` and `base/images.py`; cryptography/pyjwt: `django-fernet-encrypted-fields`, allauth headless; run those apps' tests. pypdf: reports tests only.
- Verification: the full suite runs on GitHub Actions (`claude_plugins/fls-dev/scripts/remote_full_run.py`; `[tool.test_tiers.remote]` at pyproject l.143-146; `DS_TEST_REMOTE=off` runs it locally), plus `uv run mypy .` and ruff.

## 9. upgrade_notes.md

One per spec, at `spec_dd/<state>/<spec>/upgrade_notes.md` (here `spec_dd/2. in progress/security-ci-checks-pass/upgrade_notes.md`, moving to `spec_dd/3. done/<timestamp>_<name>/` on close). Authored by `claude_plugins/fls-dev/commands/update_upgrade_notes.md` (schema l.16-46): YAML frontmatter `requires_migrations`, `requires_template_review` / `changed_template_paths`, `requires_settings_change` / `changed_settings`, `requires_package_upgrade` / `changed_packages` (entries `package==version`), `requires_npm_install` / `changed_npm_packages`, `requires_tailwind_rebuild`; body `# Upgrade notes: <spec-name>`, `## Breaking changes`, `## Manual steps`. Rules (l.101-127): facts only, every name must resolve against the tree, cite paths that survive spec closure. Pyproject changes set `requires_package_upgrade: true`. Closest example: `spec_dd/3. done/2026-12-10_16:42_user-manual-bugs-render-2026-12-08-upstream/upgrade_notes.md` (frontmatter `changed_packages: - django-unfold==0.112.0`, prose "FLS now requires X>=... (it was ...)", Manual steps `uv sync` / `uv lock --upgrade-package`, and a closing "No migrations, settings, npm or Tailwind changes"). The `update_fls` skill parses these flags. Needed here because the direct floors in pyproject change; CI-only edits (workflow, bandit config, tests) need none.

## 10. Conflicts and watch-points

- Duplicate dev lists in pyproject (l.51-82 and l.239-271): edit both for `pypdf`.
- The Tests workflow uses `uv sync --locked`: every pyproject floor change must land with a matching `uv.lock` in the same commit or Tests fails.
- With `-c pyproject.toml`, `-x` on the CLI overrides `exclude_dirs`; put `.venv` in the config.
- The `tmp_path` instruction for B108 conflicts with what those tests assert (section 6).
- Most existing `# nosec` lack reason text (section 7).
- Adding `npm run tailwind_build` to the deploy job runs `uv run manage.py write_*_css`; keep it after `uv sync`, as tests.yml does.

status: ok
