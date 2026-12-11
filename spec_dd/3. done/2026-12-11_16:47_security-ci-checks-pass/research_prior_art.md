# Prior art: security-ci-checks-pass

## Here (spec_dd, workflows, repo)

### Earlier spec: `3. done/2026-03-13_21:21_security-audit`

- It created `.github/workflows/security.yml`. The spec (`1. spec.md` s4.1) and plan (task 4.1) ran Bandit as `bandit -r . -x ./tests -f sarif -o bandit.sarif --severity-level medium`. They ran pip-audit via `pypa/gh-action-pip-audit@v1.1.0`. The live workflow has since moved to `uv run pip-audit --ignore-vuln CVE-2026-3219`, after `uv sync`.
- The same spec (s5.2, plan task 5.2) also added `[tool.bandit] exclude_dirs = ["tests", "*/tests/*"]` to `pyproject.toml`. The live section reads `exclude_dirs = ["tests", "*/tests/*", "*/migrations/*"]` and `skips = []`.
  - Only the pre-commit hook (`.pre-commit-config.yaml`, `bandit[toml]`) reads that section.
  - CI never passes `-c pyproject.toml`, and its own `-x ./tests,./.venv` replaces the config's exclusions. This is the gap in the idea.
  - The earlier spec had no `.venv` exclusion and no deploy-check env design. Nothing in it records why `-x ./tests` was chosen over the config.
- The `check --deploy` job was in the original design ("`manage.py check --deploy`" in `0. idea.md` line 37). It predates the `freedom_ls_deployment.E002` per-alias storage checks and `freedom_ls_reports.W002` (Tailwind bundle), which came later. The job's env block was never updated for them.
- The earlier spec decided Bandit and pip-audit would block merge on high/critical findings. It left no QA report, `ignore-vuln` policy or upgrade policy.
- Docs `docs/product/security-and-data-handling.md:34` already tells readers that pull requests run the security workflow and a `check --deploy` job that fails on warnings. That is currently untrue, which is a reason to fix it.
- `docs/deployment-security-checklist.md` (lines ~128-250) documents that `check --deploy` flags an unset `AWS_S3_*_BUCKET_NAME` (E002) as intended behaviour. This agrees with the idea's "leave the checks as they are".

### Other specs and dependency history

- No other spec, idea, QA report or roadmap entry touches pip-audit, `--ignore-vuln` or CVE-2026-3219 apart from the security-audit spec. The roadmap line 144 is this spec.
- `3. done/2026-03-12_07:10_upgrade-to-django-6` is the only Django upgrade precedent (5.2.9 to 6.0). Its recorded decisions:
  - It would stop entirely if django-cotton were incompatible.
  - django-stubs had no 6.0 release at the time.
  - It switched to Django's native template partials and ran the full suite.
  - A 6.0.x patch upgrade is lower risk than that one, and nothing in the spec dir records a patch-bump breakage.
- The `django>=6.0.4,<6.1` pin in `pyproject.toml` means a patch bump needs no `pyproject.toml` change. Only `uv.lock` moves. `weasyprint>=69.0` also allows 70 without a `pyproject.toml` change.
- `django-panel-framework` is a git dependency (`git+https://github.com/preludetech/django-panel-framework.git@v0.7.0`), so pip-audit will skip it. That matches the idea.
- I searched all of `spec_dd/**/upgrade_notes.md` (about 170 files) for pip-audit, "dependency bump" and Django or WeasyPrint versions. No earlier entry records a lockfile or security bump, so there is no template for an upgrade note about this. The pin-through-FLS framing in the idea would be a first.
- Two pieces of code have to be re-checked on a weasyprint 69 to 70 upgrade (see Elsewhere):
  - `freedom_ls/reports/render.py` `_restrictive_url_fetcher` (lines 263-320) is a security control with a custom fetcher. Its docstring records an empirical check against WeasyPrint 69.0: a plain exception raised from a fetcher is logged and swallowed, and only `FatalURLFetchingError` propagates.
  - `freedom_ls/base/images.py` and the tests in `freedom_ls/base/tests/test_images.py` and `freedom_ls/content_engine/tests/test_images.py` depend on WeasyPrint setting Pillow's process-global `LOAD_TRUNCATED_IMAGES`. A Pillow upgrade (42 findings) together with a WeasyPrint upgrade touches exactly this.
- Marker detail: WeasyPrint tests carry `@pytest.mark.weasyprint`. They are skipped in the default run and in the targeted tiers, and they run in the CI `unit-*` jobs, which have the Pango libs (`tests.yml:110`). A local default `uv run pytest` will therefore not exercise the weasyprint upgrade. Run `-m weasyprint`, or rely on CI's unit tiers.

## Elsewhere

### Bandit `exclude_dirs` and nested directories

- From a read of Bandit's `core/manager.py` on main (fetched via a summarising tool, so re-verify against the installed version) <https://raw.githubusercontent.com/PyCQA/bandit/main/bandit/core/manager.py>:
  - Exclusion is per file, not per directory (`os.walk` is never pruned).
  - Each path is built with `os.path.join(root, filename)`, so under `-r .` it starts with `./`.
  - A path is excluded if `fnmatch.fnmatch(path, glob)` matches any entry, or if any entry occurs as a plain substring of the path.
  - Config values are used as-is.
