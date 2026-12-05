---
description: Initialise the fls-dev plugin for a project
allowed-tools: Read, Write, Edit, Bash, Glob
---

# Initialize the fls-dev Plugin

Set up the `fls-dev` plugin for this project.

## Two rules that override every step below

**Nothing is written before Step 0 finishes.** Step 0 performs every check that can abort this
command, and computes every move/delete/keep verdict the later steps act on. If Step 0 returns STOP,
print the reason and the fix and end. The project is byte-for-byte untouched, so re-running after
the fix is safe. No step after Step 0 may abort: from Step 1 onward, a problem is *reported as an
outstanding action*, never raised as a bail-out.

An earlier version renamed a directory and deleted files in its first two steps, then found in a
later step that `/ds:init` had not run and aborted, leaving a mutated project and no clean way back.

**Nothing is force-deleted.** No step may pass `-f` to `git rm`, `-f`/`-r` to `rm`, or `--force` to
any command. If a deletion is refused (by git, the filesystem or a guard in this file), the
file stays where it is and the refusal is reported. A file this command cannot prove is disposable is
not disposable.

## Scope

`fls-dev:init` is **plugin-bootstrap only.** It wires the `fls-dev` plugin into an existing project.
It does NOT scaffold Django project structure (`config/`, `pyproject.toml`, Tailwind config, a
`CLAUDE.md` skeleton, a `.claude/settings.json` from scratch); those are scaffolded before this command runs.

It owns the `fls-dev` slice: its permissions, its `.claude/fls-dev/` config dir, and its dev/DB
wrapper scripts.

It reaches outside that slice twice. First, migrating a legacy `.claude/fls/` config dir splits
its contents between `.claude/fls-dev/` and `.claude/ds/scripts/`, because the pre-split dir held
both plugins' wrappers. Step 2 does that relocation and nothing else in `.claude/ds/`. Second, it sets sdd's `Design check` key in `.claude/sdd/config.md`
and fills the `Plan Review Hooks`, `Review Hooks` and `Documentation Hooks` sections there
(Steps 8 and 8b).

`/ds:init` must have run first — Step 0 enforces it.

## Hard requirements — do not regress

- **`.claude/settings.json`** — merge, don't replace. Add missing `fls-dev`-owned `allow` entries.
  Never replace the whole file; every key this command does not name is copied through. Mutate the file's own parsed object and write it
  back; never rebuild it from a template. Steps 1.2 and 2.3 rewrite *stale path literals* in place —
  that is a rename of an existing entry, not a removal, and it is the only exception. **"Missing" means no byte-identical string is
  already in the list** — never "no entry semantically covers this". A redundant allow entry is
  harmless; removing one is a permission change this command is not entitled to make.
- **`.claude/fls-dev/config.md` / `config.local.md`** — create when absent, otherwise extend. Add any
  option the template defines but the file lacks; preserve every existing value, comment, and
  ordering. Never overwrite or delete existing config.
- **`.claude/sdd/config.md`** — set `Design check`, and the `Review Hooks` keys, only when blank or
  absent, and fill the `Plan Review Hooks` and `Documentation Hooks` lists only when empty. Never
  overwrite a value, never add to a non-empty list and never touch another key.
- **`.gitignore`** — append only the `fls-dev`-owned line. Never remove or reorder, and leave the
  `ds`-owned `.claude/settings.local.json` line alone.
- **Wrapper scripts** — install a template only when the destination does not exist. An existing
  script is never overwritten or regenerated; it is migrated in place per Step 6.
- **Foreign-owned wrapper scripts** — a wrapper whose basename belongs to another plugin's template
  set never enters `.claude/fls-dev/scripts/`. Step 2a sends it from `.claude/fls/scripts/` straight
  to its owner: moved when the owner lacks it, deleted only when the owner already holds a copy
  **and** the legacy file is pristine by the appendix test in
  `${CLAUDE_PLUGIN_ROOT}/resources/wrapper_script_migration.md`, and otherwise kept and handed off. A
  customised file is never deleted. A basename **no** plugin ships is the user's own file — it is not
  foreign-owned, it migrates into `.claude/fls-dev/` like any other file, and nothing ever edits it.

## Where the plugins live

`<plugin>` is `${CLAUDE_PLUGIN_ROOT}`, written relative to the project root when it lies inside the
project (no `./` prefix), otherwise absolute. `<plugins>` is its parent directory, written the same
way: the `ds` plugin is `<plugins>/django-stack`.

