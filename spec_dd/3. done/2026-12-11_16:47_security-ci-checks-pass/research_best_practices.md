# Research: best practices for a green security workflow

Scope: Django 6 / uv project, `.github/workflows/security.yml` (jobs: bandit, pip-audit, semgrep, django-check-deploy). Decisions already made in `answers.md` (targeted `--upgrade-package`, Bandit `-c pyproject.toml`, fix both test findings, keep dev deps in audit) are taken as given. Items marked "verify" were not confirmed from a source and need a local check during planning.

## 1. pip-audit with uv

### What the current job does
`uv sync` then `uv run pip-audit --ignore-vuln CVE-2026-3219`. This audits the installed venv, which includes pip, setuptools, virtualenv, filelock and similar tooling (the idea.md finding list contains pip, setuptools, virtualenv). Those findings are about the tool environment, not the locked app dependencies.

### Options
- **A. Audit the installed env (current).** Simple, covers dev group. Noise: audits packages that are not in `uv.lock` (pip, setuptools) and whose versions depend on the uv/runner image. These cannot be fixed by `uv lock --upgrade-package` because they are not locked. The `CVE-2026-3219` pip ignore already exists for this reason.
- **B. Audit the lockfile via `uv export`.** `uv export` writes a requirements-format file from `uv.lock` (https://docs.astral.sh/uv/concepts/projects/export/). Pipe or write it and feed it to `pip-audit -r`. With fully pinned exports, add `--no-deps` (pip-audit documents that it "requires all requirements are pinned to an exact version") and `--disable-pip` (only valid with hashed requirements or with `--no-deps`) so pip-audit does not build a throwaway venv (https://github.com/pypa/pip-audit). Suggested shape (verify flags locally):
  `uv export --locked --all-groups --no-emit-project --no-hashes -o /tmp/req.txt` then `uv run pip-audit -r /tmp/req.txt --no-deps --disable-pip`.
  - `--all-groups` (or `--dev`, depending on uv version) keeps dev dependencies in the audit, as decided.
  - `--no-emit-project` drops the project itself, which is not on PyPI.
  - `--locked` makes the job fail if `uv.lock` is out of date with `pyproject.toml`, so the audited set is exactly the committed lock.
  - `django-panel-framework` (git/path source, not on PyPI): the export will emit it as a git/URL requirement or editable; pip-audit will skip or error on it. Verify, and if it errors, strip it from the export with `--no-emit-package django-panel-framework`. This matches the idea's "a skip, not a failure".
  - If hashes are emitted (the uv default) one can use `--require-hashes` instead of `--no-deps`, which adds integrity checking. Hash-pinned exports are the pip-audit-preferred mode.
- **C. Dedicated lock readers.** pip-audit `--locked` supports only `pyproject.toml` and `pylock.*.toml`, not `uv.lock`, per its README. `uv export --format pylock.toml` exists in recent uv (verify) but is not needed. Newer uv versions also appear to ship a native `uv audit` command (seen in the uv source listing at https://docs.rs/crate/uv/latest/source/src/commands/project/audit.rs; preview status unknown). Both would be "new tooling", which is out of scope; mention only.

Recommendation for the spec: B is the established pattern because it audits exactly what is locked and removes pip/setuptools/virtualenv noise (about 35 of the 222 findings are tool-env packages). It changes what is audited, though, so it must be an explicit decision: the idea's "Done when" is satisfied either way, but if A is kept, the tool-env packages (pip, setuptools, virtualenv, filelock if only a tool dep) cannot be upgraded through the lockfile and will need either `uv tool`/setup-uv upgrades or documented ignores. Checking whether each flagged package is actually in `uv.lock` (`uv tree --package X --invert`) is the first planning step.

### Targeted upgrades
- `uv lock --upgrade-package NAME` upgrades only that package (and what it forces) while keeping other locked versions; `NAME==X.Y.Z` pins a minimum target. Repeat the flag per package. Then `uv sync --locked` and run the full test suite (https://docs.astral.sh/uv/concepts/projects/sync/ , uv lock docs).
- Upgrade in small groups and commit per group (django alone, weasyprint alone, the rest) so a regression bisects to one bump. Django 6.x and weasyprint 69 -> 70 are the risky ones per idea.md.
- A transitive-only package (e.g. urllib3, certifi, idna, anyio, filelock) can be upgraded with `--upgrade-package` even though `pyproject.toml` does not list it. If `pyproject.toml` has an upper bound blocking the fix, the bound must be raised (this is a `pyproject.toml` edit, not a lock edit).
- Resolve findings by fixed-version number, not by count: 222 findings in 19 packages mostly collapse to one fixed release per package. Read the highest "fix versions" per package from `pip-audit --format json` (or `-f columns`) rather than guessing.
- Because FLS is installed into other projects, a raised floor in `pyproject.toml` (not just in the lock) is what downstream sees. Decide per package whether the lock-only bump is enough (apps pin through FLS, so `upgrade_notes.md` may need an entry, per idea.md).

### `--ignore-vuln` hygiene
- pip-audit documents ignores only for non-actionable reports; it has no built-in expiry (https://github.com/pypa/pip-audit). Expiry must be a convention in this repo.
- Convention to adopt: one ignore per ID, each with a comment on the same or preceding line stating (1) package and affected version, (2) why it does not apply or why no fix exists, (3) review date or trigger ("remove when pip >= X is available"). Put the list in one place (a workflow `env`/shell array or a small checked-in file) so it is easy to review, rather than a long inline command.
- The existing ignore `CVE-2026-3219` (pip, no fix) is the model. Re-check on each scheduled run whether a fix now exists; a stale ignore for a fixed package hides nothing but also teaches people to ignore. Prefer the PYSEC/GHSA id that pip-audit prints, since `--ignore-vuln` accepts aliases but IDs differ per feed.
- If an expiry date check is wanted without new tooling: a comment `# review by 2027-01-31` plus a scheduled run is the lightest option. A script that fails once the date passes is possible but is new tooling beyond the idea's scope.

### CI hygiene for uv
- Use `uv sync --locked` (not plain `uv sync`) so CI fails if the lock is stale (https://docs.astral.sh/uv/guides/integration/github/).
- setup-uv: pin the action and optionally `enable-cache: true`; docs also recommend `require-checksums: true` with an explicit version (same page).

## 2. `manage.py check --deploy` in CI

- The Django docs say `check --deploy` should be run against production settings (`--settings=...`), and `--fail-level WARNING` makes warnings fail the job (https://docs.djangoproject.com/en/stable/ref/django-admin/#check). The current command is correct; idea.md says to leave both failing checks as they are.
- Established practice: supply dummy values for every environment variable the prod settings read, using values that are valid in shape but obviously fake, set in the job `env:`. Never disable a check with `--skip-checks`, `SILENCED_SYSTEM_CHECKS` or a CI-only settings file; that weakens what is being verified. Keep the already-present pattern: `# pragma: allowlist secret` markers on dummy secrets so detect-secrets (pre-commit) accepts them.
- Dummy S3 values: for each alias that `freedom_ls_deployment.E002` flags (`certificates`, `course_media`, `profile_pictures`, `public`, `reports`, `user_uploads`) set the matching `AWS_S3_*_BUCKET_NAME` plus any region/endpoint/key variables `config.settings_prod` reads. The check only needs configuration to resolve to S3 storage; it must not make network calls. Verify by reading `config/settings_prod.py` and the E002 check code to list every variable, and confirm no S3 call happens at settings import or check time (boto3 client creation is lazy; no credentials are needed to construct a storage backend, but verify for the django-storages version in the lock).
- Do not add real AWS credentials; the job has no `secrets:` need. Keep `permissions: contents: read` (add explicit minimal `permissions:` to jobs that lack it; GitHub best practice, https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions).
- Frontend assets: `freedom_ls_reports.W002` is a legitimate check that the compiled Tailwind file exists. Add `npm run tailwind_build` after `npm ci` (the job already installs Node and caches npm). The same step as `tests.yml` presumably uses; reuse its exact command so both workflows build the bundle identically (check `.github/workflows/tests.yml`). Do not commit the compiled CSS to satisfy the check.
- A database is not needed for `check --deploy` unless a check calls the DB; `DB_*` dummy values already exist. `check --deploy` without `--database` does not connect for most checks. Verify if any FLS check queries.
- Order: install uv deps, set up node, `npm ci`, tailwind build, then check.

## 3. Bandit

### Configuration in pyproject.toml
- Settings live under `[tool.bandit]`; Bandit does NOT autodiscover `pyproject.toml`, you must pass `-c pyproject.toml`, and TOML parsing needs the `bandit[toml]` extra (on Python 3.11+ tomllib is used, so the extra is only needed for older Pythons; verify the installed bandit version) (https://bandit.readthedocs.io/en/latest/config.html).
- `exclude_dirs` (YAML/TOML key) is a list of paths. `skips`/`tests` take test IDs; `skips` supports `B101` style entries. Prefer an empty `skips` plus line-level `# nosec` so every suppression has a visible reason at the code.
- Severity/confidence filtering: `--severity-level medium` is a CLI flag (the TOML config has no equivalent key for it that is documented on the config page); keep it in the workflow command.

### `exclude_dirs` glob semantics and pitfalls (from Bandit source, https://raw.githubusercontent.com/PyCQA/bandit/main/bandit/core/manager.py)
- Matching is `fnmatch.fnmatch(path, glob)` against the path exactly as produced by the walk, joined from the scan root (so with `-r .` paths look like `./freedom_ls/form_engine/tests/test_x.py`). No normalisation: `./`, trailing slashes and absolute vs relative matter.
- In `fnmatch`, `*` matches `/` too, so `*/tests/*` matches `./freedom_ls/app/tests/test_x.py` and nested depth. `**` has no special meaning.
- There is also a plain substring test (`x in path`) for every entry. So the bare entry `"tests"` excludes any path containing the text `tests`, e.g. `latests.py` or `contests/`. Over-excludes, never under-excludes. Conversely entries without a wildcard mean "substring".
- Command-line `-x` entries that are directories get `/*` appended; `exclude_dirs` from config do not. This is why `-x ./tests,./.venv` only excluded the top-level tests dir: `./tests` is a substring/prefix of `./tests/...` only, and `./freedom_ls/x/tests/..` does not contain `./tests`.
- The existing `[tool.bandit]` section in this repo (`exclude_dirs = ["tests", "*/tests/*", "*/migrations/*"]`, `skips = []`) would likely already exclude nested tests via the substring and glob rules, but it is ignored by CI (no `-c`) and it does not exclude `.venv`. Add `".venv"` / `"*/.venv/*"` and `node_modules` (with `-r .`, third-party code under `.venv` and `node_modules` would otherwise be scanned; `node_modules` can contain `.py` files). Prefer narrower globs than bare `tests` (e.g. `*/tests/*`, `*/migrations/*`) to avoid the substring over-match; and test exclusion behaviour with `bandit -c pyproject.toml -r . --verbose` or `-v`, which logs "Skipped file" / "Excluding"; also check the `[metrics]` "Files skipped" output.
- Alternative: scan only the package, `bandit -c pyproject.toml -r freedom_ls config manage.py`, which avoids `.venv`/`node_modules` entirely and shrinks the exclusion list. A decision for the plan; scanning `.` matches current CI scope.
- A subtle point: because exclusion by substring is so broad, excluding test directories hides real findings in anything under `tests/`. That is the accepted practice (Bandit's own docs and most projects skip tests, since B101 `assert` is ubiquitous), and the answers.md decision to also fix the two test findings keeps local clean runs possible without exclusion.

### `# nosec` with justification
- `# nosec B108` on the offending line (or the first line of a multi-line statement; Bandit 1.7.x+ attributes findings to the statement's first line, verify for multi-line calls) suppresses only that test; bare `# nosec` suppresses everything and should be avoided. Full names also work (`# nosec hardcoded_tmp_directory`). Use `# nosec B108 - <reason>` or a preceding comment: the config page says to explain why (https://bandit.readthedocs.io/en/latest/config.html). Recent Bandit versions parse the test ids after `# nosec` up to a comma/space separated list; text after the ids is tolerated, but some versions warn about unparsable text, so put the reason on the line above or after `--` (verify against the pinned version).
- Meets idea.md "no finding is silenced without a comment that gives the reason".

### B108 (hardcoded_tmp_directory)
- Flags string literals starting with `/tmp`, `/var/tmp`, `/dev/shm` (and configured prefixes). Remediation: use `tempfile.mkdtemp()`/`NamedTemporaryFile`, or in pytest the `tmp_path` fixture (decided in answers.md). In `freedom_ls/deployment/tests/test_config.py:28,47` replace literal `/tmp/...` with `str(tmp_path / "...")` or `monkeypatch.setenv(..., str(tmp_path))`. If the value is only a fake config string never touched on disk, `tmp_path` is still the cleaner fix. If a test asserts on the literal string output, build the expected value from the same `tmp_path`.
- In application code (not tests) a `/tmp` default for e.g. a cache or upload dir should come from settings/env rather than a literal.

### B613 (trojansource)
- Plugin added in Bandit 1.7.10; flags Unicode bidirectional control characters (U+202A-U+202E, U+2066-U+2069 etc.) in Python source, severity High, CWE-838 (https://bandit.readthedocs.io/en/latest/plugins/b613_trojansource.html). Because severity is High, `--severity-level medium` does not filter it out.
- Remediation (decided): replace literal characters in `freedom_ls/form_engine/tests/test_phone_numbers.py:44` with escapes, e.g. `"U+202E"` / `"U+2066"` in the string literal, so the compiled string is unchanged but the source no longer contains the invisible characters. Good practice beyond the scan: add a comment naming the characters, since the escape is otherwise opaque. Confirm test intent (input containing bidi control characters is rejected/stripped) is unchanged by running that test. B613 scans the whole file bytes, so a literal in a comment also triggers it.
- Do not `# nosec` B613: Trojan Source characters are exactly what the check exists to catch; escape instead.

## 4. Keeping the workflow green and findings noticed

- **Fix the baseline first, then enforce.** A job that fails on every run trains people to ignore it. The target is zero known findings plus documented ignores, so any red run is new.
- **Fail on new findings, not on a backlog.** Where a backlog cannot be fixed immediately, pip-audit ignores with reasons are the baseline; Bandit has `--baseline report.json` support (compares against a saved JSON report and reports only new issues, https://bandit.readthedocs.io/en/latest/man/bandit.html) but a checked-in baseline file hides findings and is not needed once the three findings are fixed. Prefer a clean pass over baseline files.
- **Scheduled runs.** `security.yml` already has `schedule: '0 6 * * 1'` (weekly). This is the right mechanism: new CVEs against an unchanged lockfile turn the job red without a push. Keep it. A scheduled workflow only runs on the default branch, and GitHub disables scheduled workflows after 60 days of repo inactivity on public repos (https://docs.github.com/en/actions/using-workflows/events-that-trigger-workflows#schedule). Failure notifications of scheduled runs go to the user who last edited the cron line, so make sure someone is notified (watch settings or a notification step; the latter is new tooling, mention only).
- **SARIF upload.** Bandit and Semgrep jobs upload SARIF with `if: always()`, so findings land in Code Scanning even when the step fails; `security-events: write` is already set. Note that Bandit's step would also fail on forks/PRs from forks (no write token); out of scope.
- **Job independence.** Keep jobs separate (as now) so one failing tool does not mask the others; consider `fail-fast` irrelevant since no matrix.
- **Pin for reproducibility but keep fresh.** Pin tool versions loosely (dev group in `uv.lock` already pins bandit and pip-audit) so a tool upgrade does not turn the job red on an unrelated PR; upgrades then arrive via explicit `uv lock --upgrade-package` commits.
- **Branch protection.** To make "Security Checks passes on a pull request into main" meaningful, mark the jobs as required status checks (repo setting, outside the repo files; mention to the user).
- **Dependabot / Renovate** (OUT of scope, mention only): they automate the targeted bumps in section 1 and Dependabot also supports `uv` ecosystem (https://docs.github.com/en/code-security/dependabot/ecosystems-supported-by-dependabot/supported-ecosystems-and-repositories). `dependabot.yml` is configuration rather than a new security check, but idea.md rules out new tooling, so leave to a follow-up idea.

## Suggested plan skeleton (inputs to the spec, not decisions)
1. Reproduce each job locally (`pip-audit` json output, `check --deploy` with the CI env, `bandit -c pyproject.toml -r . --severity-level medium`).
2. Per flagged package, determine whether it is in `uv.lock` and its fixed version; upgrade with `--upgrade-package`, group commits, run full test suite after Django and weasyprint bumps; add `upgrade_notes.md` entry if floors change.
3. Decide installed-env vs `uv export` audit input; document each remaining `--ignore-vuln` with reason and review date.
4. Add dummy S3 env vars and the Tailwind build step to `django-check-deploy`; do not touch the check code.
5. Fix `[tool.bandit]` globs, add `.venv`/`node_modules`, switch CI to `-c pyproject.toml`; fix B108 with `tmp_path` and B613 with `\u` escapes; `# nosec BXXX <reason>` only for anything left in app code.
6. Push on a branch, confirm all four jobs green on a PR and on a manual `workflow_dispatch`/schedule-equivalent run (note `workflow_dispatch` is not currently a trigger).

## Sources
- https://bandit.readthedocs.io/en/latest/config.html
- https://bandit.readthedocs.io/en/latest/plugins/b613_trojansource.html
- https://raw.githubusercontent.com/PyCQA/bandit/main/bandit/core/manager.py
- https://github.com/pypa/pip-audit
- https://docs.astral.sh/uv/concepts/projects/export/
- https://docs.astral.sh/uv/guides/integration/github/
- https://docs.rs/crate/uv/latest/source/src/commands/project/audit.rs (existence of a native audit command, not read in detail)
- https://docs.djangoproject.com/en/stable/ref/django-admin/#check (from background knowledge, not fetched)
- GitHub docs on schedule events, Dependabot ecosystems, Actions hardening (from background knowledge, not fetched)

Not verified from a source: exact pip-audit flag combination with `uv export`; `# nosec` trailing-text parsing in the pinned Bandit; `--severity-level` absence from TOML config; django-storages behaviour with dummy buckets.

status: ok
