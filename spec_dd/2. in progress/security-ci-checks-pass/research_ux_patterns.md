# Research: ux_patterns (developer experience for security CI)

There is no end-user UI. The readers are maintainers reading CI results and downstream maintainers upgrading FLS. Little applies beyond the patterns below. These come from general knowledge of the tools, and I did not re-fetch the pages.

## 1. Presenting CI results

- **Job names say the tool and the question.** Keep the existing names (Dependency Audit, Django Deployment Check, Bandit SAST, Semgrep). Don't rename them: renamed jobs break branch-protection required-check settings.
- **Fail loudly, keep one signal.** The workflow is red on every push, so people ignore it. The "done when" (green on `main` and on PRs) matters more than any presentation change. Don't add `continue-on-error` to get green.
- **SARIF upload to code scanning** (`github/codeql-action/upload-sarif`) is already in place for Bandit. It surfaces findings as PR annotations and in the Security tab. Two details:
  - Upload with `if: always()` so findings appear even when Bandit exits non-zero.
  - Give each tool its own `category`, so results from different tools don't overwrite each other.
  - Docs: https://docs.github.com/en/code-security/code-scanning/integrating-with-code-scanning/uploading-a-sarif-file-to-github
- **Step summary is optional.** Writing a short table to `$GITHUB_STEP_SUMMARY` (package, installed version, fixed version) makes pip-audit failures readable without opening the raw log. It is new tooling, so it is out of scope unless trivial. `pip-audit --format markdown` produces this table directly.
  - Docs: https://docs.github.com/en/actions/using-workflows/workflow-commands-for-github-actions#adding-a-job-summary
- **Dummy settings in CI need a label.** The deployment-check job gets dummy `AWS_S3_*_BUCKET_NAME` values. Put them in a single `env:` block with a comment: "dummy values, only so the system check can resolve storage aliases". A reader then won't mistake them for real config.

## 2. Documenting ignored vulnerabilities

Match the existing `CVE-2026-3219` convention (one `--ignore-vuln` per ID, with a comment). Each entry should state:

- the advisory ID (and the GHSA alias if pip-audit prints one),
- the package and the installed version,
- why it is ignored: no fixed release, not reachable in FLS, or dev-only,
- a revisit trigger or date, for example "drop when pillow >= X ships", or a re-check date.

Practical points:

- Inline comments above each flag in the workflow keep the reason next to the ignore. A long single-line `run:` makes this hard, so put each flag on its own line with a trailing `\`, or move the list to a small file.
- Same rule for Bandit: `# nosec B###` plus a reason on the same line, for example `# nosec B108 - <reason>`. The "done when" already requires this.
- Prefer upgrading to ignoring. Each ignore is a debt line that someone must remove later.

## 3. Local runs matching CI

- **One config file.** Answers already decide that CI uses `bandit -c pyproject.toml`. Bandit only reads TOML with `-c` when the file is TOML, and it needs the `bandit[toml]` extra. Check that the extra is installed in the dev group.
- **Exclude globs.** `exclude_dirs` in `[tool.bandit]` matches path fragments. A pattern like `"*/tests/*"` covers per-app `tests/` packages. Confirm with a local run that prints which files were scanned (`-v`).
- **A documented local command.** Put the exact commands for the audit, the deployment check and Bandit in one place, such as the README or the contributing docs. Copy the CI command lines verbatim, including the env vars for the deployment check. Where the CI job needs dummy env vars and a Tailwind build, say so.
- **Optional wrapper.** A single script or `make` target that runs all three is a convenience. It adds a second place to keep in sync with the workflow, so skip it unless asked. Don't build functionality that wasn't requested.
- **Pre-commit.** Not needed here. These checks are slow or need network, and new tooling is out of scope.

## 4. Telling downstream projects about upgrades

- Concrete projects pin through FLS, so an upgrade of Django, weasyprint (69 to 70) or pillow can change their resolved versions. Add an entry to `upgrade_notes.md` for any major or behaviour-changing bump. Keep each entry to: what changed, who is affected, and what action to take (or "none").
- List only the packages that moved a major version, or ones with a known breaking change. A full 19-package table is noise. Say that patch/minor bumps are security fixes with no action required.
- Note the new minimum versions if `pyproject.toml` lower bounds changed. Downstream projects that pin an older version will see a resolver conflict, and the note should say so.
- Make the note findable: reference the spec or commit so a reader can trace the reason.
- Keep a changelog-style tone (Keep a Changelog: https://keepachangelog.com/en/1.1.0/ has a "Security" category that fits).

## Summary of recommendations for the spec

1. Keep job names; upload SARIF with `if: always()` and a per-tool `category`.
2. Every ignore (pip-audit or `# nosec`) carries ID, package/version, reason, and revisit trigger.
3. CI runs `bandit -c pyproject.toml`; verify the TOML extra and the glob locally.
4. Document the three CI commands, with their env vars, for local use. No wrapper script.
5. Add an `upgrade_notes.md` entry for major-version moves only, with an action line each.

status: ok
