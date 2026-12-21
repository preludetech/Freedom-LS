---
description: Advance the FreedomLS submodule one completed spec at a time, from inside a concrete project
allowed-tools: Bash, Read, Write, Edit, Glob, Grep, Skill, Agent, AskUserQuestion, mcp__plugin_ds_playwright__*
---

Update the FreedomLS submodule (`submodules/Freedom-LS`) to the latest version, integrating each completed spec one at a time.

The core flow: advance the submodule **spec by spec**, integrate each completed spec, run a test gate, and make **one commit per spec** (`Update FLS: <spec-name>`). Each spec's structured `upgrade_notes.md` says which integration steps to run. The command previews the whole plan before touching anything, guards migrations, and documents how to roll back a failed spec.

# Step 1: Identify new completed specs

Before anything else, confirm the working tree is clean: `git status --porcelain` prints nothing and `git submodule status submodules/Freedom-LS` does not start with `+`. Otherwise stop and ask the operator to commit or stash first. The integration's commit in 3j stages everything with `add -A`, and its rollback deletes every untracked file, so both treat whatever is in the tree as the integration's own.

1. `git -C submodules/Freedom-LS fetch origin main`
2. Note the current submodule commit (this is what the concrete project currently uses).
3. Resolve FLS's done folder, `<fls-done>`: the `Spec root` under `## Specs` in `git -C submodules/Freedom-LS show origin/main:.claude/sdd/config.md`, plus `/3_done` (see the sdd plugin's `resources/spec_paths.md`). When that value is blank or absent, FLS is legacy and `<fls-done>` is `submodules/Freedom-LS/spec_dd/3. done`.
4. Find the completed specs between the current submodule commit and `origin/main`, each with its landing commit, as Step 2 of `${CLAUDE_PLUGIN_ROOT}/commands/update_concrete_projects.md` does (run its `git` commands with `-C submodules/Freedom-LS`): commits in the FLS log that added a `spec_dd/3. done/<dir>/1. spec.md` (specs landed before the central move), plus each `<fls-done>/*/landed.md` whose `Commit:` is on `origin/main` and not an ancestor of the current submodule commit. The directory names include the completion date (e.g. `2026-03-18_13:49_webhook-translation-layer`).
5. List the completed specs in landing order, one per directory. These are the ones we need to integrate.

# Step 2: Dry-run preview (no changes yet)

Before moving any pointer, show the operator the full plan.

For each pending completed spec, in chronological order, read its upgrade notes at:

```
<fls-done>/<spec-dir>/upgrade_notes.md
```

FLS's spec-completion workflow (the `/update_upgrade_notes` command) authors this file. Its YAML frontmatter carries machine-readable flags:

- `requires_migrations`
- `requires_template_review` (+ `changed_template_paths`)
- `requires_settings_change` (+ `changed_settings`)
- `requires_package_upgrade` (+ `changed_packages`)
- `requires_npm_install` (+ `changed_npm_packages`)
- `requires_tailwind_rebuild`

Print a preview table, one row per spec, listing the spec name and the flags its notes set. If a spec has **no `upgrade_notes.md`** (older specs predate the artifact), mark that row **"no notes — will infer from spec/plan prose"**.

Let the operator confirm the preview before any pointer moves. Do not modify the submodule or the concrete project during this step.

# Step 3 and 4: integrate

For each pending spec in order, follow `${CLAUDE_PLUGIN_ROOT}/resources/concrete_spec_integration.md` with `<project-root>` `.`, `<spec-commit>` the spec's commit and `<fls-done>` from Step 1, running its test run in 3i and its commit in 3j. After the last spec, run its final-sync section. On a failure mid-spec, run its rollback section before retrying.

# Step 5: Commit and push

This is the last step. An integration that only exists locally is a submodule pointer nobody else's checkout can resolve, so the update is not finished until it is pushed.

1. Confirm nothing is left uncommitted:

   ```
   git status
   ```

   Anything still outstanding belongs in a final commit before the push — a stray `uv.lock` or `package-lock.json`, a regenerated Tailwind bundle, the conformance test file added in 3i. Use `Update FLS: final sync` for it.

2. Push the branch:

   ```
   git push
   ```

Only the concrete project is pushed. The submodule needs no push of its own: every commit the pointer now references is already on FLS's `origin/main`, which is what Step 1 fetched.

Do not push while any spec is still mid-integration or a template override still waits on the user's answer — finish or roll back first. If the run happened on the concrete project's default branch, move the commits onto a branch and open a PR rather than pushing to the default branch directly.

# Step 6: Point at the user manual

When `.claude/user-docs/config.md` exists, end the report with an outstanding action: run
`/user-docs:update_user_manual` to refresh the manual pages the FLS update affected and list the
new FLS flows. It drives a browser, so this command leaves it to the operator.
