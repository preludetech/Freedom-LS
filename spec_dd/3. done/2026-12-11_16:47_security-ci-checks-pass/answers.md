# Answers: security-ci-checks-pass

Asked by `/sdd:start` before the spec was written.

- Q: How should the locked dependencies be upgraded to clear the pip-audit findings: targeted `uv lock --upgrade-package` per flagged package, or a full `uv lock --upgrade`? → A: Targeted, one `--upgrade-package` per flagged package, to its fixed release (asked up front)
- Q: `pyproject.toml` already has a `[tool.bandit]` section that CI ignores (the job passes its own `-x` and no `-c`). Should CI read that section, or keep the exclusions in a CLI glob? → A: CI runs Bandit with `-c pyproject.toml` so local runs and CI share one config, and the section's globs are fixed if they don't match (asked up front)
- Q: Once test directories are excluded, fix the test-file findings (B108 `/tmp` paths in `freedom_ls/deployment/tests/test_config.py`, B613 bidi characters in `freedom_ls/form_engine/tests/test_phone_numbers.py`) anyway? → A: Fix both: `tmp_path` instead of `/tmp`, and a `\u` escape instead of the literal bidi characters (asked up front)
- Q: pip-audit runs after `uv sync`, which installs the dev group. Should the audit keep covering dev dependencies? → A: Yes, keep dev dependencies in the audit and upgrade them too (asked up front)
- Q: The B108 tests in `freedom_ls/deployment/tests/test_config.py` assert a setting's `/tmp/...` default and write no file, so `tmp_path` would change what they prove. How should B108 be cleared? → A: Assert against the declared `Setting` default in `freedom_ls/deployment/config.py` instead of repeating the literal; this replaces the `tmp_path` answer above (asked by `/sdd:spec_from_idea` after the codebase research)
- Q: 15 of the 20 existing `# nosec` comments in application code give no reason. Add reasons to those too? → A: Yes, every `# nosec` in application code gets a reason (asked by `/sdd:spec_from_idea` after the codebase research)
- Q: Asserting the heartbeat setting equals its declared default is always true, so it can never fail. How should the B108 tests clear B108? → A: Keep the `/tmp/...` literals so the tests pin the real defaults; each `# noqa: S108` gains a reason. This replaces both earlier B108 answers (asked in the `/sdd:spec_from_idea` review batch)
- Q: Apply the cut-list review's recommended option for each of its 21 editorial suggestions? → A: Apply all (asked in the `/sdd:spec_from_idea` review batch)
