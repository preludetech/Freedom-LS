The Security Checks workflow (`.github/workflows/security.yml`) has failed on every push to `main` since 5 May 2026. Because it is always red, a new security finding goes unnoticed. The Tests workflow passes, so the failure is in the security tooling, the dependencies and the CI setup, not in behaviour.

Three of its four jobs fail, each for its own reason. Semgrep passes. Every finding below is from run 48363237277 on `2f99f495a`.

## Dependency Audit (pip-audit)

`uv run pip-audit --ignore-vuln CVE-2026-3219` reports 222 known vulnerabilities in 19 packages:

| Package | Findings |
|---|---|
| pillow | 42 |
| filelock | 36 |
| pypdf | 26 |
| django | 25 |
| virtualenv | 23 |
| pyjwt | 18 |
| sqlparse | 9 |
| cryptography, urllib3 | 7 each |
| pip | 6 |
| pymdown-extensions | 4 |
| msgpack, setuptools | 3 each |
| anyio, brotli, certifi, dnspython, idna, weasyprint | 2 each |

`django-panel-framework` cannot be audited because it is not on PyPI. That is a skip, not a failure.

Direction: upgrade the locked versions (`uv lock --upgrade-package ...`, or a full `uv lock --upgrade`) to the fixed releases, then run the full suite. Django and weasyprint (69 → 70) are the upgrades most likely to break something. A finding with no fixed release gets its own `--ignore-vuln` entry, with a comment saying why, the way CVE-2026-3219 already has one. Concrete projects pin through FLS, so `upgrade_notes.md` may need an entry.

## Django Deployment Check

`manage.py check --deploy --fail-level WARNING --settings=config.settings_prod` fails with:

- `freedom_ls_deployment.E002` once for each storage alias (`certificates`, `course_media`, `profile_pictures`, `public`, `reports`, `user_uploads`). No `AWS_S3_*_BUCKET_NAME` variable is set in the job, so each alias resolves to local filesystem storage.
- `freedom_ls_reports.W002`: the compiled Tailwind bundle `vendor/tailwind.output.css` cannot be found. The job runs `npm ci` but never `npm run tailwind_build`.

Direction: give the job dummy bucket names (and whatever other S3 settings `config.settings_prod` reads) and add a Tailwind build step. Both system checks are correct; leave them as they are.

## Bandit SAST

`bandit -r . -x ./tests,./.venv` excludes only the top-level `tests/` directory, not the `tests/` packages inside each app. Run locally, it finds three issues at medium severity or above, all in test files:

- `freedom_ls/deployment/tests/test_config.py:28` and `:47`: B108, hardcoded `/tmp` path.
- `freedom_ls/form_engine/tests/test_phone_numbers.py:44`: B613, trojan-source (bidirectional Unicode characters in the source).

The CI run may find more than this, because it scans the whole checkout. The SARIF upload holds the full list.

Direction: exclude every app's `tests/` directory from Bandit (with a glob or a `[tool.bandit]` section in `pyproject.toml`), then fix or `# nosec` with a reason anything that remains in application code. For B613, use a `\u` escape instead of the literal bidirectional characters.

## Done when

- Security Checks passes on `main`, and on a pull request into `main`.
- No finding is silenced without a comment that gives the reason.

## Out of scope

- New security tooling or new checks.
- Publishing `django-panel-framework` to PyPI so it can be audited.
- The Claude Code Review workflow failure on pull requests.
