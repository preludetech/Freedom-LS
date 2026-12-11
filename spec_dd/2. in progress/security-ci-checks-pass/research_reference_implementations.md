# Research: reference implementations (security-ci-checks-pass)

Scope: how upstream tools and projects wire pip-audit, `check --deploy` and Bandit into CI. Only what I fetched is quoted. Where a page was silent I say so. No fetched source showed a large project (Wagtail, Saleor, Sentry, PostHog, cookiecutter-django) running all three checks, so there is no "copy this" reference. The tool docs are the reference.

## 1. pip-audit in CI

Sources:
- https://github.com/pypa/gh-action-pip-audit
- https://raw.githubusercontent.com/pypa/pip-audit/main/README.md

Official action, basic use. It audits the current environment, so install first:

```yaml
jobs:
  selftest:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: install
        run: python -m pip install .
      - uses: pypa/gh-action-pip-audit@v1.1.0
```

Ignore list, one ID per line. Add a YAML comment above each ID for the reason:

```yaml
- uses: pypa/gh-action-pip-audit@v1.1.0
  with:
    ignore-vulns: |
      GHSA-XXXX-YYYYYY
      PYSEC-AAAA-BBBBB
```

Other action inputs: `inputs` (requirements files or a project path), `virtual-environment`, `local` (only packages installed directly into the environment), `vulnerability-service` (PyPI or OSV), `no-deps`, `require-hashes`, `locked` (audits `pylock.*.toml`), `summary`.

pip-audit CLI facts from the README:
- `--ignore-vuln` is repeatable and "supports aliases", so a `CVE-` or `GHSA-` ID works when there is no `PYSEC-` ID. The README example is `pip-audit --ignore-vuln CVE-XXX-YYYY --ignore-vuln CVE-ZZZ-AAAA`. This matches the existing `--ignore-vuln CVE-2026-3219` in FLS.
- `--locked` audits a local project, but "only `pyproject.toml` and `pylock.*.toml` are supported". It does not read `uv.lock` directly.
- `-r requirements.txt` is the other input. For fully pinned input the README recommends `--require-hashes` (or `--no-deps`) to skip resolution.
- `--skip-editable` skips editable packages. That is the likely lever for the local FLS package and `django-panel-framework`. I did not confirm how each is installed.
- Exit codes: 0 means clean, 1 means vulnerabilities found. "The exit code cannot be suppressed"; the only option is a shell idiom such as `|| true`. A dependency that is not on PyPI gets skipped with a notice, which fits the "skip, not failure" note in the idea.
- The README's own CI example is just the action with `inputs: requirements.txt`. It does not mention uv.

