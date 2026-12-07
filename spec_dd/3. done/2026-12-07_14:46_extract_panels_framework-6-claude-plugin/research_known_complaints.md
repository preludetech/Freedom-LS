# Research: known complaints about plugins, library-shipped skills and changelog-driven upgrades

Scope: what developers complain about, and what spec 6 can do to avoid each. Web findings come from
search-result summaries of issue trackers. I did not open the full threads, so issue status and
version numbers are unverified: re-check before relying on a specific bug. Sections 5 to 7 rest on
general engineering experience and the project's own docs, not on a web source. They are marked as such.

## Summary

- The loudest complaint is that updates do not arrive. A marketplace is fetched but not pulled, or the
  plugin cache and `installed_plugins.json` are stale, so the session loads old skills. This is the
  core risk for a plugin whose whole value is "skills match the installed code".
- `ref` pinning in `extraKnownMarketplaces` has reported bugs: a `ref` edit is ignored for an
  already-known marketplace, and the `ref` is not shown in the UI. Repo-committed
  `extraKnownMarketplaces` and `enabledPlugins` are reported as not processed in some environments.
- Skill names collide across plugins with no warning. Short names sometimes fail where qualified
  names work.
- Long skills and many skills overflow a shared listing budget, and descriptions are dropped
  silently, so skills stop triggering.
- Spec 6 can avoid most of this by keeping the `--plugin-dir` route as the primary documented route,
  making the marketplace route a documented second route with a verify step, keeping descriptions
  short and distinct, splitting skills into small files, and a drift test.

## 1. Claude Code plugin and marketplace issues

### 1.1 Updates not picked up

Reports (anthropics/claude-code, mirrored on claudeissues.com):

- `/plugin marketplace update` silently fails to upgrade an installed plugin, with no error when
  skills do not load: https://claudeissues.com/issue/46594-bug-plugin-marketplace-update-silently-fails-to-upgrade-installed-plugin-no-erro
- Auto-sync fetches but never pulls, so updates never apply:
  https://claudeissues.com/issue/41885-plugin-marketplace-auto-sync-fetches-but-never-pulls-so-updates-are-never-applie
  and https://claudeissues.com/issue/49410-marketplace-auto-update-fetches-but-doesnt-pull-so-plugin-updates-never-apply
- Plugins from GitHub repos are not auto-updated: https://claudeissues.com/issue/44276-marketplace-plugins-from-github-repos-are-not-auto-updated
- `plugin marketplace update` fetches the new version but does not update `installed_plugins.json`:
  https://claudeissues.com/issue/76882-plugin-marketplace-update-fetches-new-version-but-doesnt-update-installed-plugin
- `/plugin update` does not invalidate the plugin cache: https://claudeissues.com/issue/14061-bug-plugin-update-does-not-invalidate-plugin-cache
- Plugin cache not rebuilt after `git pull` on the marketplace repo:
  https://claudeissues.com/issue/62473-bug-plugin-cache-not-rebuilt-after-git-pull-on-marketplace-repo-localpluginsread
- `/plugin marketplace update` plus `/reload-plugins` does not pick up pushed changes:
  https://claudeissues.com/issue/72162-bug-m-plugin-marketplace-update-reload-plugins-does-not-pick-up-pushed-plugin-ch
- Structural changes to a local marketplace are not picked up until the marketplace is re-added:
  https://claudeissues.com/issue/21754-bug-structural-changes-to-a-local-marketplace-are-not-picked-up-until-the-market
- A custom git marketplace stuck on a stale plugin version that cannot be removed or re-added:
  https://claudeissues.com/issue/88005-bug-cowork-stays-pinned-to-stale-plugin-version-from-custom-git-marketplace-mark

Common workarounds in the reports: remove and re-add the marketplace, uninstall and reinstall the
plugin, `/reload-plugins`, start a new session. One secondary source says a skill loaded before an
edit needs `/clear`, and that a hook can keep a stale `${CLAUDE_PLUGIN_ROOT}` after an update
(https://www.claudepluginhub.com/skills/nsheaps-plugin-management-plugins-plugin-management/plugin-management;
secondary, unconfirmed).

What the spec can do:
- Keep `--plugin-dir` as the documented first route. It reads the directory directly, so no cache
  sits between the tag checkout and the session. This is what FLS and First-Class use today.
