# Worklist: move-generic-plugins-to-control-plane

File-level detail for `/sdd:plan_from_spec`. `1. spec.md` holds the rules. This file holds the
lists and mechanics found while writing and reviewing it. `research_codebase.md` has the full
inventory with line numbers.

## History graft

- `git-filter-repo` is not installed. Install it as a uv tool (`uv tool install git-filter-repo`).
- Run it on a fresh `git clone --no-local` of FLS, never the live checkout. Keep every path each
  plugin's files have had. Find them with
  `git log --follow --name-status -- claude_plugins/<dir>/.claude-plugin/plugin.json` and the same
  on long-lived skill files. Known earlier paths: `claude_plugins/django-stack-claude-plugin/`, the
  pre-split `fls-claude-plugin/`, and `.claude/skills/` for `productivity`'s skills. Rename each
  one to `plugins/<dir>/` with `--path-rename`.
- Merge into a branch off control_plane_plugins `main` with `--allow-unrelated-histories`, then
  merge to `main`. Leave the unmerged local branches `add-prelude-tutorial-plugin` and
  `reg-mirror-hardening` alone.
- Re-run the filter just before the final merge, so FLS commits made in the meantime come along.
- Drop or prefix any FLS tags the filter carries.

## productivity into writing

- `git mv` the `answer` skill into `plugins/writing/skills/`.
- `unslop/SKILL.md`, `writing-for-agents/SKILL.md` and `writing-for-agents/SKILL-MECHANICS.md`
  already exist in `writing` at the same paths, so `git mv` fails. Copy `productivity`'s text over
  them in a commit that says `productivity`'s copy was kept. Diff `SKILL-MECHANICS.md` first.
- `productivity/commands/init.md` and `productivity/templates/settings.json` are not carried over.
- Delete `plugins/productivity/` in its own commit.

## Tests that move

Each moves to `plugins/<dir>/tests/`.

- `ds`: `test_check_test_mirroring`, `test_generate_app_map`, `test_select_tests`, `test_run_tests`,
  `test_full_run_record` (imports helpers from `test_select_tests`), `test_ds_run_record`,
  `test_install_pre_commit_hook`, `test_reap_playwright_mcp`, `test_rebase_lost_change_check`,
  `test_select_tests_wrapper`.