The wrapper scripts find the plugin as `<project root>/<PLUGINS_ROOT>/claude_plugins/fls-dev`.
`PLUGINS_ROOT` is `<plugin>` with the trailing `claude_plugins/fls-dev` removed, or `.` when
nothing is left. When `<plugin>` does not end in `claude_plugins/fls-dev`, use `.`, and list
"set `PLUGIN_DIR` in each `.claude/fls-dev/scripts/*.sh` to this plugin's directory" as an
outstanding action.

## Step 0: Preflight — read everything, write nothing

Use only `Read`, `Glob`, and read-only `Bash` (`ls`, `test`, `diff`, `git status --porcelain`,
`git ls-files`). Do not create, modify, move, delete, `chmod`, `git mv` or `git rm` anything before this step completes.

| # | Check | Verdict |
|---|---|---|
| P1 | `.claude/settings.json`, when it exists, parses as JSON | **STOP** → "hand-fix the JSON, then re-run. Nothing has been changed." An absent file is created in Step 1 |
| P3 | `.claude/ds/config.md` exists | **STOP** → "`/fls-dev:init` relocates `ds`-owned wrapper scripts into `.claude/ds/scripts/`, which `/ds:init` must own first. Run `/ds:init`, then re-run `/fls-dev:init`. Nothing has been changed." |
| P6 | **Ownership survey.** For every `.sh` under `.claude/fls/scripts/`, decide whether its basename appears in the `templates/wrapper_scripts/` of this plugin, of some *other* plugin under `<plugins>/` (**foreign-owned** — record the owner), or of none (**the user's own file**) | record |
| P7 | **Customisation survey.** For every `.sh` under `.claude/fls/scripts/` and `.claude/fls-dev/scripts/`, compute the pristine/customised verdict using the appendix of `${CLAUDE_PLUGIN_ROOT}/resources/wrapper_script_migration.md` — judging a foreign-owned file against **its owner's** template — and record whether it is dirty in git | record |
| P8 | **Relocation plan.** For each foreign-owned wrapper, decide `SEND` (absent at the owner), `DROP` (present at the owner and pristine), or `HAND-OFF` (present at the owner and customised), per Step 2a | record |
| P8b | **Legacy-dir survey.** For every remaining path under `.claude/fls/` — everything P8 did not claim — assign exactly one verdict: `MOVE`, `IDENTICAL`, `CONFLICT`, or `KEEP` (Step 2b defines them) | record — never a STOP |
| P9 | `git status --porcelain --` every file **under `.claude/fls/`** that the plan would move or delete | any dirty file downgrades its plan entry to `HAND-OFF` (or `KEEP`); **WARN**. Files outside `.claude/fls/` have no plan entry |

P3 is what makes the `ds` → `fls-dev` order enforced rather than merely documented.

## Step 1: Merge `fls-dev` permissions

If `.claude/settings.json` is absent, create it holding `{}`.

1. Add these `allow` entries if missing (never duplicate):
   - `Skill(fls-dev:*)`
   - `Bash(.claude/fls-dev/scripts/*.sh:*)`
   - for `concrete_pointer_move.sh` and `concrete_rollback.sh`, with `<path>` =
     `<plugin>/scripts/<name>.sh`: `Bash(<path>:*)`, `Bash(bash <path>:*)` and `Bash(./<path>:*)`.
     `/fls-dev:update_concrete_projects` invokes them by that path; without the entries every call
     prompts.
2. **Repoint stale script literals.** For every entry in `permissions.allow` and `permissions.deny`
   matching `Bash(.claude/<dir>/scripts/<basename>.sh<separator>*)` — where `<dir>` is exactly one
   path segment (`[^/]+`), `<separator>` is a single `:` or a single space, and `<basename>` is one of
   this plugin's template names in `${CLAUDE_PLUGIN_ROOT}/templates/wrapper_scripts/`:
   - **First, the liveness guard:** `<dir>` must name a plugin that no longer exists by the test in
     item 3. A `<dir>` matching a currently-installed plugin's name — including this plugin's own — is
     **never** rewritten, so a literal already pointing at the right directory keeps its separator
     untouched. Skipping this guard churns `.claude/settings.json` on every run.
   - Otherwise rewrite it to `Bash(.claude/fls-dev/scripts/<basename>.sh:*)`, normalising a space
     separator to `:`;
   - if the rewritten entry duplicates one already present, keep one and drop the duplicate;
   - otherwise keep it even though `Bash(.claude/fls-dev/scripts/*.sh:*)` subsumes it; removing a
     redundant allow entry is a permission change this command is not entitled to make.
   - **Never rewrite a literal whose basename is not one of this plugin's template names.** Those
     belong to other plugins, whose inits carry the mirror-image rule.
3. **Report-only.** A plugin name "no longer exists" when no directory under
   `<plugins>/` declares that `name` in its `.claude-plugin/plugin.json`. List
   every surviving `Skill(<old>:*)` or `mcp__plugin_<old>_*` entry naming such a
   plugin — but **not** a bare `mcp__<name>__*`, which is a directly-configured MCP server rather than
   a plugin-namespaced one and has nothing to do with any plugin - and any `.gitignore` line naming a
   `.claude/<name>/` directory that no longer exists, and point the user at `Skill(sdd:update-claude-project-settings)`. Do not
   remove them; narrowing permissions is the user's decision. Also list any surviving allow entry
   naming `.claude/fls-dev/scripts/<basename>.sh` where `<basename>` is `qa_cleanup`,
   `qa_collect_screenshots`, `compress_screenshots` or `delete_sdd_work_files`: those scripts moved to
   `claude_plugins/sdd/scripts/`, the entry is stale, and the user is pointed at
   `Skill(sdd:update-claude-project-settings)`. Also list every file under
   `.claude/fls-dev/scripts/` with one of those four basenames as a **retired wrapper**: its target
   moved to `claude_plugins/sdd/scripts/`, so it will not run, and the user deletes it with
   `git rm`. This command cannot prove such a file disposable (the template it was generated from
   no longer exists), so it never deletes one.
4. Write the mutated object back and report what changed.

## Step 2: Migrate a legacy `.claude/fls/` config dir

The product plugin was renamed `fls` → `fls-dev`, so a project set up by an older `/fls:init` has a
`.claude/fls/` dir. **Do not rename the directory as a unit.** The pre-split dir held both plugins'
wrappers *and* a `config.md` carrying real dev credentials, and its `config.local.md` is gitignored,
so unrecoverable if destroyed. Act on the Step 0 verdicts, per path; do not re-derive them.

### 2a. Send foreign-owned wrappers straight to their owner

Do this **first**, straight out of `.claude/fls/scripts/`. Never route these files through
`.claude/fls-dev/scripts/`: a `git mv` into this plugin's directory stages a rename, and a bare
`git rm` then refuses with *"the following file has changes staged in the index"* — which, under the
no-force rule, would strand every one of them forever, carrying a `PLUGIN_DIR` that points at a
directory the split deleted.

A wrapper is **foreign-owned** when its basename appears in the `templates/wrapper_scripts/` of some
*other* plugin under `<plugins>/`, and not in this plugin's. Judge it against
**that owning plugin's** template — this plugin ships no copy of it, so its own templates are not the
comparison basis. A basename in **no** plugin's template set is not foreign-owned and not a generated
wrapper: it is the user's own file. Leave it alone; step 2b moves it into `.claude/fls-dev/` with
everything else, and Step 6 will classify it User-authored and never touch it.

For each foreign-owned wrapper in `.claude/fls/scripts/`, with `<owner>` its owning plugin's config
dir (`.claude/ds/scripts/` for the `django-stack` plugin):

1. **Absent at the owner** — create the directory if needed, then `git mv .claude/fls/scripts/<name>.sh
   <owner>/<name>.sh` (plain `mv` if untracked). Contents are **not** edited: the owner owns that
   file's wording, and this command must not stamp its own header on another plugin's script.
2. **Present at the owner, and the legacy file is pristine** by the appendix test in
   `${CLAUDE_PLUGIN_ROOT}/resources/wrapper_script_migration.md` (judged against the owner's template)
   — the owner already has a working copy, so delete the legacy duplicate with `git rm`, **no `-f`**.
   This works precisely because the file is still at its original, unstaged path.
3. **Present at the owner, and the legacy file is customised** — keep it and report:
   > `.claude/fls/scripts/<name>.sh` carries changes and `<owner>/<name>.sh` already exists. Port your
   > changes into `<owner>/<name>.sh`, then delete the legacy file yourself.
4. Do **not** repoint permission literals for these basenames. Each plugin's own init repoints its
   own template names (Step 1 item 2 does it for this plugin's), and the owner's init has already run
   - P3 enforces that. Rewriting another plugin's literal here would duplicate work its init owns and
   could silently disagree with it.

### 2b. Walk everything else, per path

**MOVE** — no file exists at the same relative path under `.claude/fls-dev/`.
> Create parent directories, then `git mv .claude/fls/<rel> .claude/fls-dev/<rel>` (plain `mv` if
> untracked — this is how the gitignored `config.local.md` moves). Contents are neither read nor
> rewritten here.

**IDENTICAL** — a file exists at the same relative path and the two are byte-identical.
> Delete the legacy copy **only if** `git status --porcelain -- .claude/fls/<rel>` is empty. Use
> `git rm` **without** `-f`, or plain `rm` for an untracked unmodified file. If the status is
> non-empty, or the delete is refused for any reason, **keep the file** and report it.

**CONFLICT** — a file exists at the same relative path and the contents differ.
> Do not merge, overwrite, or delete either side. Copy the legacy file to
> `.claude/fls-dev/<rel>.legacy` — if that name is taken by a copy whose content is **identical** to
> the legacy file, the preservation this branch exists for is already done, so reuse it and write
> nothing; only when the existing `.legacy` differs do you append `.legacy.2`, `.legacy.3`, … . (A
> plain "append if taken" rule would mint a new sidecar on every re-run and never converge.) **Add
> `.claude/fls-dev/*.legacy*` to `.gitignore` if it is not already listed**, leave `.claude/fls/<rel>`
> where it is, and report:
>
> > `.claude/fls-dev/<rel>` and the legacy `.claude/fls/<rel>` differ. The legacy copy is preserved
> > at `.claude/fls-dev/<rel>.legacy`. Compare them, keep whichever values you want, then delete
> > `.claude/fls/<rel>` and the `.legacy` copy yourself. `/fls-dev:init` will not touch either again.
>
> `config.md` and `config.local.md` are the files this hits in practice, and both may hold real dev
> credentials. That is precisely why nothing here writes over either - and why the `.legacy` copy is
> gitignored rather than left for the next `git add -A` to commit those credentials.

**KEEP** — everything else: a path that is a directory on one side and a file on the other, a
symlink, or any file whose `git status --porcelain` is non-empty. Leave both sides untouched and
report.

### 2c. Tidy up

Remove now-empty directories under `.claude/fls/` **bottom-up** with `rmdir`, then `.claude/fls/`
itself — `rmdir` fails rather than recursing, so it can never take a file with it. (`git mv` leaves
the emptied `scripts/` behind, so `.claude/fls/` is never empty until that is removed first.) If any
file remains anywhere under it, leave the directory and list its contents as an outstanding action. A
surviving `.claude/fls/` is a reported outstanding action, never an error and never grounds for
deletion.

**If step 2a moved any file to another plugin's scripts dir, emit this mandatory outstanding action:**

> Moved N script(s) into `<owner>`. Run that plugin's init again to migrate them — it is idempotent,
> and it owns their variable names and header comments.

## Step 3: Create or extend `.claude/fls-dev/config.md`

**Do not prompt the user for these values.** The template carries dev defaults; write it and say
where it is.

1. Ensure `.claude/fls-dev/` exists.
2. If `.claude/fls-dev/config.md` does not exist, copy `${CLAUDE_PLUGIN_ROOT}/templates/config.md`
   verbatim. It holds only the title line.
3. If it exists, add any section or key the template defines but the file lacks, using the template's
   default. Preserve every existing value, comment, and ordering. If it already has everything, leave
   it untouched.

## Step 4: Create or extend `.claude/fls-dev/config.local.md`

1. If it does not exist, copy `${CLAUDE_PLUGIN_ROOT}/templates/config.local.md`.
2. If it exists, add any key the template defines but the file lacks. Preserve everything present.

This file carries machine-specific overrides to `config.md`. The shipped template defines no
default keys yet; it gives a project a gitignored place for local overrides.

## Step 5: Update `.gitignore`

1. If `.claude/fls-dev/config.local.md` is not listed, add it.
2. Leave the `ds`-owned `.claude/settings.local.json` line alone.

## Step 6: Wrapper scripts — install missing, then migrate existing

1. Ensure `.claude/fls-dev/scripts/` exists.
2. For each template in `${CLAUDE_PLUGIN_ROOT}/templates/wrapper_scripts/`: if a script of that name
   does not yet exist under `.claude/fls-dev/scripts/`, copy it there, replace `__PLUGINS_ROOT__`
   with `PLUGINS_ROOT`, and `chmod +x`. Never overwrite an existing file.
3. For **every** `.sh` now under `.claude/fls-dev/scripts/`, apply
   `${CLAUDE_PLUGIN_ROOT}/resources/wrapper_script_migration.md`. That procedure touches only files
   whose basename is one of this plugin's own template names and which carry a `PLUGIN_DIR=` line and
   a `# === Project-specific setup ===` marker; everything else it reports and leaves alone. A
   `ds`-owned script Step 2 deliberately kept is therefore never restamped with an `fls-dev` header.

## Step 8: Set the sdd `Design check` hook

If `.claude/sdd/config.md` exists, ensure it has a `## Design Hooks` section. Set a blank or absent
`Design check` under it to `<plugin>/commands/protected/design_check.md`. Leave a non-blank value as it is.

If the file does not exist, list "run `/sdd:init`, then `/fls-dev:init` again" as an outstanding
action.

Done when the key holds that path or carries a non-blank value that was already there, or the
outstanding action is listed.

## Step 8b: Fill the sdd review and documentation hooks

If `.claude/sdd/config.md` exists:

- Ensure `## Plan Review Hooks` exists. If its list is empty, write, in this order:
  - `Structure: <plugin>/resources/plan_review_structure.md`
  - `FLS threats: <plugin>/resources/plan_review_fls_threats.md`
- Ensure `## Review Hooks` exists with both keys. Set a blank `Test standard` to
  `<plugin>/skills/testing/SKILL.md`. Set a blank
  `Comment standard`, or one equal to `.claude/skills/code-comments/SKILL.md` when that file
  does not exist, to `<plugins>/django-stack/skills/code-comments/SKILL.md`.
- Ensure `## Documentation Hooks` exists. If its list is empty, write, in this order:
  - `App map: ds:app_map`
  - `Upgrade notes: fls-dev:update_upgrade_notes`
  - `Product docs: fls-dev:update_product_docs`
  - `Course-author plugin: fls-dev:update_claude_plugin_fls_content`

  These are skill names, not paths: `/sdd:document` invokes each with the `Skill` tool.

- Ensure `## QA Hooks` exists with all its keys. Set `QA command` to `sdd:do_qa` when it is blank
  or `fls-dev:do_qa`. Set each other blank key to this plugin's value:
  - `Playwright MCP: mcp__plugin_ds_playwright__`
  - `Screenshot directory: qa-screenshots`
  - `Port finder: .claude/ds/scripts/find_available_port.sh`
  - `Dev server start:` set to `uv run --directory <PROJECT_ROOT> python manage.py runserver <PORT>`
  - `Dev server stop: .claude/ds/scripts/kill_runserver.sh <PORT>`
  - `Branch badge: debug-branch-badge`
  - `Diff scoping: <plugins>/django-stack/resources/qa_diff_scoping.md`
  - `Data helper guide: <plugin>/resources/qa_data_helper.md`
  - `Screenshot prep: if #djDebugToolbar is visible, click #djHideToolBarButton so the Django debug toolbar collapses to its tab`
  - `Layout regions: {"header": "#interface-main > div:first-of-type", "content": "#interface-main > :not(div:first-of-type)", "sidebar": "dialog.side-panel-dialog"}`
- Ensure `## QA Login` and `## QA Dev Data` exist with all their keys. When
  `.claude/fls-dev/config.md` holds `## Dev Credentials`, `## Project Settings` or `## QA Dev Data`,
  copy each value into the matching `sdd` key, only where that key is blank. Then remove those
  three sections from `.claude/fls-dev/config.md` only when every value they hold is present in
  `sdd`'s config; otherwise leave them and list them as an outstanding action. Never read or write
  `.claude/fls-dev/config.local.md` here. Then set each key that is still blank to this plugin's
  dev default; `Content reset` has none and stays blank:
  - `Admin email: demodev@email.com`
  - `Admin password: demodev@email.com  # pragma: allowlist secret`
  - `Base URL: http://127.0.0.1:8000`
  - `DB drop: .claude/fls-dev/scripts/dev_db_delete.sh`
  - `DB create: .claude/fls-dev/scripts/dev_db_init.sh`
  - `Migrate: uv run python manage.py migrate`

  A value already there stays; a legacy value fills a blank; the default fills what is still blank.
- Ensure `## Testing Skills` exists. If its list is empty, write `ds:testing`, `fls-dev:testing`,
  `ds:playwright-tests` and `fls-dev:playwright-tests`, one per bullet.

A non-blank key and a non-empty list are left exactly as they are.

If the file does not exist, list "run `/sdd:init`, then `/fls-dev:init` again" as an outstanding
action.

Done when each key and list holds those values or what was already there, or the outstanding action
is listed.

## Step 9: Validate the setup

1. `.claude/settings.json` is valid JSON.
2. `.claude/fls-dev/config.md` exists.
3. Every wrapper under `.claude/fls-dev/scripts/` is executable and passes `bash -n`.
4. `.claude/fls/` is either gone, or every surviving path is listed in the outstanding actions with a
   per-file reason. For every surviving `.sh` under `.claude/fls/scripts/`, additionally check whether
   its `PLUGIN_DIR` resolves to a directory that exists, and if it does not, say so explicitly in the
   hand-off note: the file is preserved because it carries your changes, **but it will not run as-is**
   until those changes are ported and it is deleted.
5. `.claude/settings.json` contains `Skill(fls-dev:*)`, `Bash(.claude/fls-dev/scripts/*.sh:*)` and
   the three entries from Step 1 item 1 for each of `concrete_pointer_move.sh` and
   `concrete_rollback.sh`, and no permission literal still points at `.claude/fls/scripts/`.
6. Every wrapper under `.claude/fls-dev/scripts/` classified **Managed** by Step A of the migration
   resource declares
   `PLUGINS_ROOT` with a value — no `__PLUGINS_ROOT__` and no `FLS_PATH` — its header
   comments name `fls-dev` and `fls-dev:init`, and its `PLUGIN_DIR` resolves to a directory that
   exists. Files classified User-authored are exempt and listed as untouched.
7. Every basename under `.claude/fls-dev/scripts/` either appears in this plugin's
   `templates/wrapper_scripts/`, or appears in **no** plugin's — the user's own file, which belongs
   to them and is reported as untouched. The four retired basenames of Step 1 item 3 are neither:
   each is listed as a retired wrapper in the outstanding actions, never as untouched. A
   **foreign-owned** basename (one belonging to another
   plugin's template set) must not be here at all: Step 2a sends those to their owner without ever
   routing them through this directory. One surviving here is a defect, not a pass.
8. No `.claude/settings.json` permission literal points at a **foreign-owned** basename under
   `.claude/fls-dev/scripts/`. The `Bash(.claude/fls-dev/scripts/*.sh:*)` glob Step 1 adds is a
   wildcard, not a basename, and is always correct here - do not flag it.
9. Every file Step 2a sent to another plugin's scripts dir is listed in the outstanding actions
   alongside the "run that plugin's init again" instruction, and every `HAND-OFF` it declined to move
   is listed with its reason. Nothing under `.claude/fls/scripts/` was left carrying a foreign-owned
   basename without one of those two entries.
10. `Design check` in `.claude/sdd/config.md`12. `Design check` in `.claude/sdd/config.md` holds a path that exists, or the Step 8 outstanding
    action is listed. Each path under `## Review Hooks` exists, and each `## Documentation Hooks` skill
    `<plugin>:<command>` resolves to `<plugins>/<plugin dir>/commands/<command>.md`
    (`ds` is `django-stack`), or the Step 8b outstanding action is listed.
11. Under `## QA Login` and `## QA Dev Data` in `.claude/sdd/config.md`, `Admin email`,
    `Admin password`, `Base URL`, `DB drop`, `DB create` and `Migrate` are each non-blank, or the
    Step 8b outstanding action is listed.
12. Report every issue found.

## Step 10: Summary and outstanding actions

Print what was done, then the outstanding actions: every Step 0 WARN, every `CONFLICT` and `KEEP`
from Step 2, every `KEEP-AND-HAND-OFF`, the "run `/ds:init` again" instruction if any file moved, and
every report-only finding from **Step 1, item 3**, retired wrappers included. Name the `Design check` key, the `Review Hooks` keys, the `Documentation Hooks` list and the `QA Login` and `QA Dev Data` keys, with their values. The QA scripts now run from `claude_plugins/sdd/scripts/`. Point the user at `.claude/sdd/config.md` for the dev
credentials and base URL, and at `.claude/fls-dev/config.local.md` for local overrides.
