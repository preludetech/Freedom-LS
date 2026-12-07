# Research: known complaints

Topic: what users commonly complain about when moving Claude Code plugins out of a product repo into a separate plugin repo loaded with `claude --plugin-dir`. Read beside `idea.md` and `answers.md`.

Caveat: findings come from web search snippets. I did not open the issues, so their status (open or fixed) is unconfirmed unless stated. Check the version before relying on any of them.

## 1. Claude Code plugin failure modes

### Duplicate and conflicting plugin copies (matters for the cutover)

- Same plugin loaded from a marketplace and from `--plugin-dir`: both copies can be active, and the behaviour was unclear. Marked resolved, with a suggestion that `--plugin-dir` wins by name. https://claudeissues.com/issue/35423-unclear-behavior-when-same-plugin-loaded-via-marketplace-and-plugin-dir
- A cached plugin with the same name overrides the local `--plugin-dir` one. https://claudeissues.com/issue/19899-bug-cached-plugin-overrides-local-plugin-with-same-name
- Skills loaded twice, from the marketplace clone and from the installed cache. https://claudeissues.com/issue/60375-plugin-skills-loaded-twice-from-marketplace-clone-and-installed-cache and https://claudeissues.com/issue/34122-plugin-skills-loaded-twice-from-cache-and-marketplaces-directories
- Skills exposed under both the plugin name and an install-hash prefix. https://claudeissues.com/issue/62708-plugin-skills-exposed-twice-under-both-plugin-name-and-install-hash-prefix
- Skills duplicated in `/context` and the system prompt, which costs context. https://claudeissues.com/issue/29520-plugin-skills-duplicated-in-context-report-and-system-prompt
- Official docs have a "Name conflicts" section: https://code.claude.com/docs/en/plugins/loading