- `sdd`: `test_check_diagrams`, `test_compress_screenshots`, `test_design_screenshots` (unit and
  `tests/playwright/` variants), `test_land_on_main`, `test_measure_prompt_size`,
  `test_python_with`, `test_qa_scripts`, `test_roadmap`, `test_upstream_change_scan`,
  `test_checkpoint_prompts`, `test_do_qa_split`, `test_failed_only_rerun_prompts` (imports from
  `test_rebase_prompts`), `test_rebase_prompts`, `test_sdd_portability` (keeps its ban on
  `fls-dev` and `xpkg` names, which is the test's purpose).
- `plugin-base`: `test_plugin_base_init`.
- Split `test_test_tiers`. The tier-definition failure cases and the ds/sdd pytest-invocation
  allowlist move. The `fls-dev`/`extracted-packages` scan and its allowlist stay in FLS.

Rewrites the move needs:

- `test_checkpoint_prompts.py:150,171` and `test_rebase_prompts.py:21` read FLS's
  `.claude/sdd/config.md`. Point them at a fixture config, or the plugin's `templates/config.md`.
- `test_reap_playwright_mcp.py:26`, `test_rebase_lost_change_check` and
  `test_select_tests_wrapper.py:18-22,120` run FLS's committed `.claude/ds/scripts/` wrappers.
  Generate the wrapper from `templates/wrapper_scripts/` into `tmp_path` instead.
- Delete `pytestmark = pytest.mark.dev_tooling` from moved files. Register the `playwright` marker
  and deselect it by default.
- Copy the shared helpers `_script_trees.py`, `stub_tools.py`, `plugin_markdown.py` and
  `portability_helpers.py`. FLS keeps its own copies.

## Tests that stay in FLS and need a change

- `test_removed_commands`: it greps the whole FLS repo, so it is an FLS check. It stays.
- These skip with a message naming the config key when the plugin directory is missing:
  - `test_fls_test_tiers.py` reads `select_tests.py` through `ds directory`.
  - `test_check_test_partition.py` and `test_remote_full_run.py` need `ds_runner` through
    `ds directory`.
  - `test_update_concrete_projects.py:16-17` reads `do_qa.md` and `roadmap.md` through
    `sdd directory`.
- `test_user_docs_fls_wiring.py:227` asserts the user-docs Todo helper line. Update it to the new
  value.
- `test_user_docs_portability.py:51-53,79`: in the banned-path list, swap `productivity` for
  `writing`.
- `test_plugins_ignore_the_launcher.py` scans only the plugins left in `claude_plugins/`.
- `.test_durations` drops the ids of moved tests.

## Plugin text to rewrite

- In prompt files (commands, skills, agents, resources), `claude_plugins/sdd/...` and
  `claude_plugins/django-stack/...` become `${CLAUDE_PLUGIN_ROOT}/...`. That is about 90 hits in
  `sdd`: `do_qa.md`, `qa_fix.md`, `finish_worktree.md`, `implement_plan.md`, `commands/README.md`,
  `start.md`, `plan_from_spec.md`, `pre_step_rebase.md`, `register_design.md`, the `protected/`
  helpers, `resources/*`, `agents/sdd-mechanic.md` and `skills/claude-code-authoring/SKILL.md`.
  The notes saying "`claude_plugins/sdd` stands for the `Plugin directory` value" (`do_qa.md`,
  `pre_step_rebase.md`, `resources/rebase_auto_resolve.md`) change to match.
- Scripts and READMEs do not expand `${CLAUDE_PLUGIN_ROOT}`, so they use plugin-relative wording
  ("`resources/testing.md` in the ds plugin") instead: `sdd/scripts/roadmap.py:29`,
  `sdd/scripts/compress_screenshots.sh:6`, `django-stack/scripts/check_test_mirroring.py:37`
  (`MIRRORING_DOC`, asserted by its test), `django-stack/README.md:15` and `sdd/README.md`.
- `django-stack/scripts/db_clear.sh:3`: `(see dev_db/docker-compose.yaml)` becomes
  `(see your project's dev database compose file)`.
- `productivity:` becomes `writing:` in `sdd/commands/spec_from_idea.md:135-137`,
  `resources/writing_standard.md`, `skills/capture-feedback/SKILL.md` and `README.md:6`.
- The LMS-flavoured examples in `sdd/commands/commit_quickly.md:30` and
  `resources/roadmap_format.md:13` stay. They are only examples.

## FLS files to repoint

- `.claude/sdd/config.md`: `Plugin directory`, Rebase command, Test runner, Comment standard and
  Diff scoping.
- `.claude/fls-dev/config.md`: `sdd directory` and `ds directory`.
- `.claude/user-docs/config.md`: Image compressor, Todo helper and Idea standard.
- `.claude/ds/scripts/*.sh`: the `PLUGIN=` line in `db_clear`, `find_available_port`,
  `full_run_record`, `kill_runserver`, `reap_playwright_mcp`, `rebase_lost_change_check`,
  `run_tests` and `select_tests`.
- `.claude/settings.json`: rewrite the plain and `bash ` forms of the
  `claude_plugins/sdd/scripts/*` permission literals with absolute paths, and drop the `./` forms.
  Do the same for `python3 claude_plugins/plugin-base/scripts/init_plugin.py`. Remove
  `productivity` from `enabledPlugins`.
- `.claude/agent-memory/ds-code-reviewer/MEMORY.md:15` and
  `.claude/agent-memory/sdd-qa-data-helper/reference_qa_run_residue_cleanup.md:116`.
- `dev_db/diagnose.py:24-30` builds `_REAPER_SCRIPT` from `claude_plugins/django-stack/...`. Make
  it call `.claude/ds/scripts/reap_playwright_mcp.sh`. Also fix the docstring at line 496.
- `docs/app_conventions.md:102-103`.
- `claude_plugins/fls-dev/resources/plan_review_plugin_portability.md`.
- `claude_plugins/fls-dev/commands/sales_feature_doc.md:31`.
- `claude_plugins/fls-dev/commands/update_concrete_projects.md` and
  `resources/concrete_spec_integration.md`: check for old paths and repoint any found.
- `pyproject.toml`:
  - Remove the ruff `T20` ignores for `claude_plugins/sdd/scripts/compress_screenshots.py` and
    `roadmap.py`. They move into control_plane_plugins' config.
  - Rework the `[tool.test_tiers]` rows that map to moved tests (the `claude_plugins/*/**/*.md`
    and `**/*.drawio.svg` rows).
- `.github/workflows/tests.yml`:
  - Remove the lint steps at lines 43 and 45.
  - Replace `.claude/ds/scripts/run_tests.sh uv run pytest` at lines 120, 198 and 273 with
    `uv run pytest`, and drop `DS_TEST_RECORD_PATH`.
  - Remove the group-report upload and the "Check the partition" step (lines 395-402).
- `.pre-commit-config.yaml`: remove the `app-map-fresh` and `test-mirroring` hooks.

## control_plane_plugins

- `README.md:31` says `/plugin marketplace add /home/sheena/workspace/control_plane_plugins`.
  Change it to `<path-to-checkout>`. The `fls-content` description leaves with its entry.
- `.gitignore`: add `plugins/*/.claude-plugin/types/` (FLS's `.gitignore:38` has the equivalent).
- Dev group: pytest, pytest-xdist, pytest-cov, Pillow and Playwright. The README says to run
  `uv run playwright install chromium` for the browser tests.

## First-Class-LMS

- `claude.sh:11-18`, `.claude/sdd/config.md` (lines 8, 27, 28, 32, 36, 38, 50, 51, 66, 67, 101),
  `.claude/fls-dev/config.md:9-10` and `.claude/settings.json:37-38,67`.
- `.claude/ds/scripts/*.sh`: nine wrappers in the old `PLUGIN_DIR=` form. Regenerate them from the
  `ds` templates.
- `CLAUDE.md:27,32` names the init commands. Check that they still hold.