- For the marketplace route, say in the upgrade notes that moving the `ref` is not enough. List the
  verify step: after `/panel-framework:update`, the report tells the developer to run
  `/plugin marketplace update panel-framework` then `/reload-plugins`, and to check the loaded version
  against the tag. Give "remove and re-add the marketplace" as the fallback.
- Put the plugin version in the entry skill's frontmatter or first line, and have `update` print the
  expected version (the tag), so a stale cache is visible. This relies on the release step keeping
  `plugin.json` equal to the tag (already settled).
- Bump `plugin.json` version on every tag. Some of the reports above involve version-keyed caching, so
  an unbumped version is itself a cause of "no update".

### 1.2 `extraKnownMarketplaces`, `ref` pinning and trust

- A `ref` edit in settings is ignored for an already-known marketplace, because the CLI reads
  `~/.claude/plugins/known_marketplaces.json`. The workaround is editing the `ref` there by hand:
  https://claudeissues.com/issue/76467-bug-ref-pinned-plugin-marketplace-is-un-updatable-settings-json-ref-edit-ignored
- `autoUpdate` in `extraKnownMarketplaces` logs a sync but never persists:
  https://claudeissues.com/issue/83368-autoupdate-in-extraknownmarketplaces-logs-a-successful-sync-but-never-persists-t
- A directory-source entry silently overwrites the global registry entry:
  https://claudeissues.com/issue/83608-extraknownmarketplaces-directory-source-global-registry-entry-silently-overwritt
- A repo-committed `extraKnownMarketplaces` and `enabledPlugins` never processed in some environments
  (reported for cloud sandboxes): https://claudeissues.com/issue/78119-bug-repo-committed-extraknownmarketplaces-enabledplugins-never-processed-in-clau
- A local `directory` type entry is not added automatically: https://claudeissues.com/issue/17988-bug-a-local-directory-type-extraknownmarketplaces-is-not-automatically-added
- The settings key must match the `marketplace.json` `name`, it is not an alias:
  https://claudeissues.com/issue/16890-bug-extraknownmarketplaces-key-doesnt-work-as-alias-must-match-marketplace-json
- Project-scoped plugin install does not also write `extraKnownMarketplaces`:
  https://claudeissues.com/issue/87030-feature-request-project-scoped-plugin-install-should-also-write-extraknownmarket
- `/plugin marketplace list` does not show the configured `ref`:
  https://claudeissues.com/issue/61346-feature-plugin-marketplace-list-should-display-the-configured-git-ref
  and refs are not surfaced in the UI: https://claudeissues.com/issue/78645-bug-plugin-and-marketplace-source-refs-not-surfaced-in-ui-users-cannot-see-which
- Docs gaps on the `@ref` separator and pinned-marketplace update behaviour, and on `ref` plus `sha`:
  https://claudeissues.com/issue/31678-docs-plugin-marketplace-docs-missing-ref-separator-and-update-behavior-for-pinne
  and https://claudeissues.com/issue/58873-docs-plugin-marketplace-docs-omit-deleted-ref-behavior-when-sha-is-pinned
- The trust prompt: I found no specific issue. The existing research notes that `extraKnownMarketplaces`
  in a repo's settings applies only in a trusted folder and is silent otherwise. That silence is the
  complaint pattern: nothing says why the plugin is absent.

What the spec can do:
- Write the marketplace route in the upgrade notes as a recipe with the exact commands and a check:
  the marketplace key equals the `marketplace.json` name (`panel-framework`), the `enabledPlugins` key is
  `panel-framework@panel-framework`, the folder is trusted, and the contributor runs
  `claude plugin install panel-framework@panel-framework --scope project` once.
- Tell the developer that moving the `ref` in settings may not move an already-known marketplace, and
  give the `known_marketplaces.json` workaround and the remove-and-re-add fallback. Do not promise that
  moving the `ref` is enough. In `update`, "move the `ref`" should be phrased as "edit the `ref`, then
  confirm it took effect".
- Keep `update` from depending on any of this. It follows the host's route if it can see one, and
  otherwise reports and stops. This matches the "plugin never requires or checks a route" rule.
- Do not add `autoUpdate`.

### 1.3 `--plugin-dir`