- Consequences for the existing config `["tests", "*/tests/*", "*/migrations/*"]`:
  - `"tests"` is a substring test, so it would already exclude every path containing the text `tests`, including `freedom_ls/*/tests/`. It also excludes anything else that merely contains "tests" (for example a module named `contests.py`, or `latest_status`... no, only the literal "tests").
  - `"*/tests/*"` matches `./freedom_ls/x/tests/test_a.py`.
  - So the section as written probably does work once CI passes `-c pyproject.toml`. The idea's "fix the globs if they don't match" may need no glob change, but verify with `bandit -c pyproject.toml -r . -v`. The broad substring match is a caveat: it can hide real application files with `tests` in the path, and it makes `# nosec` or glob precision unnecessary only by accident.
  - The CI `-x ./tests` is not a glob and has no `/*`, so it matches by substring `./tests` and misses `./freedom_ls/*/tests/`. That agrees with the idea's symptom.
  - If the CLI `-x` is kept instead, Bandit only appends `/*` to directories that exist on disk, so a glob like `*/tests/*` must be written out.
- Known upstream confusion (mirrors, not authoritative):
  - Issue #528 asks for `exclude_dirs: ["foo"]` to match `bar/foo` as well, which shows semantics were unclear <https://github-redirect.dependabot.com/PyCQA/bandit/issues/528>.
  - Bandit 1.6.0 stopped honouring excluded dirs, and OpenStack Keystone pinned away from it <https://lightrun.com/answers/pycqa-bandit-bandit-160-no-longer-respects-excluded-directories>, <https://git.openstack.org/openstack/keystone/commit/82d8adbf4a2f1e0e19f71ca81e8c9022157a9cba>.
  - Config-file exclusions being ignored when `-r` is used, with CLI patterns working <https://lightrun.com/answers/pycqa-bandit-exclude-paths-in-config-file-ignored-if-passing-specific-files-to-bandit-cli>.
  - A Stack Overflow report that a `[tool.bandit]` table is ignored unless Bandit is run with `-c pyproject.toml` <https://kiwix.lema.org/stackoverflow.com_en_all_2023-11/questions/70565845/bandit-issue-with-pyproject-toml>. This is the root cause here: Bandit does not auto-discover `pyproject.toml`.
- A `# nosec` comment suppresses a finding at that line, so any use needs a reason on the same line, per the idea's done-when.

### pip-audit with uv, and git or unpublished dependencies

- pip-audit looks up each installed package and version on PyPI. A dependency not on PyPI is reported as unauditable and skipped, not failed (pypa/pip-audit issue #599, CPU torch builds) <https://redirect.github.com/pypa/pip-audit/issues/599>. This matches the idea's "that is a skip, not a failure". In its default output the skip is printed as a warning and does not change the exit code. Confirm the exit code in the first CI run, and avoid `--strict`, which turns skips into failures.
- I found no pip-audit flag to silence the skip message, and none is needed.
- Astral has shipped `uv audit` as a native alternative <https://astral.sh/blog/uv-audit>. Moving to it is out of scope (new tooling), but worth a note for later.
- pip-audit audits the installed environment. The CI job runs `uv sync`, which installs the default dev group, so dev dependencies are covered. This matches the answers file. pip, setuptools and virtualenv appear in the findings because they sit in the venv, not because the project depends on them. If any have no fixed release, they need an `--ignore-vuln` with a reason, as pip does now for CVE-2026-3219.

### WeasyPrint 69 to 70

- v70.0 is a security release (CVE-2026-55073, GHSA-r543-q48m-4c9j) <https://github.com/Kozea/WeasyPrint/releases/tag/v70.0>. Per the release notes (summarised, so re-verify):
  - EPS images are no longer rendered.
  - "The original URL fetcher is always used when one is available."
  - Unknown `render` and `write_pdf` options now log an error.
  - Old deprecations were removed, and fontTools subsetting has a new deprecation warning.
  - Dotted and dashed borders are drawn differently (stroked dashes), `box-shadow` is added, and there are many layout and table fixes.
  - No breaking-change section is published, and the release points to a blog post.
- Risk for this repo:
  - The URL-fetcher line is the one to read carefully, because `_restrictive_url_fetcher` passes `url_fetcher=` to `weasyprint.HTML`. After the upgrade, confirm the existing SSRF and local-file tests still fail loudly, and that `FatalURLFetchingError` still propagates.
  - The report CSS and layout may render slightly differently (borders, tables). The Playwright layout test `freedom_ls/educator_interface/tests/playwright/test_cohort_report_layout.py` is marked `weasyprint`.
- Other mirrors: <https://newreleases.io/project/github/Kozea/WeasyPrint/release/v70.0>.

### Django 6.0.x patch upgrade

- I did not find a published breakage list for a 6.0.4 to later 6.0.x bump. Django policy is that security patch releases carry no intentional behaviour change, so the main risk is third-party packages (cotton, unfold, panel-framework), not Django. The `<6.1` pin keeps the upgrade inside 6.0.x.
- Django had 20+ CVEs in 2024 to 2025, with repeated SQL-injection variants (the earlier spec's `research.md`). 25 Django findings in this audit is consistent with several months without a lock refresh. The upgrade should land on the latest 6.0.x.

## Takeaways for the spec

- The CI gap is that Bandit is not told to read `pyproject.toml`. Passing `-c pyproject.toml` (already decided) is the standard fix. Verify it with `-v` rather than assuming a glob change.
- Keep the Bandit `"tests"` entry only if its substring behaviour is acceptable. A more exact `*/tests/*` and `./tests/*` is stricter and clearer.
- Mark `-m weasyprint` tests as an explicit step in the upgrade verification, since the default run skips them.
- `upgrade_notes.md` has no precedent for a dependency-only spec. A note is only needed if the upgrade changes something a concrete project must act on (for example a WeasyPrint API or CSS change).

status: ok
