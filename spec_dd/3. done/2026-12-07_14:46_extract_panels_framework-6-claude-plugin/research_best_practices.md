# Research: best practices for a plugin shipped in a library repo, and for upgrading a host

Scope: what is established practice, applied to this spec. Settled points in `idea.md`, `answers.md` and
`research_plugin_distribution.md` (repo is both package and marketplace, relative-path source, plugin
version equals the tag, `ref` pin, host-contract checks, `update` reads changelog flags) are not
repeated except where a doc fact changes or sharpens them. Claims marked (own knowledge) are not
web-verified in this session.

## 1. Marketplace and versioning: doc facts that shape the spec

1. **Version precedence.** Claude Code resolves a plugin's version as `plugin.json` `version`, then the
   marketplace entry `version`, then (no version anywhere) the commit SHA for a relative-path plugin in a
   git-hosted marketplace. Setting `version` in both places is not an error for Claude Code: it uses
   `plugin.json` silently, but `claude plugin validate` reports the mismatch. **Rule for this spec: set
   `version` only in `plugin.json`; leave it out of the `marketplace.json` entry.** That gives the
   release step exactly one file to bump and removes the mismatch class.
   (https://code.claude.com/docs/en/plugins/host-marketplace.md, https://code.claude.com/docs/en/plugins/loading.md)
2. **A pinned `version` freezes consumers.** "If you set `"version": "1.0.0"` and push new commits
   without changing it, users don't receive them." Consumers on a copied (non-local) install stay on the
   cached copy until the string changes. So the invariant "plugin.json version == latest tag" is not just
   tidy, it is what makes installs update at all. It also means a forgotten bump silently ships stale
   skills: worth a test (section 5).
3. **Local path installs ignore `version`.** A marketplace added from a local directory loads
   relative-path plugins in place at every session start (or `/reload-plugins`), whatever the version
   string says. A `--plugin-dir` plugin is the same. So FLS developers (`claude.sh` `--plugin-dir`, or a
   sibling-clone `directory` marketplace) always see the working copy, and `version` matters only for
   git-sourced consumers. The tag/ref pin is what a git consumer controls.
4. **Pin the marketplace, not the plugin entry.** With the relative-path source
   (`"source": "./claude_plugins/panel-framework"`), the plugin is fetched together with the marketplace
   clone, so the pin that matters is the marketplace source's `ref`. Two ways, both documented:
   - Project `.claude/settings.json`: `extraKnownMarketplaces.<name>.source = {"source":"github","repo":"...","ref":"vX.Y.Z"}`
     plus `enabledPlugins: {"panel-framework@panel-framework": true}`.
   - CLI: `claude plugin marketplace add owner/repo#vX.Y.Z --scope project` (the `#<ref>` suffix pins a
     branch or tag).
   `ref` and `sha` on the plugin entry exist only for `github`/`url`/`git-subdir` entry sources, so
   they do not apply to a relative-path entry. (The distribution research's "ref on the entry" is the
   marketplace source's ref.) `update` therefore edits `extraKnownMarketplaces.panel-framework.source.ref`
   in the host's settings, not the entry.
5. **Enabling is not installing.** `enabledPlugins` in a committed `.claude/settings.json` alone does
   not install a plugin from a git marketplace: each contributor runs
   `claude plugin install panel-framework@panel-framework --scope project` once. Exception documented:
   a relative-path plugin in a marketplace "added from a local path" needs no install, and one in a git
   marketplace can be loaded for the session with `/reload-plugins` (or `CLAUDE_CODE_SYNC_PLUGIN_INSTALL=1`
   for `-p` runs). `extraKnownMarketplaces` applies only in a trusted folder and is silent otherwise.
   The README/upgrade-notes marketplace route should state the one-time install command and the trust
   caveat. (https://code.claude.com/docs/en/plugins/org.md, loading.md)
6. **Moving the `ref` moves the cache.** A new `ref` re-fetches the marketplace ("a declared marketplace
   whose source changed in settings: Claude Code re-fetches it") and a changed `plugin.json` version
   produces a new cache dir `cache/<marketplace>/<plugin>/<version>/`. After an update mid-session the
   user must run `/reload-plugins`. `update` should end its report with that line when it moved the ref.
7. **Names.** Entry `name` must equal manifest `name` (both `panel-framework`); marketplace top-level
   `name` must be unlikely to collide because a user cannot register two marketplaces with the same
   name, and reserved official names are refused. Idea says marketplace name is `panel-framework`; fine.
   Note the install id is therefore `panel-framework@panel-framework`. Renames later need a top-level
   `renames` map, so the plugin name chosen now is effectively permanent. `displayName` in `plugin.json`
   changes the label without breaking installs.
8. **Validate in the release step and in CI.** `claude plugin validate .` (marketplace root) checks JSON,
   required fields (`name`, `owner`, `plugins`), `..` in relative sources, and each relative plugin's
   `plugin.json`. A missing directory passes validation and fails at install, so also assert the
   directory exists in a test. (https://code.claude.com/docs/en/plugin-marketplaces)
9. **Marketplace repo cost.** The whole repo is cloned for a git marketplace; only submodules holding
   plugin files are fetched (v2.1.295+). Keep plugin files out of Git LFS (arrive as pointer files).
   Executables belong in `scripts/` not a top-level `bin/` (claude.ai org sync rejects `bin/`). The
   plugin should keep any scripts it needs inside `claude_plugins/panel-framework/` because anything
   outside the plugin directory is not copied into the cache and paths escaping the plugin root are
   rejected. The consumer-suite script lives in the package's `scripts/`, outside the plugin, which is
   correct: it is a release tool, not plugin content, and nothing in the plugin may read it by path.
10. **No deprecation state for plugins.** Marketplaces have no deprecated flag; only removal via
    `renames` (`null`) and `forceRemoveDeletedPlugins`. Relevant for the later
    `extract-semantic-icons-app-4-claude-plugin`: plan names once.
11. **Release channels are two marketplaces** with different top-level names pointing at different refs.
    Out of scope here; single marketplace pinned by tag is enough.

## 2. Skill authoring

From https://code.claude.com/docs/en/skills and the repo's own `sdd:claude-code-authoring`:

- `SKILL.md` under 500 lines; reference material in sibling files loaded on demand; the body stays in
  context for the rest of the conversation once invoked, so every line is a recurring cost. State what to
  do, not why. Scripts are executed, not loaded, so reference them instead of pasting.
- Link supporting files from `SKILL.md` with a line saying when to read each ("For X, see
  `resources/x.md`") so Claude loads them only when relevant. Use `${CLAUDE_PLUGIN_ROOT}`-relative or
  skill-relative links, never FLS paths.
- **Descriptions:** `description` + `when_to_use` are truncated together at 1,536 characters in the skill
  listing and are in context every turn. Put the key use case first, include the trigger vocabulary a
  user or agent would actually say ("panel", "bulk action", "quick view", "data table", `panel_framework`
  imports), and add `when_to_use` for extra trigger phrases. Eight skills means eight always-loaded
  descriptions: keep each to a sentence or two of trigger words, and make the entry skill's description
  broad and the others narrow so the right one is picked. Set `description` explicitly (otherwise the
  first line of the body is used). Unknown frontmatter fields are ignored without error, so a typo in a
  field name silently does nothing: test frontmatter keys.
- `disable-model-invocation: true` removes the description from context entirely: right for `init` and
  `update` (side effects, user-timed). Use `user-invocable: false` for pure background knowledge skills if
  the sub-skills should not clutter the `/` menu.
- Portability: outside Claude Code only `name`, `description`, `license`, `compatibility`, `metadata`,
  `allowed-tools` are accepted. Not a constraint here, but avoid `argument-hint` only if the skills are
  ever uploaded to claude.ai.
- Verify with a baseline comparison: realistic prompts in fresh sessions with the skill on and off. For
  this spec, a small fixed prompt list (define a panel with a filter; add a bulk action; write a panel
  test) run against the skill set is a realistic acceptance check, and a manual QA step rather than an
  automated test.
- Splitting a 894-line skill into eight fits the guidance: each under 500 lines, a map in the entry skill.
  Duplication across the eight is the main drift risk: put each fact in exactly one skill and link.

## 3. Keeping a generic plugin free of host names

Established patterns, consistent with `Skill(plugin-base:plugin-writing)` and the answers:

- **Config-driven values.** Anything host-specific is a key in `.claude/panel-framework/config.md`; a
  skill says "read the key `X` from the config" with a fallback sentence for an absent key, and the
  template lists keys with a pointer to the skill that defines each key's meaning (already settled).
- **Reach other plugins by skill name from config, never a path.** `${CLAUDE_PLUGIN_ROOT}` resolves to the
  caller's plugin when another plugin's command is read by path; invoke through the `Skill` tool. This is
  also why `update` must be invoked via the Skill tool by an FLS command.
- **Placeholder vocabulary.** Examples in skills should use neutral names (a `Widget`/`Invoice` style
  stub model, `myapp`), which also match the package's own `tests/` stub models, so the example is
  checkable against real tests.
- **Mechanical enforcement** (section 5): a denylist grep over the plugin directory. Keep the denylist in
  one place (a constant in the test), and include both the FLS words from the idea (`freedom_ls`,
  `educator_interface`, `learner_management`, organisation, cohort, learner, `role_based_permissions`,
  `FLS`) and First-Class words if they are known. Beware false positives from legitimate English
  ("learner", "organisation" in a sentence): match whole words, allow an explicit exemption list with a
  reason, and fail on new hits.
- **Plugin names in text.** The plugin may refer to `plugin-base:init` (it is what init runs) but should
  not name `fls-dev`. Add `fls-dev` and `ds:`-style FLS plugin prefixes to the denylist.

## 4. Changelog-driven upgrades

How comparable projects do it, and what to borrow:

- **Django** (https://docs.djangoproject.com/en/stable/internals/release-process/): a deprecated feature
  keeps working, with a warning, for at least two feature releases; the warning class names the removal
  release (`RemovedInDjango51Warning`); warnings are silent by default and shown by `python -Wd`;
  backwards-incompatible changes are listed in the release notes, and detailed upgrade instructions only
  for security/data-loss patch releases. Borrow: name the removal tag in the warning message
  (`...removed in 0.7.0`), so an agent can grep warnings and compare to the target tag. This package's
  rule is a shorter window (one tag, from `idea.md`), which suits a pre-1.0 package with two consumers,
  but note it is stricter on the consumer: the host must fix warnings before skipping a tag.
- **Wagtail** (https://docs.wagtail.org/en/stable/releases/upgrading.html): upgrade one feature release at
  a time (finds which release broke what, surfaces deprecations at each stage); fix deprecation warnings
  on the current version first (enable with `-Wa` / `PYTHONWARNINGS`); read the "Upgrade considerations"
  section of the next release's notes; check the compat table; back up the DB; pin, install,
  `makemigrations`/`migrate`, code changes, test; `collectstatic` in production. Borrow directly for
  `update`'s sequence: (1) run the host tests with warnings as errors for the package's warning class on
  the current tag and report; (2) read changelog entries from the current to the target tag, **one tag at
  a time in order**; (3) per-flag steps; (4) tests.
- **django-allauth** (own knowledge): its `ChangeLog.rst` opens each release with "Note worthy changes"
  and a separate "Backwards incompatible changes" list, often naming the setting and the migration.
  Same shape as this package's flag fields: a human heading plus a short fixed-vocabulary list.
- **Machine-readable flags** are not standard in the Python world: Django, Wagtail and allauth encode them
  only as prose headings. The package's `requires_*` flags are therefore ahead of norm. Practices that
  make them reliable:
  - Fixed key set, documented in one place (the `update` skill's resource, and the top of
    `CHANGELOG.md`), the same keys every entry. A missing key means false only if the doc says so.
  - A parser/lint test of `CHANGELOG.md`: every tag section has the flags with valid values; every
    `changed_template_paths` entry exists at that tag (or existed in the previous tag if removed); the
    newest section equals the version in `pyproject.toml`.
  - Flags must be conservative: when an entry lacks flags or is malformed, `update` treats all four as
    true and tells the user, not silently skipping.
  - `update` reports before it acts for the irreversible parts (settings changes, template review is
    advisory), and runs `makemigrations --check`/`migrate` only when `requires_migrations`.
  - Template review: use `changed_template_paths` to find host overrides of the same relative paths under
    the host's template dirs and list the diffs; do not rewrite them.
- **Order of operations** in `update` relative to the pin: the pin moves first (by `xpkg` or the
  developer, outside `update`), then `update` runs against the new installed version, reading the
  changelog between the previous and the installed tag. Where does `update` learn the previous tag? From
  git history of the host's lock/pin, or the user passes it; the spec must say which, since `update`
  itself does not bump the pin. Suggest: argument `from` (optional), default read from the host's pin in
  the previous commit of the lock file, else ask.
- **Plugin move with the pin.** For hosts on the marketplace route, moving `ref` to the new tag is part of
  the host's pin move, and `update` does it when `extraKnownMarketplaces.panel-framework` exists in the
  host settings (idea says so). Then it tells the user to run `/reload-plugins`.

## 5. Keeping docs and code consistent: tests worth writing

Own knowledge of common practice (Sphinx `doctest`/`linkcheck`, Django's `docs/spelling`, "doc contract"
tests); each maps to a cheap pytest in `tests/invariants/`:

1. **FLS-word denylist** over `claude_plugins/panel-framework/**` (answered: a test in
   `tests/invariants/`). Make the test print file:line of each hit.
2. **Version invariant:** `plugin.json` `version` equals the `pyproject.toml` version equals the top
   `CHANGELOG.md` heading. Run in CI and by the release step before tagging (catches the "forgot to bump"
   case that, per section 1.2, silently freezes consumers). Also assert the marketplace entry has no
   `version` key.
3. **Manifest invariants:** entry `name` == plugin manifest `name` == `panel-framework`; relative `source`
   resolves to an existing directory; no `..`; every skill dir has `SKILL.md` with frontmatter on line 1,
   a `description` (and `description`+`when_to_use` under 1,536 characters), `name` matching the
   directory; each `SKILL.md` under 500 lines. Optionally shell out to `claude plugin validate` when the
   `claude` binary exists, skipped otherwise.
4. **Link/path invariant:** every repo-relative path mentioned in a skill or in `docs/` exists
   (regex over backticked paths and markdown links, e.g. `tests/root_urls.py`, `docs/...`); each
   `resources/` file linked from a skill exists, and each resource is linked from at least one skill.
5. **Symbol invariant:** every `panel_framework.<module>.<name>` or `from panel_framework... import X`
   named in skills/docs imports and resolves (`importlib` + `getattr`). Fenced Python examples in
   `docs/` are at least `ast.parse`-able. The first two carry most of the value: renamed API, stale doc.
6. **Host-contract mirror:** the system checks from spec 4 each have an id (`panel_framework.E001`...).
   Assert every check id appears in `host-contract` and no unknown id does. This is the strongest
   "doc mirrors code" guard in the spec.
7. **Settings mirror:** every `PANEL_FRAMEWORK_*`/`AppSettings` key named in docs exists in the settings
   class, and every setting is documented at least once.
8. **Changelog lint** (section 4).
9. **Config keys:** the keys in `templates/config.md` equal the keys referenced as "read key X" in the
   skills/commands, and each key's pointer resolves to a real skill or resource.
10. **Reference page example.** The skills point at the shipped reference page rather than copying; the
    existing `tests/test_reference.py` already renders it. Optionally assert the page lists every
    `c-panel-*`/`c-data-table*` component that exists in the templates dir, so `components-and-templates`
    cannot go stale by pointing at an incomplete page.
Do not test prose quality in CI; keep that to the QA baseline prompts in section 2.

## 6. Consumer/downstream test runs before a release

Established pattern ("test dependents before release", e.g. Django's `djangoproject` ecosystem tests,
`pytest` plugin pre-release, `pip-check-reqs`-style matrices, own knowledge): the library's CI runs the
library's tests; a separate pre-release step runs each known consumer's relevant tests against the
library's working copy. Practices that apply to the script already decided (reads a gitignored list of
consumer paths, reads the test command from each consumer's `.claude/panel-framework/config.md`):

- **Run against the working copy via the editable install**, not a built wheel, as decided. Verify
  rather than assume: before running, the script should print which `panel_framework` each consumer
  imports (`uv run python -c "import panel_framework; print(panel_framework.__file__)"` in the consumer)
  and fail for any consumer where it is not the package's working copy. A consumer silently testing a
  stale installed copy is the main failure mode of this kind of script.
- **Fail loudly on a missing key or path.** Missing list file, missing consumer path, missing config, or
  missing `Test command` key is an error naming the consumer, not a skip. A skipped consumer looks like a
  pass.
- **Exit non-zero if any consumer fails; run all consumers anyway**, then print a summary table (consumer,
  command, exit status, duration). Do not stop at the first failure, so one run shows the whole blast
  radius.
- **Run each consumer's command in the consumer's own directory with its own environment**
  (`cwd=consumer`, `uv run` there). Pass `-W error::<PackageDeprecationWarning>` via the command or env
  (`PYTHONWARNINGS`) so deprecated use shows up as a failure in the consumer before the next tag removes
  it (Django `-Wd` practice). This turns the one-tag deprecation window into a checked contract.
- **Dirty-state guard.** Refuse to run (or warn) if the package working copy has uncommitted changes
  when invoked from the release step, since the tag will not contain them. The consumer run before
  tagging is meant to validate what will be tagged.
- **Keep it a script, not a command** (decided). Put a one-line pointer to it in `RELEASING.md` as a
  required step before the tag, next to the plugin version bump and the validate test.
- **Side effects.** Consumers' tests may create DBs/browsers; the script must not set up anything for
  them. Document in the script header that each consumer needs a ready environment.
- **Marker vs config command** (answered: config command). A consumer without a usable command key is
  an error at the script, which keeps selection logic in one place (the consumer).

## 7. Concrete implications for the spec

1. Put `version` only in `plugin.json`; release step bumps it with the tag; version invariant test
   guards it. The marketplace entry carries `name`, `source`, `description` only.
2. `update`'s marketplace-route step edits the marketplace source's `ref` (not the entry), and ends with
   the `/reload-plugins` reminder; if the host's setting is absent it does nothing about the plugin.
3. The README's marketplace route lists three commands/settings: `extraKnownMarketplaces` with `ref`,
   `enabledPlugins`, and the one-time `claude plugin install panel-framework@panel-framework --scope project`
   (plus the trusted-folder caveat). Sibling-clone route: local `directory` marketplace needs no install
   and no version bump.
4. Add a short section on the plugin to `RELEASING.md`: bump `plugin.json`, run the invariants,
   `claude plugin validate .`, run the consumer-suite script, then tag.
5. `update` consumes one tag at a time in order, treats missing flags as all-true, uses the deprecation
   warning class to fail host tests on warnings first, and says explicitly how it finds the previous tag.
6. Invariant tests (section 5, items 1-4, 6, 8, 9 are cheap and high value; 5 and 7 as time allows) live in
   `tests/invariants/` with the FLS-word check.
7. Descriptions: write them last, test them with the baseline prompt list, and keep the entry skill the
   broad one.

## Sources

- https://code.claude.com/docs/en/plugin-marketplaces
- https://code.claude.com/docs/en/plugins/host-marketplace.md
- https://code.claude.com/docs/en/plugins/loading.md
- https://code.claude.com/docs/en/plugins/org.md
- https://code.claude.com/docs/en/skills
- https://docs.djangoproject.com/en/stable/internals/release-process/
- https://docs.wagtail.org/en/stable/releases/upgrading.html
- Own knowledge (unverified this session): django-allauth ChangeLog structure; Sphinx doctest/linkcheck
  style doc checks; "test dependents before release" practice.

status: ok