I found no complaint specific to `--plugin-dir` in the results. The mirror image of the marketplace
complaints applies: because it bypasses the cache, it is the reliable route, but it is per-developer
launcher state. Risk is a missing line, so a session silently has no skills. FLS already guards this
with the `CLAUDE_CODE_PLUGINS_LOADED` SessionStart check (per the existing research).

What the spec can do: `init` adds the line through `plugin-base:init` and the README's manual steps
show the same line. Nothing more.

### 1.4 Skill name collisions and short names

- Two plugins with the same skill name both install silently:
  https://claudeissues.com/issue/88838-bug-two-plugins-can-claim-the-same-skill-name-and-both-install-silently-and-it-s
- Fully qualified name resolves to the wrong plugin:
  https://claudeissues.com/issue/45818-skill-name-collision-across-plugins-fully-qualified-name-resolves-to-wrong-plugi
- A marketplace plugin skill is silently mapped to an official plugin's skill:
  https://claudeissues.com/issue/43297-marketplace-plugin-skill-gets-silently-mapped-to-official-plugin-skill-instead-o
- Short-name resolution fails for some plugins ("Unknown skill"):
  https://claudeissues.com/issue/41022-bug-plugin-skill-short-name-resolution-fails-for-some-plugins-unknown-skill-erro
- A plugin whose package name equals a local skill name hides the local skill:
  https://claudeissues.com/issue/36114-bug-skills-ui-conflict-and-hiding-of-local-skills-when-plugin-package-name-local
- Recursive `SKILL.md` scan picks up files not declared as skills:
  https://claudeissues.com/issue/57690-plugin-skill-md-scan-should-be-scoped-to-declared-skill-paths-not-recursive
- Docs: components are namespaced by plugin name (`plugin:skill`):
  https://code.claude.com/docs/en/plugins-reference

Spec-specific hazard: the plugin and its entry skill are both called `panel-framework`, and `fls-dev`
today has a skill named `panel-framework`. While both exist (the shrink step), `/panel-framework:panel-framework`
and `fls-dev:panel-framework` coexist. Names differ by namespace, so it should work, but the "plugin
name equals skill name" report (36114) and the wrong-plugin report (45818) say it is worth a test.

What the spec can do:
- Always refer to skills by the qualified form (`panel-framework:defining-a-panel`) in text, in config
  keys and in `fls-dev`'s pointers. Never by short name.
- Give skills distinctive names that no other plugin would use. `testing-panels` and
  `host-contract` are fine; check the entry skill name against FLS and First-Class.
- Do not leave stray `SKILL.md` files under `resources/` or `templates/`: a recursive scan (57690)
  could register them. Use other filenames for examples.
- A manual QA step: load FLS with both `fls-dev` and `panel-framework` and invoke
  `panel-framework:panel-framework` and `fls-dev:panel-framework` by qualified name.

### 1.5 `${CLAUDE_PLUGIN_ROOT}` across plugins

The search found no confirmed issue of the variable resolving to the wrong plugin, but the project's own
`claude-code-authoring` skill states it as a rule: a command or hook from another plugin must be
invoked through the `Skill` tool, never read by path, because the variable resolves to the caller's
plugin. The init one-liner `/plugin-base:init ${CLAUDE_PLUGIN_ROOT}` relies on the variable resolving to
the `panel-framework` plugin when the command text is expanded in that plugin's command, then being
passed as an argument to `plugin-base`. That is the intended use.

What the spec can do:
- Check by hand once (first run in FLS) that the argument expands to the `panel-framework` plugin
  directory and not to `plugin-base`'s.
- In the README's manual steps for hosts without `plugin-base`, do not use `${CLAUDE_PLUGIN_ROOT}`:
  use a path the developer fills in, or the marketplace cache path, which is not stable.
- An FLS command that wants `update` uses the `Skill` tool (already settled).

## 2. Library-shipped skills: staleness and drift

(General experience plus the project's own history. The existing research confirms that FLS already
had a stale `alpine-js` inventory that "lists one that does not exist", and agent memory that may
describe a pre-rebuild API.)

Common complaints:
- Docs that describe an API the code has since changed. The agent follows the doc and writes code
  that fails or is deprecated.
- Two copies of the same guidance (here: `fls-dev:panel-framework` and the package docs) that
  diverge. The agent reads both and gets contradictory answers.
