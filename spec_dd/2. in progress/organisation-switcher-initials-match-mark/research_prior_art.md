# Research: prior art

Question: what has already been tried for this, here or elsewhere, and what happened?

## Headline

Nobody has tried to align the switcher's initials with the mark's. The mismatch was found in the
pull request review of `user-manual-bugs-open-a-cohort-report-2026-12-09-upstream` and recorded as
this idea. The closest precedent is `ScopeConfig.image_url_of`, a per-scope host callback with a
default that keeps old behaviour. It shipped as an additive framework hook, and the hook asked for
here has the same shape. The same spec also shows the cost of the other option, a template
override: the First Class override of `scope_switcher.html` drifted behind the framework and had to
be deleted.

## Here (FLS)

### The mismatch, as it stands

- `freedom_ls/base/initials.py`: `is_latin` and `two_or_one(first, second)`. Two letters when both
  are Latin, else one grapheme. Used by `User.initials` (`accounts/models.py:171`) and
  `Organisation.initials` (`organisations/models.py:181`).
- `Organisation.initials` (a property, NFC-normalised): `None` when the name has no alphabetic
  character; with 2+ tokens, `two_or_one(tokens[0][0], tokens[1][0])`; with one token,
  `two_or_one(name[0], name[1] or "")`. Its docstring says it "mirrors User.initials". The
  template falls back to a generic icon on `None`.
- `<c-organisation-mark>` (`content_engine/templates/cotton/organisation-mark.html`) order:
  profile logo, logo, `organisation.initials`, the `unknown` icon. Used by
  `organisation-byline.html`, `learner_interface/course_detail.html` and
  `educator_interface/.../partials/organisation_logo_preview.html`. Tests:
  `learner_interface/tests/components/test_organisation_mark.py`, `test_organisation_byline.py`;
  `base/tests/test_initials.py`.
- Framework `initials` filter (`panel_framework/templatetags/panel_tags.py:83`): first letter of
  the first and last words, one letter for one word, `""` for no words. It does not skip digits,
  so "123" gives "1". Tested in `tests/templatetags/test_panel_tags.py:183`.
- `freedom_ls/educator_interface/scoping.py`: `EDUCATOR_SCOPE` already sets
  `image_url_of=organisation_mark_url` (profile logo, else logo, else `None`).

### Earlier specs that touch this

- `spec_dd/3. done/2026-12-08_16:13_panels-framework-add-organisation-switcher/`. Moved scoping and
  the switcher into the framework. Its spec fixes the markup contract: "the `initials` tile on the
  trigger and on each option", with `data-scope-initials` on each tile. So the framework filter was
  chosen by design for a framework with no host model, and nobody weighed `Organisation.initials`
  then.
- `spec_dd/3. done/2026-10-30_19:36_design_learner_course_organisations/` created the organisation
  mark, `Organisation.initials` and `two_or_one` reuse (the monogram rule is documented there).
- `spec_dd/3. done/2026-12-14_21:37_user-manual-bugs-open-a-cohort-report-2026-12-09-upstream/`.
  The direct parent. Its `idea.md` asked for logos in the switcher. Research found the framework
  had already shipped `image_url_of` (0.12.0) and FLS already used it. The spec only added a
  rendered test (`test_the_switcher_shows_a_logo_or_initials_per_organisation`, asserting
  `data-scope-initials` appears once and holds `RV`), fixed a stale mockup rule, and wrote upgrade
  notes. Initials were left alone: the review noticed the mismatch and the user accepted it and
  filed this idea. The research files there (`research_best_practices.md`,
  `research_known_complaints.md`) say to take initials from the first letters of up to two words,
  upper-case, keep a single no-logo path, and cover both paths in a test.
- `claude_plugins/fls-dev/resources/mockup_shells.md` lines 60-65 state the mismatch ("Northside"
  is "N" here, "NO" in the mark; "no icon fallback"; "draw the switcher's own"). That text must be
  rewritten when this lands (the pattern the parent spec used for its "initials tile" line, with a
  `grep` check that the old wording is gone).
- `claude_plugins/fls-dev/skills/panel-framework/SKILL.md` mentions `image_url_of` and
  `EDUCATOR_SCOPE`. It is the other doc to update.
- `docs/user_manual/educator/change-your-organisations-logos-and-bio.md` mentions the mark. Check
  whether it says what the switcher shows without a logo.

## Closest precedent: how `image_url_of` was added (framework 0.12.0, 2026-12-12)

Repo: `/home/sheena/workspace/software_factory/django-panel-framework.git/main`.

- `panel_framework/scoping.py`: field `image_url_of: Callable[[Model], str | None] | None = None` on
  the frozen `ScopeConfig`, a wrapper method `image_url_of_scope(scope)` that returns `None` when
  unset, and an `image_url: str | None = None` field on both `ScopeOption` and `ScopeSwitcher`.
  `scope_switcher(request)` fills them per option and for the current scope. The wrapper keeps
  the template free of `None` checks on the callable.
- `panel_framework/templates/panel_framework/partials/scope_switcher.html`: a `scope_tile`
  `partialdef` takes `image_url` and `label` and draws `<img data-scope-image>` or
  `<span data-scope-initials>{{ label|initials }}</span>`. It is used on the trigger, each option
  and the single-scope static shell. Any initials hook changes this one place.
