# Research: known complaints about this kind of work

Scope: pip-audit, Bandit, `manage.py check --deploy` in CI, and security workflows that stay red. Web search was thin on direct hits. Items marked (unverified) come from general knowledge and need a local check before the spec relies on them.

## pip-audit

- **Environment mode vs lockfile mode.** `pip-audit` with no source audits the installed environment. That includes tools that are not project dependencies (pip, setuptools, virtualenv, filelock) and anything `uv sync` put there, such as the dev group. A pip-audit maintainer answered a false-positive report by asking the reporter to retry with a requirements file or another source, because the report came from environment mode (https://redirect.github.com/pypa/pip-audit/issues/621). For FLS, this matches the idea: virtualenv (23), filelock (36), pip (6) and setuptools (3) are probably dev or tool packages. The answers file already decides to keep dev dependencies in the audit and upgrade them. The remaining choice is which tool versions are pinned in the lockfile.
- **Counts are inflated.** pip-audit counts every advisory ID, with aliases (GHSA, CVE, PYSEC) as separate rows. Many findings per package, such as 42 for pillow, usually clear with one upgrade. Plan upgrades per package, not per finding.
- **No fix version.** Findings with no fixed release can only be handled with `--ignore-vuln ID`. The usual complaint is that the ignore flag has no place for a reason or an expiry, so ignores pile up silently. Keep one comment per ID, as CVE-2026-3219 already does. (`--ignore-vuln` docs: https://pypi.org/project/pip-audit/)
- **Unauditable sources.** Packages that are not on PyPI (git or local path) are reported as skipped, not as failures. Without `--strict`, a skip does not fail the run. The idea treats `django-panel-framework` as a skip. Do not add `--strict`. (unverified: exact skip wording by version)
- **Alternatives.** Astral now ships a built-in `uv audit` (https://astral.sh/blog/uv-audit), which audits the lockfile. Adding it would be new tooling, which the idea puts out of scope. It is worth noting only because the lockfile-vs-environment difference is its main selling point.
- **Upgrade breakage.** Mass upgrades to clear findings are the usual way the next problem starts. Targeted `--upgrade-package` (the decision in answers.md) limits that, but transitive packages may force others to move. Run the full suite after each upgrade group, with Django and weasyprint last.

## Bandit

- **Config is not read unless asked.** For TOML, Bandit only reads `[tool.bandit]` from `pyproject.toml` when you pass `-c pyproject.toml`. The docs say the TOML file has to be given explicitly with `-c`, and `exclude_dirs` is supported in YAML and TOML only (https://bandit.readthedocs.io/en/1.9.3/config.html). This is the cause of the idea's "section ignored" symptom. A related GitHub discussion reports `targets` in the config being ignored and `-r .` scanning venv and tests (https://www.github.com/PyCQA/bandit/discussions/1108).
- **Glob matching on nested dirs.** `exclude_dirs` entries are matched against paths with fnmatch-style globs, so a bare `tests` or `./tests` matches only the top-level path, and nested `freedom_ls/*/tests` needs a glob such as `**/tests` or `*/tests/*`. No source found states this precisely (unverified). Test it locally: run `bandit -c pyproject.toml -r . -f txt` and confirm that no path under `*/tests/*` appears.
- **CLI vs config precedence.** `-x` on the command line replaces `exclude_dirs` from the config instead of merging with it (unverified). CI passes `-x ./tests,./.venv`, so it is the only exclusion CI sees. Drop `-x` when moving to `-c pyproject.toml`, and put `.venv` in the config.
- **Test-file noise.** B101 (assert) and B108 (hardcoded `/tmp`) are the commonly cited false positives in test code, and B101 is the standard reason projects skip tests entirely. Excluding test dirs is the common fix. Answers.md also fixes the two B108 sites and the B613 site, which is fine and removes risk if the exclusion glob later breaks.
- **`# nosec` abuse.** A bare `# nosec` silences every check on the line, including checks added by later Bandit versions. Use `# nosec B###` plus a reason comment. This fits the idea's rule that no finding is silenced without a reason. (unverified: exact version behaviour)
- **Whole-checkout scan.** `-r .` scans `node_modules`, `.venv`, build output, and `spec_dd` or demo content in CI. The idea notes CI may find more than local runs. Exclude `node_modules`, `.venv`, and any vendored or generated directory in the config, then compare the CI SARIF list against a local run.

## `manage.py check --deploy` in CI

- **Needs prod-like environment.** The check needs production settings and production-shaped values. Django's docs say to run it against the production settings (https://docs.djangoproject.com/en/6.0/howto/deployment/checklist/). A real SECRET_KEY should not go in CI, so CI uses dummy values. A weak dummy key triggers `security.W009` (short, low-entropy or `django-insecure-` prefix), so the dummy needs 50+ characters, 5+ unique characters, and no insecure prefix. (unverified: exact thresholds in Django 6)
- **Dummy values can mask real mistakes.** Setting dummy buckets or keys in CI proves only that the settings parse. It does not prove production has them. The idea's own system checks (`freedom_ls_deployment.E002`) are the guard for that, and they are correct as is. Keep the dummy values in the workflow file with a comment saying they are fake, and do not touch the checks.
- **Warnings that only matter in prod.** HSTS, SSL redirect and secure-cookie checks (W004, W008, W012, W016) depend on env vars. With `--fail-level WARNING`, a missing env var fails CI even when production sets it. Set those env vars in the job to the production-like values, not silence the checks.
- **Build artefacts.** `freedom_ls_reports.W002` fails because the Tailwind bundle is not built. This is the common "check depends on a build step" complaint. Add the build step. Do not skip the check.
- **Database not needed** for `check --deploy` unless `--database` is passed, so CI need not start Postgres. (unverified for FLS settings; confirm that `settings_prod` imports without a DB)

## Alert fatigue: workflows that stay red

- A security job that has been red for months is ignored, and new findings disappear into the noise. The idea names this as the core problem (red since 5 May 2026).
- Common ways such jobs go bad again after a clean-up:
  1. A new advisory lands for a pinned package, and the job fails on an unrelated PR. A scheduled run (cron) catches this on `main` separately from PRs. That would be a workflow-trigger change and may be new scope; list it as an open question, not a task.
  2. Ignore lists grow with no reasons and no review date. Keep one comment per ID, stating why and when to revisit it.
  3. Failing for informational or skipped output, such as the non-PyPI skip. Keep that a skip.
  4. Gating PRs on checks that depend on external advisory data. This is the main flakiness source for pip-audit. A network failure to PyPI or OSV must not look like a vulnerability. (unverified: pip-audit's exit code on service errors)
- "Done when" in the idea (passes on `main` and on a PR) covers the first fix. Verify it with a PR run and with a second push to `main` before closing.

## Implications for the spec

1. Run Bandit with `-c pyproject.toml` only, drop `-x`, and test the nested-test glob locally against the full list.
2. Keep the pip-audit command as it is, add `--ignore-vuln` entries only with reasons, and do not add `--strict`.
3. Give `check --deploy` dummy env values (documented as fake) and a Tailwind build step, and leave the checks alone.
4. Check the upgrade order: smaller packages first, then Django and weasyprint, running the suite after each group.
5. Open question: does a scheduled run belong in this spec? The idea says no new checks, so default to no.

## References

- https://bandit.readthedocs.io/en/1.9.3/config.html
- https://www.github.com/PyCQA/bandit/discussions/1108
- https://redirect.github.com/pypa/pip-audit/issues/621
- https://pypi.org/project/pip-audit/
- https://astral.sh/blog/uv-audit
- https://docs.djangoproject.com/en/6.0/howto/deployment/checklist/

status: ok