- Skill version not tied to code version: a project upgrades the package but the skills lag, or the
  reverse.
- Skills that restate code which the agent could read directly.

What the spec can do:
- Tie the plugin to the tag (settled) and surface it (section 1.1).
- Add a drift test in the package's `tests/invariants/`, beside the FLS-word grep: for each skill,
  every dotted `panel_framework.*` name, setting name, component tag (`c-panel-*`, `c-data-table*`)
  and template path it mentions must exist in the package. This is cheap and catches the most common
  drift. The system-check IDs mentioned in `host-contract` should be checked the same way.
- Have `fls-dev:panel-framework` point and not restate (settled). Also add a one-line check in review:
  the shrunk skill contains no section describing "how panels work".
- Prefer pointing at the shipped reference page and at the code for lists that change often
  (component inventory), as already planned for `components-and-templates`.
- Delete the agent-memory note after folding it in, as the earlier research says, rather than leaving
  a third copy.
- Add a CHANGELOG convention: a change to public API names a skill to update, or says "no skill
  change". Do not build tooling for it.

## 3. Overly long skills eating context

Reports:
- Skill descriptions are listed within a shared budget. When the listing overflows, descriptions are
  dropped, starting with least-used skills, silently, so those skills stop triggering:
  https://claudeissues.com/issue/59921-skill-descriptions-silently-dropped-from-system-prompt-above-some-cumulative-siz
  and https://claudeissues.com/issue/68135-bug-skill-listing-truncated-with-descriptions-dropped-due-to-context-budget-cons
- Explanations of the cap (a per-entry cap is reported, and `when_to_use` counts toward it; figures
  conflict between sources, so check the current docs):
  https://dev.to/rulestack/your-claude-code-skills-description-is-being-cut-the-1536-char-cap-and-the-shared-listing-budget-4a77,
  https://dev.to/rulestack/too-many-claude-code-skills-how-the-listing-budget-decides-which-descriptions-claude-sees-4a6m,
  https://dev.classmethod.jp/en/articles/claude-code-skill-context-budget/
- Skills often do not trigger by description alone (a blog reports roughly a 50% autonomous trigger
  rate; directive wording helps): https://dev.to/lizechengnet/why-claude-code-skills-dont-trigger-and-how-to-fix-them-in-2026-o7h
  and https://towardsdatascience.com/a-session-start-hook-raised-claude-code-skill-firing-from-15-to-62/
- The source skill is 894 lines. A body that long is loaded whole when invoked.