uv-specific: neither the action page nor the README mentions uv. The pattern I could support only from search results (not a fetched project workflow) is to export the lock and audit the export. The Ministry of Justice guide (https://docs.opg.service.justice.gov.uk/documentation/guides/python_dependencies_with_uv.html) uses `uv export --frozen --no-emit-workspace --no-dev --no-editable -o requirements.txt`. For FLS, which keeps dev dependencies in scope (answers.md), drop `--no-dev`. Unverified candidate:

```sh
uv export --frozen --no-emit-project --no-hashes -o requirements-audit.txt
uv run pip-audit -r requirements-audit.txt --ignore-vuln CVE-2026-3219
```

Check the flags against the pinned uv version. Search results also show that uv now has a built-in `uv audit` command (docs.rs/crate/uv/latest, `commands/project/audit.rs`). Adding it would count as new tooling, which the idea puts out of scope.

The current FLS approach (`uv sync`, then `uv run pip-audit`) audits the installed environment. That is the action's default "current environment" mode, so it is a legitimate pattern. The 222 findings come from the locked versions, not from the audit method.

## 2. `manage.py check --deploy` in CI

Sources:
- https://docs.djangoproject.com/en/stable/howto/deployment/checklist/
- https://github.com/victoriadrake/django-security-check (found via search, not fetched)

- The Django checklist says to run `check --deploy` "against your production settings file". It does not mention `--fail-level` or CI. The reference for those is `ref/django-admin`, which I did not fetch. From memory, `--fail-level` defaults to ERROR and `WARNING` makes warnings fail.
- Its example of production settings reading from the environment is `SECRET_KEY = os.environ["SECRET_KEY"]`. The usual CI approach is a throwaway value set in the job `env:`.
- The only dedicated project found is `victoriadrake/django-security-check`. It is a GitHub Action that passes `EXTRA_ARGS: "--settings=app.settings.production"`, and its README reportedly says that if you do not deploy from the repo, you may use a dummy value. This was reported by search, so treat it as unverified.
- cookiecutter-django's `ci.yml` (https://raw.githubusercontent.com/cookiecutter/cookiecutter-django/master/.github/workflows/ci.yml) has no `check --deploy`, Bandit or pip-audit step. It only sets placeholder service credentials such as `POSTGRES_PASSWORD: "postgres"` and `REDIS_URL: "redis://localhost:6379/0"` in the job `env`. That is the nearest example of dummy-env-in-job. Its generated projects do run `manage.py check --deploy` elsewhere, but I did not verify where. <!-- pragma: allowlist secret -->
- django-storages: nothing found on a canonical approach for S3 settings in CI. The common practice is dummy `AWS_STORAGE_BUCKET_NAME` and similar values in the job `env`. This is consistent with the idea's direction (dummy `AWS_S3_*_BUCKET_NAME` variables). `check --deploy` does not contact S3, so dummy values are enough. I confirmed this only by reasoning, not by a source.
- The two FLS errors (`freedom_ls_deployment.E002` and `freedom_ls_reports.W002`) are FLS's own checks, so no upstream reference applies. The job needs the dummy bucket variables and an `npm run tailwind_build` step.

Sketch of the job env block, with bucket variable names to be taken from `config.settings_prod`:

```yaml
env:
  DJANGO_SETTINGS_MODULE: config.settings_prod
  SECRET_KEY: ci-dummy-not-a-secret
  AWS_S3_PUBLIC_BUCKET_NAME: ci-dummy   # one per storage alias
```

## 3. Bandit config in pyproject.toml

Source: https://bandit.readthedocs.io/en/latest/config.html

```toml
[tool.bandit]
exclude_dirs = ["tests", "path/to/file"]
tests = ["B201", "B301"]
skips = ["B101", "B601"]
```

Run it with `bandit -c pyproject.toml -r .`. The docs say you "explicitly specify the path to configuration via -c". Without `-c`, bandit does not read the section from `pyproject.toml` automatically, so the current FLS CI step ignores the section. This is what answers.md already found.

The docs describe `exclude_dirs` as a "comma separated list of excluded paths (directories or files)". They say nothing about globs. I could not fetch Bandit's own `pyproject.toml` (404 at PyCQA/bandit/main). Treat glob behaviour as something to verify empirically. Run `bandit -c pyproject.toml -r .` locally and check that nested `freedom_ls/*/tests` are skipped. A pattern such as `"*/tests"` or `"**/tests"` is the likely candidate, but I have no source for it. A bare `"tests"` entry may match only a path relative to the scan root. Do not assume it matches nested directories.

If Bandit is run with both `-c` and CLI `-x`, the CLI `-x` replaces `exclude_dirs` rather than adding to it (from memory, unverified). Use one place for the exclusions.

## 4. Documented ignore lists

- pip-audit docs and the action both take IDs only and have no comment syntax of their own. The convention is a comment line above each ID in the workflow or script. The action's multi-line `ignore-vulns: |` block is a literal block scalar, so `#` comment lines inside it would be passed through as part of the value. Put comments above the `with:` key or use CLI flags with shell comments. I did not test this.
- For Bandit, use `# nosec B108 - reason` inline. `skips` in config applies to every file, so use it sparingly. Both are in line with the idea's "no finding silenced without a reason".

## Gaps

I did not check Wagtail, Saleor, django-cms, Sentry, PostHog or Django's own workflows. Fetched sources and one search turned up nothing relevant. A follow-up could read `.github/workflows/` in each, via `gh` or raw URLs.

status: ok
