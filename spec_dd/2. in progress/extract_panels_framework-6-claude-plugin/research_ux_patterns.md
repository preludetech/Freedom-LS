# Research: UX patterns for a library's companion Claude Code plugin and its developer doc

Scope: the developer and agent experience of installing, initialising, using and upgrading the
`panel-framework` plugin, and of reading the package's developer doc. Each section ends with a
recommendation for this spec. Settled decisions in `idea.md` and `answers.md` are taken as given
(init is `/plugin-base:init ${CLAUDE_PLUGIN_ROOT}`; the API reference lives in `docs/`; the README holds install and quick start and carries manual steps for hosts without `plugin-base`).

Evidence tags: **[repo]** read in this worktree, **[web]** fetched or searched (URL given), **[practice]**
established convention from general knowledge, not re-verified here.

## 1. Init flows: check preconditions, report outstanding items, or stop

What `/plugin-base:init` already does **[repo: `claude_plugins/plugin-base/commands/init.md`]**:
find the plugin; follow `resources/init_checks.md` before anything is written; run the merge script
(adds what is missing, prints each addition; a non-zero exit means invalid `settings.json`, nothing
written, show error and stop); follow `resources/init_steps.md`; add the plugin to a launcher script
if the project already lists plugins there; report what was added, what extra steps did, then every
outstanding action.

Pattern, as used by most installers (Django `check`, `manage.py migrate --check`, Wagtail's
`wagtail start`, pre-commit install) **[practice]**: split findings into three classes.

| Class | Behaviour | Panel framework example |
| --- | --- | --- |
| Blocker: carrying on would damage the project or produce nonsense | Stop before any write, say what to fix and to re-run | `settings.json` is invalid JSON (already in `plugin-base`); package not importable / not in `INSTALLED_APPS` (idea says each check stops only when carrying on would damage the project) |
| Outstanding item: the project is wrong but writing config is harmless | Carry on, write config, list under "outstanding" with the exact fix | Host-contract system check fails (no `c-icon`, no page shell, missing site resolver, no Tailwind `@source`) |
| Informational | One line, no action | Config already present; plugin already listed in `claude.sh` |

Guidance for this spec:

- Keep init **write-nothing-until-checks-pass** for blockers only. Treat the package-not-installed
  check as a blocker only if the config template would be misleading without it; otherwise
  reporting is friendlier. Idea.md already assigns: installed and in `INSTALLED_APPS` are checks;
  failing system checks are reported, not a stop. Keep that split and say it in the first lines of
  `init_checks.md` so a reader sees which are blockers.
- Run the package's own `manage.py check` (host-contract system checks) rather than re-implementing
  checks in prose; report each check's id and message verbatim, so the plugin never drifts from the
  code. Django's system-check framework is the natural report format: id, hint, severity
  **[practice]**.
- Final report order: added -> unchanged -> outstanding (actions the human must take) -> where config
  values need setting. This matches `init.md` step 6; do not invent a second format.
- The outstanding list should be **actionable and copy-pasteable** (command or file plus line), and
  say which items the agent can do on request versus which need a human decision.

## 2. Idempotent re-runs

`init.md` already says "adds what is missing and keeps what is there, so a second run changes
nothing" **[repo]**. Conventions that make that testable **[practice]**:

- Merge, never overwrite: existing `config.md` keys keep their values; a new template key is
  appended (and reported as "config gained a key, set its value at path").
- Key on content, not on position: "line already present in `claude.sh`" is checked by plugin path,
  so a re-run does not add a duplicate. `init.md` step 1 writes the plugin path "relative to the
  project root with no `./` prefix" for this reason: a normalised form makes the duplicate check
  reliable.
- Re-run output differs only in the report: "nothing changed" is a valid, explicit result. An empty
  report reads as failure, so print it.
- Re-run is also the **upgrade path for config**: after `update`, running `init` again picks up
  newly added template keys. The `update` command can say "re-run `/panel-framework:init` if the
  changelog entry adds a config key" rather than editing config itself.
- Failure mid-way leaves a state that a re-run completes (write-last-after-checks; script writes
  atomically or reports what it wrote).

For the spec: add a test or manual QA script that runs init twice in a scratch project and asserts
the second run reports zero additions.

## 3. How an update/upgrade command reports per-changelog-entry steps

Established conventions in the Django ecosystem **[web]**:

- **Wagtail**: release notes carry an explicit "Upgrade considerations" section per version, plus a
  dedicated "Upgrading Wagtail" guide
  (https://docs.wagtail.org/en/stable/ , Release notes section). The reader gets a list of things
  to *do*, separate from the list of things that *changed*.
- **django-tables2**: "Upgrade and change log" sits under Reference
  (https://django-tables2.readthedocs.io/en/latest/).
- **django-filter**: a migration guide (1.0, 2.0) nested in the User Guide
  (https://django-filter.readthedocs.io/en/stable/). Migration guides are organised by *what you
  must change*, not by what the library changed.

The panel package's `CHANGELOG.md` is already machine-readable through flags (`requires_migrations`,
`requires_template_review` + `changed_template_paths`, `requires_settings_change`,
`requires_tailwind_rebuild`) **[repo: idea.md]**, which is closer to Wagtail's "upgrade
considerations" than to a plain Keep-a-Changelog log. Pattern for `/panel-framework:update`:

1. **Resolve the range**: from-tag (installed pin / `config.md` / lockfile) to to-tag; if either is
   missing, ask or stop rather than guess; state the range at the top of the report.
2. **Per-entry checklist.** One block per changelog entry (tag), in order, each flag turned into a
   line with one of four states:
   - `done` (the agent ran it: for example `makemigrations --check`, tailwind build),
   - `needs a human` (a decision or an action only the host can take: review overridden template at
     `changed_template_paths`, settings change with the exact setting name),
   - `not applicable` (flag false: say so once, compactly, so the reader knows it was checked),
   - `failed` (command and its output tail).
3. **Deprecations**: list every deprecation warning surfaced by the test run, tied to the one-tag
   removal rule, as "will break in next tag".
4. **Tests**: run the host's test command from config; report pass/fail, count, and whether failures
   touch panel code.
5. **Summary at the bottom** (readers read the end): counts of done / needs-human / failed, then the
   ordered "do these next" list, then explicit non-actions: "pin not bumped, plugin ref not
   re-locked: that is `xpkg`'s / yours" (and when the host uses a `ref`-pinned marketplace, the
   `ref` move is reported as done or as outstanding).
6. **Idempotent and read-mostly**: running `update` twice for the same range yields the same
   report; steps that mutate (migrations, tailwind build) are those the flags ask for, nothing else.

The flags-as-checklist approach also suits agents: each flag maps to exactly one resource section
in `resources/` that tells the agent how to do the step, so the command body stays short
(`sdd:claude-code-authoring`: reusable logic in skills, deeper reading in `resources/`).

Pitfall to avoid **[practice]**: reporting "done" for a step the agent only reasoned about. Use
`done` only for executed commands with exit status.

## 4. Skill entry points: a hub skill mapping to sub-skills; how agents discover the right skill

Claude Code mechanics **[web: https://code.claude.com/docs/en/skills]**:

- At session start each skill's `name` and `description` (plus `when_to_use`) enter context; the body
  does not. Claude matches on the description, then loads the full `SKILL.md`. The combined
  description and `when_to_use` is truncated at 1,536 characters; put the key use case first.
- Every listed skill costs context on every turn, so eight skills means eight descriptions always
  loaded. `/skill-doctor` reports listing cost.
- Keep bodies under about 500 lines; move detail to supporting files and link them from `SKILL.md`
  so Claude knows when to read them.
- `user-invocable: false` hides a skill from the slash menu while keeping it model-invocable (good
  for background knowledge); `disable-model-invocation: true` is for side-effecting commands.

Hub pattern for this plugin **[practice, consistent with idea.md]**:

- The **entry skill** `panel-framework` carries the vocabulary and a **routing table**: "if you are
  doing X, load `panel-framework:<skill>`", one line per sub-skill with the trigger phrased as the
  task the agent has ("add a bulk action", "write a test for a panel", "the quick view dialog
  does not close"), not as the library's noun. The hub should never restate sub-skill content.
- **Each sub-skill's `description` is self-sufficient**: it names the task and the framework terms
  an agent would grep for, so discovery works even when the hub is not read. The hub is a
  backstop, not a gate.
- **Sub-skills link back to the hub** for vocabulary only; they link to peers by skill name
  (never path; `CLAUDE.md` "Plugins").
- **Skills point at the doc by repo-relative path** (answers.md): `docs/<file>.md` for API detail;
  the skill holds the "what to do and the traps", the doc holds the reference. That mirrors how
  Django REST framework divides Quickstart / Tutorial / API Guide
  (https://www.mintlify.com/encode/django-rest-framework mirrors; search result noted official
  site not returned).
- Keep the **map in one place**: the doc index (see section 5) and the hub routing table should
  list the same topics in the same order, so a human and an agent get the same mental map.
- Description-length hygiene: aim for each description under a few hundred characters; eight
  descriptions at 1,536 characters would be a recurring cost.
- Host skills (FLS's `fls-dev:panel-framework`) reach the generic ones by skill name and sit
  *beside* them in discovery: its description must make clear it is the FLS layer ("FLS organisation
  scope, permission hooks, audit-log events") so an agent loads both when working on an FLS section.
  Reaching host skills from the generic plugin goes through a config key (`Related skills`) the hub
  says to read.

## 5. Doc layout for a Django library

Observed layouts **[web]**:

| Library | Layout | Source |
| --- | --- | --- |
| Django REST framework | Quickstart, Tutorial, API Guide (the reference), Topics; Markdown files in `docs/tutorial/`, `docs/api-guide/`; quickstart ends by pointing to tutorial and API guide | https://sources.debian.org/src/djangorestframework/3.16.1-3/docs/tutorial/quickstart.md |
| django-tables2 | Getting started (installation, tutorial, populating a table), Customization (14 task pages), Reference (API, FAQ, upgrade and change log, glossary) | https://django-tables2.readthedocs.io/en/latest/ |
| django-filter | User Guide (install with requirements, getting started walkthrough: model, filter, view, URLconf, template; DRF integration; tips; migration guide), Reference (FilterSet options, filters, fields, widgets, settings), Developer docs (run the test suite) | https://django-filter.readthedocs.io/en/stable/ |
| Wagtail | Getting started, Tutorial, Usage guide, Advanced, Extending, Reference (models, hooks, signals, settings, management commands), Release notes (with upgrade considerations) | https://docs.wagtail.org/en/stable/ |

Common shape: **install and one walkthrough up front, task pages in the middle, flat alphabetical
or topical reference, then upgrade/changelog**. None of them puts the reference in the README.

Recommendation for `docs/` in a package this size (one library, one maintainer, one host plus one
more) rather than a Sphinx site:

- **README**: what it is and who it is for, requirements (Python, Django, apps it needs), install
  (package + `INSTALLED_APPS` + URL mount), the minimal working example (one section, one panel,
  one table), the host-contract setup in a short checklist, "Claude Code plugin" install and manual
  init steps (section 6), links to `docs/`, `CHANGELOG.md`, `RELEASING.md`,
  `DEVELOPING_WITH_A_HOST.md`. Keep it a page; DRF and django-filter both put the getting started
  walkthrough as a single linear path ending in links to deeper docs.
- **`docs/`**: an index file listing the pages in a fixed order, then reference pages. Suggested
  split that matches the plugin skills so content and skills map one to one:
  defining panels, tables and filters, actions and bulk actions, dialogs and quick view, host
  contract, testing panels, components and templates, plus an upgrade page that explains the
  changelog flags and the one-tag deprecation rule (Wagtail's "Upgrading" analogue). One file with
  anchors is acceptable at first (answers.md says "a `docs/` file"); split when it exceeds what a
  reader scrolls.
- **Doc has no links out of the repo** (idea.md): everything repo-relative, so a skill cites
  `docs/<file>.md#anchor` and the doc ships with the tag the skill is pinned to. State the version
  covered at the top ("matches the code at the same tag") so drift is visible.
- Put **worked examples in the doc as complete runnable snippets** (DRF's quickstart and
  django-filter's getting started both show model, view, URL and template together) rather than
  fragments.
- Give each **host-contract requirement one anchor** that the system check message can quote, so a
  failed check points straight at the doc line (Django check `hint`) **[practice]**.
- The doc is the source of truth for API detail; skills carry task guidance and traps and link to
  the doc, so there is one place to correct (idea.md "Splitting the skill once stops the package
  docs and fls-dev from drifting apart").

## 6. Manual-install fallback in the README for hosts without the init tooling

Need: First-Class and marketplace installs lack `plugin-base`, so the README gives the manual steps
the templates describe (answers.md). Patterns **[practice]** (the Claude Code route shapes are from
`research_plugin_distribution.md` section 3, citing
https://code.claude.com/docs/en/plugin-marketplaces and
https://code.claude.com/docs/en/plugins/org.md):

- Section title that names the situation: "Claude Code plugin: install and set up" with a one-line
  statement of who needs the manual part ("no `plugin-base`").
- **Two numbered routes**, each short: (A) `--plugin-dir` line in a launcher script; (B)
  `extraKnownMarketplaces` (github source, `ref` = the package tag) plus `enabledPlugins`. State
  which one the author recommends and that the README does not require either (idea.md:
  install routes are the host's). Show the JSON block verbatim and mark the one value (the tag) the
  reader changes.
- **Then "Create the config"**: show the exact path (`.claude/panel-framework/config.md`), tell the
  reader to copy `claude_plugins/panel-framework/templates/config.md`, and list each key with a
  one-line meaning and a pointer to the skill that owns it (so the README does not restate the
  key's meaning: "Each key's meaning lives in one skill or resource").
  A `cp` command beats prose.
- **Then the other files init would touch** (the README should enumerate exactly what
  `plugin-base:init` does, to keep manual and automatic equivalent): `.claude/settings.json` merges,
  `.gitignore` entry for `config.local.md`, scripts directory. If the plugin's templates add none of
  these, say "nothing else is needed".
- **Verification step**: how the reader confirms it worked (for example, running the host-contract
  system check and loading the entry skill), and "re-run is safe" is not claimable by hand; say
  "do not duplicate lines".
- The manual steps must be **generated from, or checked against, the templates** so they do not
  drift: a small test in `tests/invariants/` that the README's key list equals the template's key
  list is cheap and in the style the package already uses (an FLS-words test is planned there).
- Note for hosts that do have `plugin-base`: "run `/panel-framework:init`; the manual steps below
  are what it does".

## 7. Config file shape for per-project values (markdown key lists)

Existing shape **[repo: research_plugin_distribution.md section 3 and 4; `plugin-base` init]**:
`.claude/<name>/config.md` committed; `config.local.md` gitignored for machine-local values; both
created from `templates/` and merged by `init_plugin.py`, never overwritten.

Conventions for a markdown key list that agents and humans both read **[practice]**:

- **One key per bullet, label then value**, in a stable, parseable form such as
  `- **Test command**: \`uv run pytest -m panels\``. Agents read it as prose, scripts (the
  consumer-suite script reads "Test command") read it with a regex; so choose the one form and keep
  keys' labels identical across the template, skills and the script. Do not mix tables, nested
  bullets and prose for the same key.
- **Each key states its default and whether it is required** inline in the template as a comment
  line beneath it, and points at the **one** skill or resource that defines it (idea.md). The
  template is therefore short; meaning is not duplicated.
- **Empty is explicit**: `(none)` rather than a missing key, so a re-run can tell "not set" from
  "key absent from an older config", and so an agent never invents a value.
- **Lists as comma- or one-per-line bullets**, not prose, for keys that are lists (section modules,
  related host skills by name).
- **Keep keys minimal** (idea.md: a key stays only if a skill or command fails without it). Candidate
  list from idea.md: section modules; test command and how to select panel-related tests;
  page-shell component and base template; related host skills by name. No package path or source.
- **The consumer-suite script is a second reader of the config**: it needs only "Test command"; make
  the script fail with a message naming the consumer path and the missing key, not silently skip.
- **New keys on upgrade**: handled by `init` re-run (section 2); the changelog entry that adds a key
  says so.
- **Host skills by name, not path**: the `Related skills` key holds skill names such as
  `<plugin>:<skill>`, matching the rule that plugins reach each other by a config key or skill name.
- `config.local.md` is for machine-specific values only; with no package path key (idea.md), it may
  be empty, so consider whether it is shipped at all. (`plugin-base` creates it from the template if
  one exists; omit the template if unused.) Flag for the spec.

## 8. Cross-cutting recommendations

1. One report format across `init` and `update`: added / done -> unchanged / not applicable ->
   needs a human -> failed. Re-use `plugin-base:init`'s wording so a reader sees one idiom.
2. Every instruction that a human must act on contains the exact command or file path.
3. Doc, hub skill and README list topics in the same order.
4. Manual README steps and the plugin templates are checked against each other by a test.
5. State "does not do" in the command text: init never edits `enabledPlugins`; update never bumps
   the pin (idea.md); both prevent the commonest surprise.

## Open items for the spec

- Whether `config.local.md` is needed at all once no package path key exists.
- Exact config line format (bold label vs `key: value`), and who parses it (script and agents).
- Whether `update` finds the from-tag from the lockfile, the pin in `pyproject.toml`, or an
  argument; recommend an argument with the lockfile as default and the range printed first.
- Whether the doc starts as one `docs/` file or several; the skills' anchors depend on it.

## Sources

- https://code.claude.com/docs/en/skills (skill discovery, description budget, progressive disclosure)
- https://code.claude.com/docs/en/plugin-marketplaces, https://code.claude.com/docs/en/plugins/org.md (via `research_plugin_distribution.md`)
- https://django-tables2.readthedocs.io/en/latest/
- https://django-filter.readthedocs.io/en/stable/
- https://docs.wagtail.org/en/stable/
- https://sources.debian.org/src/djangorestframework/3.16.1-3/docs/tutorial/quickstart.md (DRF docs layout; the official DRF site was not returned by search)
- Repo: `claude_plugins/plugin-base/commands/init.md`, `idea.md`, `answers.md`, `research_plugin_distribution.md`

status: ok