- Tests in `tests/test_scoping.py` (~lines 366-430): a class with a `ScopeConfig` using a lambda,
  one test that `ScopeSwitcher.image_url` and each `ScopeOption.image_url` carry the value, one
  that a scope with an image has no `[data-scope-initials]` while the other still does, and one
  that an unset `image_url_of` leaves every scope on the tile.
- Docs: `CHANGELOG.md` 0.12.0 entry with the flag block (`requires_template_review: true`,
  `changed_template_paths: scope_switcher.html`, `requires_tailwind_rebuild: true`); `docs/reference.md`
  (the `ScopeConfig` table row, line ~193, and the switcher paragraph, ~232);
  `panel_framework/CUSTOMISING.md` (~102-112); `claude_plugins/panel-framework/skills/components-and-templates/SKILL.md`
  (~158-161).
- Release rules in the CHANGELOG: every entry opens with a flag block, and a breaking change keeps
  the old name for one tag with a `DeprecationWarning`. An additive field with an unset default is
  not breaking, which is why `image_url_of` needed no deprecation.
- The FLS side (`educator_interface/scoping.py`: `organisation_mark_url`, pin bump to 0.12.0) and
  the FLS tests in `educator_interface/tests/test_scoping.py` (~130-154: the config points at the
  function, and the function's three cases).
- Later 0.13-0.19 releases added more optional `ScopeConfig` callables (`create_form_kwargs`,
  `no_scope_url_name`, `activate`), each unset by default. The framework's habit for host-varying
  scope behaviour is an optional callable field on `ScopeConfig`, with a `None` default that keeps
  old behaviour. The framework repo also has other branches (worktrees) that touch `scoping.py`,
  so check for a rebase when a package worktree is paired.

Gotchas from the `image_url_of` work worth reusing:

- A changed `scope_switcher.html` makes `requires_template_review: true`, because a project that
  overrides the partial must re-merge. First Class had such an override
  (`First-Class-LMS.git/main`, copy of the pre-0.12.0 partial using a `scope_logo` tag). The parent
  spec's upgrade notes tell downstream projects to delete the override, not merge into it. This is
  the concrete cost of option 2 (an FLS override of the partial): it shadows the framework file,
  and it already broke once. The `scope_switcher.html` override was no longer present at
  `First-Class-LMS.git/main/templates/panel_framework/partials/` when checked.
- An upstream marker class changed between releases (`data-scope-logo` to `data-scope-image`) and
  broke a downstream test. Keep `data-scope-initials` stable and test through it.
- The 0.12.0 FLS pin reached `main` through another spec's integration, with no upgrade note. This
  spec needs its own note: `requires_package_upgrade` with the new tag, `requires_template_review`
  as the changelog says, `requires_tailwind_rebuild` as the changelog says.

## Precedent for host-supplied initials

- `cotton/panel-avatar-chip.html` in the framework already has an `initials` attribute: "Overrides
  the initials derived from `name`", plus `picture_url` and `fallback_icon` (an icon replaces the
  initials when there is no user). Tests: `tests/components/test_avatar_chip.py` (the override, and
  the icon replacing initials). FLS passes `:initials="stored_user.initials"` from `User.initials`
  (`accounts/templates/accounts/partials/profile_picture_preview.html`). So the framework already
  accepts "the host computes initials, the framework draws them, and an icon is a fallback" for
  people. The same idea applied to scopes is the proposed hook.
- `User.initials` and `Organisation.initials` both return `None` for "no letters" so the template
  falls back. A scope hook returning `str | None`, with `None` meaning the icon, matches
  that.

## What would need to change (from the precedent)

For the hook (answers.md chose it): a `ScopeConfig` field (say `initials_of`, `Callable[[Model], str | None] | None`),
an `initials` field on `ScopeOption` and `ScopeSwitcher`, filling it in `scope_switcher()`, the
`scope_tile` partial choosing image, then the hook's initials, then (hook unset) the `initials`
filter, then (hook set and returns `None`) a generic icon (`c-panel-icon`). Open points the
precedent cannot settle: the name of the field; whether the hook's `None` means icon only when the
hook is set; which icon (the mark uses `unknown`); whether the tile keeps `data-scope-initials` for
the icon case. Plus tests in `tests/test_scoping.py` (hook set, hook returns `None`, hook unset
keeps the filter), a CHANGELOG entry and flag block, `docs/reference.md`, `CUSTOMISING.md`, the
panel-framework skill. On the FLS side: `EDUCATOR_SCOPE` gains the hook pointing at a small
function using `Organisation.initials` (like `organisation_mark_url`, cast the scope), a pin bump, tests in
`educator_interface/tests/test_scoping.py` including the three table rows (Northside to NO,
Acme Corp Ltd to AC, 123 to icon), updating the parent spec's `test_the_switcher_shows_a_logo_or_initials_per_organisation`
(which today asserts `RV`; River Valley still gives `RV` under both rules, so it should still
pass), `mockup_shells.md`, `SKILL.md`, upgrade notes.

Paired package worktree: `Skill(xpkg:extracted-packages)` and `.claude/xpkg/config.md` govern it
(a branch paired with this one, never `main`).

## External prior art (brief)

The FLS research already cites avatar-fallback guidance (Shopify's avatar component renders
initials when the image fails or is absent; other design systems derive up to two initials from
the first letters of up to two words). The parent spec's `research_best_practices.md` and
`research_known_complaints.md` hold the URLs. No external source says the same entity should show
different monograms in two places; the practice is one function for the monogram, used everywhere.
Slack, GitHub and Linear workspace switchers derive the monogram once from the name. This was
not re-searched here.

status: ok