What the spec can do:
- Eight skills plus the existing ten-plus plugins in FLS add to the same budget. Keep each
  description to one or two sentences, distinct from the others, starting with the trigger ("Use when
  defining a panel..."). Count the new descriptions' characters in the plan.
- Keep each `SKILL.md` short, with depth in `resources/` read on demand (the `claude-code-authoring`
  rule). A target such as under 150 lines per skill is a plan decision. The entry skill is the map and
  holds no detail.
- Do not copy the 894-line skill's generic half into skills. Move only what an agent needs to act, and
  point to `docs/` (settled: API reference lives there) for the rest.
- Have the `fls-dev` shrunk skill reference the plugin skills by name only where the FLS reader needs a
  trigger, not a full map.
- QA step: run `/context` or `/doctor` in FLS with all plugins loaded and confirm the eight
  descriptions are present and not name-only.

## 4. Stale agent docs generally

Covered in section 2. One extra point: `answers.md` fixes that the README holds manual init steps for
hosts without `plugin-base`. That is a second copy of what `templates/` and `init_checks.md` say. It
will drift. The spec can have the README steps be generated from, or checked against, the plugin's
`templates/config.md` (a test that every config key in the template appears in the README steps), or
keep the README short and point at the template file by repo-relative path.

## 5. Upgrade scripts that do too much or too little

(No web source: this is from the project's own conventions and common experience.)

Too much, the usual complaints:
- Auto-commit or auto-push the developer did not ask for, mixing the upgrade with other changes.
- Bumping pins and re-locking dependencies inside a command that also rewrites code.
- Running destructive steps (reset, force-delete, regenerating files over local edits).
- Reading a changelog by guessing, then applying steps the changelog did not ask for.

Too little:
- Printing "see the changelog" and leaving the developer to find the flagged steps.
- Not running the host's tests, so a breaking change shows up later.
- Missing a flag (for example a Tailwind rebuild) because the command read only the latest entry, not
  every entry between the two tags.
- Silent skipping when a version tag is absent.

What the spec can do (all consistent with what is settled):
- `update` reads every entry between the two tags, not just the last; if the old tag is unknown or the
  changelog lacks an entry, stop and report, never guess.
- Per flag, one step: `requires_migrations` runs `makemigrations --check` then `migrate`, as the host's
  conventions say; `requires_template_review` lists `changed_template_paths` that the host overrides
  and reports them (does not edit); `requires_settings_change` reports the required settings and does
  not edit settings; `requires_tailwind_rebuild` runs the host's rebuild command from config. Decide in
  the plan which steps edit and which only report, and say it in the command.
- No commit, no push, no pin bump, no `uv lock` (out of scope, settled). End the report with what the
  developer should do next, including the `ref` edit if a marketplace is in use.
- Report the deprecation warnings found (the one-tag rule) as findings, with the old surface that is
  about to go.
- Run the host's tests using the test command from config; if the key is missing, say so and stop that
  step, do not guess a command.
- Be re-runnable: a second run after a partial run changes nothing it already did.

## 6. Consumer-suite and downstream test scripts: flaky or slow

(General experience; no web source.)

Common complaints:
- The script depends on each consumer's machine state: a stale virtualenv, a different database, a
  pointer to a path that is not an editable install, so results differ per developer.
- It runs the consumer's whole suite, which is slow, so nobody runs it before a tag.
- A consumer fails for its own reasons, and the script cannot tell that apart from a package break.
- Output buried in noise, or exit status that hides a failed consumer.
- A stopped run leaves consumers in a modified state.

What the spec can do:
- The script runs only the command from each consumer's `.claude/panel-framework/config.md` (settled).
  If a consumer lacks the key, it reports "skipped: no test command" and counts it as not run, not as a
  pass.
- Run consumers one after another, print a one-line pass/fail/skip per consumer with the command and
  duration, and exit non-zero if any failed. Allow a path argument to run one consumer.
- Do not modify any consumer: no checkouts, no installs, no migrations of the consumer's own database
  beyond what its test command does. Document that the consumer's environment must already use the
  package as an editable install (settled), and have the script check this first, by printing the
  resolved package path from the consumer's own environment, and fail fast with a clear message if the
  path is not the working copy.
- Show a clean-baseline hint: say that a failure should be compared with the consumer's result without
  the package changes before blaming the package. Do not automate this.
- Keep the gitignored list format trivial (one path per line, `#` comments).
- Do not parallelise in this spec. If it is slow, the fix is a tighter `Test command` in the
  consumer's config, which is each host's decision.

## 7. Spec-level checklist drawn from the above

1. Primary documented route: `--plugin-dir`. Marketplace route documented with a verify step and a
   fallback (re-add the marketplace).
2. Qualified skill names everywhere; entry skill name checked against other plugins; no stray
   `SKILL.md` outside `skills/`.
3. Short, distinct skill descriptions; short skill bodies; depth in `resources/` and `docs/`.
4. Drift test (names, settings, components, system-check IDs) beside the FLS-word test in
   `tests/invariants/`.
5. `update` reads all entries between the tags, reports vs edits stated per flag, no commit, no pin
   bump, tells the developer how to refresh the plugin.
6. Consumer-suite script skips a consumer with no test command and does not count it as a pass,
   verifies the editable install, never modifies a consumer, and exits non-zero on any failure.
7. `plugin.json` version bumped on every tag and printed by `update`.
8. Manual QA: `/context` shows the descriptions; the `${CLAUDE_PLUGIN_ROOT}` argument expands to the
   right plugin; both `panel-framework:panel-framework` and `fls-dev:panel-framework` resolve.

## Sources

- https://claudeissues.com/issue/46594-bug-plugin-marketplace-update-silently-fails-to-upgrade-installed-plugin-no-erro
- https://claudeissues.com/issue/41885-plugin-marketplace-auto-sync-fetches-but-never-pulls-so-updates-are-never-applie
- https://claudeissues.com/issue/49410-marketplace-auto-update-fetches-but-doesnt-pull-so-plugin-updates-never-apply
- https://claudeissues.com/issue/44276-marketplace-plugins-from-github-repos-are-not-auto-updated
- https://claudeissues.com/issue/76882-plugin-marketplace-update-fetches-new-version-but-doesnt-update-installed-plugin
- https://claudeissues.com/issue/14061-bug-plugin-update-does-not-invalidate-plugin-cache
- https://claudeissues.com/issue/62473-bug-plugin-cache-not-rebuilt-after-git-pull-on-marketplace-repo-localpluginsread
- https://claudeissues.com/issue/72162-bug-m-plugin-marketplace-update-reload-plugins-does-not-pick-up-pushed-plugin-ch
- https://claudeissues.com/issue/21754-bug-structural-changes-to-a-local-marketplace-are-not-picked-up-until-the-market
- https://claudeissues.com/issue/88005-bug-cowork-stays-pinned-to-stale-plugin-version-from-custom-git-marketplace-mark
- https://claudeissues.com/issue/76467-bug-ref-pinned-plugin-marketplace-is-un-updatable-settings-json-ref-edit-ignored
- https://claudeissues.com/issue/83368-autoupdate-in-extraknownmarketplaces-logs-a-successful-sync-but-never-persists-t
- https://claudeissues.com/issue/83608-extraknownmarketplaces-directory-source-global-registry-entry-silently-overwritt
- https://claudeissues.com/issue/78119-bug-repo-committed-extraknownmarketplaces-enabledplugins-never-processed-in-clau
- https://claudeissues.com/issue/17988-bug-a-local-directory-type-extraknownmarketplaces-is-not-automatically-added
- https://claudeissues.com/issue/16890-bug-extraknownmarketplaces-key-doesnt-work-as-alias-must-match-marketplace-json
- https://claudeissues.com/issue/87030-feature-request-project-scoped-plugin-install-should-also-write-extraknownmarket
- https://claudeissues.com/issue/61346-feature-plugin-marketplace-list-should-display-the-configured-git-ref
- https://claudeissues.com/issue/78645-bug-plugin-and-marketplace-source-refs-not-surfaced-in-ui-users-cannot-see-which
- https://claudeissues.com/issue/31678-docs-plugin-marketplace-docs-missing-ref-separator-and-update-behavior-for-pinne
- https://claudeissues.com/issue/58873-docs-plugin-marketplace-docs-omit-deleted-ref-behavior-when-sha-is-pinned
- https://claudeissues.com/issue/88838-bug-two-plugins-can-claim-the-same-skill-name-and-both-install-silently-and-it-s
- https://claudeissues.com/issue/45818-skill-name-collision-across-plugins-fully-qualified-name-resolves-to-wrong-plugi
- https://claudeissues.com/issue/43297-marketplace-plugin-skill-gets-silently-mapped-to-official-plugin-skill-instead-o
- https://claudeissues.com/issue/41022-bug-plugin-skill-short-name-resolution-fails-for-some-plugins-unknown-skill-erro
- https://claudeissues.com/issue/36114-bug-skills-ui-conflict-and-hiding-of-local-skills-when-plugin-package-name-local
- https://claudeissues.com/issue/57690-plugin-skill-md-scan-should-be-scoped-to-declared-skill-paths-not-recursive
- https://code.claude.com/docs/en/plugins-reference
- https://claudeissues.com/issue/59921-skill-descriptions-silently-dropped-from-system-prompt-above-some-cumulative-siz
- https://claudeissues.com/issue/68135-bug-skill-listing-truncated-with-descriptions-dropped-due-to-context-budget-cons
- https://dev.to/rulestack/your-claude-code-skills-description-is-being-cut-the-1536-char-cap-and-the-shared-listing-budget-4a77
- https://dev.to/rulestack/too-many-claude-code-skills-how-the-listing-budget-decides-which-descriptions-claude-sees-4a6m
- https://dev.classmethod.jp/en/articles/claude-code-skill-context-budget/
- https://dev.to/lizechengnet/why-claude-code-skills-dont-trigger-and-how-to-fix-them-in-2026-o7h
- https://towardsdatascience.com/a-session-start-hook-raised-claude-code-skill-firing-from-15-to-62/
- https://www.claudepluginhub.com/skills/nsheaps-plugin-management-plugins-plugin-management/plugin-management
- Spec files: `idea.md`, `answers.md`, `research_plugin_distribution.md` in this directory.

status: ok