Relevance: an old worktree that still has `claude_plugins/sdd` while `claude.sh` loads `$CONTROL_PLANE_PLUGINS/plugins/sdd` is exactly this case, if the old copy is also picked up (for example by the project's `.claude/` or an installed copy). The "hard switch" answer avoids this only if `claude.sh` on the old branch still points at the old path. A plugin added by `--plugin-dir` and also listed as enabled from a marketplace would load twice.

### Skills not loading or discovered

- A plugin's root `skills/` is skipped when the plugin also contains a `.claude/` directory (reported on v2.1.92). Relevant because FLS plugins may carry `.claude/` config. https://claudeissues.com/issue/44120-plugin-skills-not-discovered-when-claude-directory-exists-in-plugin
- Plugin visible in `/plugins` but not to Claude with `--plugin-dir`. https://claudeissues.com/issue/14689-bug-plugin-not-visible-to-claude-despite-being-visible-with-plugins-command-with
- Namespaced skill references resolved against the project's local `.claude/skills/` instead of the plugin. Marked resolved Feb 2026. https://claudeissues.com/issue/27332-bug-plugin-skill-references-resolved-against-local-claude-skills-instead-of-plug
- Skills not loaded with `CLAUDE_CONFIG_DIR` set, even via `--plugin-dir`. https://claudeissues.com/issue/20993-skills-not-loaded-when-using-claude-config-dir-environment-variable
- Skill content not delivered after `/clear`. https://claudeissues.com/issue/48071-bug-inline-plugin-skill-content-not-delivered-after-clear-successfully-loaded-sk
- `--plugin-dir` loads skills but never starts the plugin's MCP servers (desktop). https://claudeissues.com/issue/86154-plugin-dir-loads-plugin-skills-but-never-starts-the-plugins-mcp-servers-desktop
- The `agents` subcommand invalidates the plugin cache via `--plugin-dir` but never reloads skills. https://claudeissues.com/issue/73056-bug-agents-subcommand-invalidates-plugin-cache-via-plugin-dir-but-never-reloads
- Marketplace plugins with a structured skills layout inflate the system prompt. https://claudeissues.com/issue/14549-bug-plugin-marketplace-structured-plugin-skills-result-in-inflation-of-skills-in

### `${CLAUDE_PLUGIN_ROOT}` is empty, unsubstituted or inconsistent

This is the main risk of the "references in plugin docs" work, where `claude_plugins/...` paths become `${CLAUDE_PLUGIN_ROOT}`.

- Not substituted in user-invocable (slash command) skills. https://claudeissues.com/issue/44057-bug-claude-plugin-root-not-substituted-in-user-invocable-slash-command-skills
- Hooks: variable not injected into the hook subprocess, so paths become `/hooks/session-start.sh`. https://claudeissues.com/issue/43380-plugin-hooks-fail-claude-plugin-root-not-injected-at-hook-execution-time , https://claudeissues.com/issue/59713-plugin-hooks-claude-plugin-root-not-injected-into-hook-subprocess-environment , https://claudeissues.com/issue/42564-claude-plugin-root-env-var-not-always-set-when-invoking-plugin-hooks , https://claudeissues.com/issue/27145-claude-plugin-root-environment-variable-not-set-for-sessionstart-hooks
- Differs between hooks/skills and the agent's Bash environment for local marketplace plugins (agent gets the cache path). https://claudeissues.com/issue/38699-claude-plugin-root-inconsistent-between-hooks-skills-and-agent-environment-for-l
- Empty after `/clear` or in cron-spawned sessions. Same issue as #48071 above.
- Subagents: `${CLAUDE_PLUGIN_ROOT}` and `${CLAUDE_PROJECT_DIR}` reach the subagent's tool calls as literal strings (closed). https://claudeissues.com/issue/65768-plugin-subagents-cant-resolve-claude-plugin-root-claude-project-dir-no-way-to-re
- Common workarounds: hard-code an absolute path (breaks on plugin update) or use a shell fallback `${CLAUDE_PLUGIN_ROOT:-...}`.

Relevance: FLS's `.claude/ds/scripts/*.sh` wrappers and any script path in a command or resource body can fail in subagents and in some contexts. A path built from `$CONTROL_PLANE_PLUGINS` (set by `claude.sh`) is more robust than `${CLAUDE_PLUGIN_ROOT}` where the latter is empty, but only if that env var reaches subagent and hook shells.

### Worktrees and hooks

- `EnterWorktree` does not see `WorktreeCreate` hooks registered by plugins. https://claudeissues.com/issue/32355-enterworktree-doesnt-see-worktreecreate-hooks-registered-by-plugins
- Deleting a session from `claude agents` skips plugin `WorktreeRemove` hooks. https://claudeissues.com/issue/79872-deleting-a-session-from-claude-agents-skips-plugin-worktreeremove-hooks-hook-fai
- Hooks defined in a separate `hooks.json` were not loaded in one report. https://claudeissues.com/issue/16288-plugin-hooks-not-loaded-from-external-hooks-json-file
- Plugin-shipped agents cannot use hooks, mcpServers or permissionMode (security restriction). https://code.claude.com/docs/en/plugins-reference

### Marketplace layout gotchas

- `skills/`, `commands/` and `hooks/` must sit at the plugin root, not inside `.claude-plugin/`. https://code.claude.com/docs/en/plugins-reference
- Plugins installed from a marketplace are copied to a cache, so files outside the plugin directory (for example `../shared`) are not available. A plugin that reads sibling plugin files or repo-level files breaks. (From the official reference; confirm in the docs.)
- Caching write-up: https://dev.to/wkusnierczyk/claude-code-plugin-cache

## 2. Splitting a repo and moving code with history

The search found little on splitting an existing repo; most results are about the reverse. General points that carried over:

- Cross-repo changes need several PRs or published versions before they land. Block's Cash App experience: https://engineering.block.xyz/blog/from-polyrepo-fragmentation-to-monorepo-leverage
- Rollback does not work across repos, and the same admin work is repeated in each. https://proton.me/blog/engineering-polyrepo-monorepo
- Teams in separate repos drift into divergent conventions. Same Block post.
- Moving files conflicts with in-flight branches; one team recommended a migration script to avoid long freezes. https://medium.com/the-ab-tasty-tech-blog/going-from-a-monolith-to-a-monorepo-715afda1be8c
- History-preserving tools exist, but link and path references inside docs, commit messages and archived specs still point to the old location. Decision frameworks: https://dev.to/beefedai/monorepo-vs-polyrepo-decision-framework-for-engineering-leaders-12nc
- From general git knowledge, not a cited source: `git filter-repo` keeps blame and history but rewrites hashes, so commit hashes quoted in specs and PRs go stale. Feature branches that touch the moved paths get delete/modify conflicts on rebase.

Relevance to this move: the idea already plans for in-flight worktrees (hard switch) and drift (no second copy). The remaining complaint is two-repo changes: a change that needs both an FLS edit (`fls-dev`, `config.md`) and a plugin edit now needs two commits in two repos with no shared review. The plugins and FLS tests also stop being run together.

## 3. Dev tooling that CI depends on living outside the repo

No specific write-up found. The pattern from the answers (CI and pre-commit must not depend on Claude plugins) matches the usual advice: a CI job that checks out a second private repo needs a deploy key or token, and pins drift if it tracks a branch. Not cited. Nothing found contradicting the decision to drop `generate_app_map.py` and `check_test_mirroring.py` from CI.

Things that follow once those scripts leave: `CLAUDE.md` and `.pre-commit-config.yaml` references to `django-stack/scripts/install_pre_commit_hook.sh`, and the ruff exemptions in `pyproject.toml`, need clearing, or they point at paths that do not exist.

## 4. Summary of risks to plan around

1. Duplicate-name loading in worktrees still on old branches (issues #35423, #19899, #60375).
2. `${CLAUDE_PLUGIN_ROOT}` empty or literal in subagents, hooks and some skill bodies (#44057, #65768, #43380, #48071).
3. A `.claude/` directory inside a plugin can hide its `skills/` (#44120).
4. Cache vs local: edits to a `--plugin-dir` plugin should be live, but cached same-name copies can win (#19899).
5. Two-repo changes and stale references (docs, specs, `CLAUDE.md`, ruff config).

status: ok
