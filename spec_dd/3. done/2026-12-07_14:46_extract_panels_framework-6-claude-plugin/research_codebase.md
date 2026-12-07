# Research: what the codebase gives this spec, and where it conflicts

Spec `extract_panels_framework-6-claude-plugin`. Scope: FLS worktree
`/home/sheena/workspace/lms/freedom-ls-worktrees/extract_panels_framework-6-claude-plugin` (call it FLS),
package checkout `/home/sheena/workspace/software_factory/django-panel-framework.git/main` (the package),
First-Class `/home/sheena/workspace/first_class/First-Class-LMS.git/main`.
Paths below are relative to the FLS worktree unless they start with `PKG:` (the package checkout) or
`FC:` (First-Class). "SKILL" means `claude_plugins/fls-dev/skills/panel-framework/SKILL.md` (895 lines).
No web sources were used; everything here is read from disk.

## 0. Findings that change the idea's assumptions

1. **The SKILL has almost none of the FLS content the idea says stays.** A grep for
   `role_based_permissions`, `audit`, `organisation` (as FLS org scope), `can()` hooks finds no hit
   except the `CoursePageActionMixin` example (SKILL:90-91). "Organisation scope, `role_based_permissions`
   hooks, audit-log events" are not in this skill. They live in `fls-dev:multi-tenant`, `educator-interface`,
   `domain-glossary` and `fls-dev/resources/multi_tenant.md`. What the SKILL holds that is FLS-specific is:
   named FLS apps, paths and test files; FLS component wrappers (`c-button`, `c-back-link`, `c-dropdown-menu`,
   `c-icon`, `c-callout`); FLS examples (cohort, learner, course outline, organisation admin); a few
   FLS product rules; the allauth and shell-side-panel rules. The "stays in fls-dev" part is therefore
   mostly a **mapping table** (generic `c-panel-*` primitive to FLS wrapper), the FLS test list, and the
   FLS-only product rules, not organisation/permission/audit prose.
2. **The "host-contract system checks (from spec 4)" do not exist in the package at v0.5.1.** The package's
   registered checks are only `check_icon_names`, `check_panels`, `check_task_backend`,
   `check_site_resolver` (`PKG:panel_framework/apps.py:20-23`): ids `panel_framework.E001`-`E010` (E009
   is `EDITABLE_LIST_PANEL_ERROR_ID`, E010 is the icon check) and `W001` (task backend), `W002` (site
   resolver), `W003` (icon draws nothing) (`PKG:panel_framework/checks.py`). Nothing checks
   `INSTALLED_APPS`, the Cotton loaders/builtins or `COTTON_SNAKE_CASED_NAMES`; those are only in README
   install step 2 (`PKG:README.md:29-53`). `host-contract` skill and `init_steps.md` ("run the host-contract
   checks") can only mirror the checks that exist (W001, W002, W003, E001-E010) unless a spec adds the
   missing ones. Confirm which spec was meant by "spec 4"; no done spec in `spec_dd/3. done/` carries that name.
3. **First-Class cannot run `/panel-framework:init` today.** `FC:claude.sh:11-18` loads only
   `django-stack`, `fls-dev`, `sdd` from `submodules/Freedom-LS/claude_plugins/`, and that submodule has
   no `plugin-base` or `extracted-packages` (glob of `submodules/Freedom-LS/claude_plugins/*/.claude-plugin/plugin.json`:
   django-stack, fls-content, fls-dev, sdd, turn-progress, productivity). `FC:.claude/settings.json:56-60`
   enables only `ds`, `fls-dev`, `sdd`. `FC:config/settings_base.py:136` still installs
   `freedom_ls.panel_framework` and `FC:pyproject.toml` has no `django-panel-framework` dependency: its submodule
   predates the extraction. So the answer "the plugin's `init` still runs `/plugin-base:init`" works in First-Class
   only after the FLS submodule is bumped to a commit that holds `plugin-base` AND `claude.sh` gains a
   `plugin-base` line. That is a sequencing risk for the "First-Class route" in the upgrade notes
   (idea "What is settled", Upgrade notes).
4. **The package's `CHANGELOG.md` is not in the installed wheel**, so `update` cannot read it from
   `panel_framework.__file__`'s site-packages. `PKG:pyproject.toml:36-40`: wheel is `packages = ["panel_framework"]`
   only; sdist includes `README.md` and `CHANGELOG.md` but `PKG:tests/test_distribution.py:118-132` only checks
   the sdist. A host with the editable link has it; a host on the locked copy does not.
   From the plugin side, `${CLAUDE_PLUGIN_ROOT}/../../CHANGELOG.md` works for a `--plugin-dir` load of the
   checkout but probably not for a marketplace install (only the plugin directory is copied into the cache;
   see `research_plugin_distribution.md` section 3). The spec must pick a source: git tags via
   `git -C <checkout>`, the GitHub raw URL at the tag, or a copy shipped in the plugin.
5. **A generic-word check on the plugin directory must not scan the package's own docs and code.** The
   package already uses "cohort", "learner", "organisation", "educator" in code comments and in the reference
   page's example content: `PKG:panel_framework/templates/panel_framework/reference/_examples.html:21,38,75,193,203,252,267,307,481,503`,
   `PKG:panel_framework/bulk_actions.py:78,205`, `PKG:panel_framework/models.py:58,66`,
   `PKG:panel_framework/views.py:102,162`, `PKG:panel_framework/templatetags/panel_tags.py:147-148`
   (`"educator_interface:interface"`, `/educator/cohorts/42`), `PKG:panel_framework/CUSTOMISING.md:92`. So
   the `claude_plugins/panel-framework/` skills cannot quote the reference page's labels or the docstrings
   verbatim, and the test word list must apply to the plugin directory only. `freedom_ls` is the only word the
   package already bans (`PKG:tests/test_import_guard.py:13`, scope: `.py` under `panel_framework` and `tests`).
6. **`xpkg` pins the package's `main` copy, but a paired worktree has its own plugin copy.** `.claude/xpkg/config.md:5-12`
   registers `django-panel-framework` with `Repo` (bare repo) and `Link worktree` blank, so each FLS branch that
   changes the package gets `<Repo>/<branch>`. A `--plugin-dir` line in `claude.sh` can name only one directory.
   If it names `<Repo>/main/claude_plugins/panel-framework`, skill edits made in the paired worktree are not
   what the session loads; if it names a branch worktree, it breaks on other branches. See section 6.

## 1. Section-by-section split of `fls-dev:panel-framework`

Verdict key: **G** generic, moves to the package plugin; **F** FLS-specific, stays in `fls-dev`;
**G+F** generic rule with FLS names, examples or component wrappers to strip or re-home; **D** drop or rewrite.
"Target" is a suggested home among the eight skills in the idea (`panel-framework` entry, defining a panel,
tables and filters, actions and bulk actions, dialogs and quick view, host contract, testing panels,
components and templates). A visual-rule target is not in the idea's list: see the note under Part C.

### Part A. Frontmatter and framing (1-16)

| Lines | Content | Verdict | Notes |
|---|---|---|---|
| 1-5 | Frontmatter. `description` names "FreedomLS", `allowed-tools: Read, Grep, Glob` | D | Package skills get their own descriptions without FLS words. The `fls-dev` shrunk skill keeps the name `panel-framework` and a description of the FLS delta. |
| 7-10 | Title, "`panel_framework` is an installed package (github.com/preludetech/...)" | G | Entry skill. |
| 10-16 | "A rule about how a page looks lives here, not in the brand guidelines": names `Skill(fls-dev:educator-interface)`, `Skill(brand-guidelines)`, `Skill(fls-dev:frontend-styling)` | F | Routing to FLS skills. Stays as the pointer at the top of the slimmed FLS skill. |

### Part B. "What it is" (18-141): the API map

| Lines | Content | Verdict | Target / notes |
|---|---|---|---|
| 20-29 | `panels.py`: `Panel`, `PanelStack`, `TabSet`, `DataTablePanel`, `InstanceDetailsPanel`, `EditableListPanel` incl. `refresh_events`, `max_entries`, `noun`, `layout` | G | defining a panel |
| 30-41 | `views.py`: `ListViewConfig`, `ObjectViewConfig`/`InstanceView`, `StatusBadge`, `HeaderStat`, `in_menu`, `is_in_menu`, `list_view = None`, `get_back_link` | G | defining a panel (sections/views) |
| 42-58 | `tables.py`: `DataTable`, `TableQuery`, `PANEL_TABLE_PAGE_SIZE`, `compact`, `row_detail_template_name`, child rows, `get_row_template_name`, `get_row_sequence`, `detail_row` kinds | G | tables and filters |
| 59-85 | `actions.py`: `PanelAction`, `FormPanelAction`, `ConfirmAction`, `ReasonMixin`/`ReasonForm`, `refusal_response`, `row_param`, `get_hidden_fields` | G | actions and bulk actions |
| 86-91 | `EditableListPanel.get_actions()`, capability derivation; **90-91** "`CoursePageActionMixin` (`educator_interface/panels/common/course_page.py`)" | G+F | Keep 86-90 generic ("an action overrides `permission_object` and `has_permission` when `can()` has no rule for the page's instance"); the `CoursePageActionMixin` example is F. `can()` here is the host's own permission seam; the generic skill must describe the seam without naming `role_based_permissions`. |
| 92-97 | `context.py` (`ctx.once`), `filters.py` (`ToggleFilter`, `PeriodFilter`), `quick_view.py` | G | defining a panel / tables and filters / dialogs and quick view |
| 99-100 | `widgets.py` `PanelClearableFileInput` | G | actions (file fields) |
| 101-105 | `bulk_actions.py`: `PermittedBulkAction[ActorT]`, `scope_for_request`, registry | G | actions and bulk actions |
| 106-113 | `lazy_panels.py`, `errors.py`, `show_as_of` | G | defining a panel |
| 114-116 | `housekeeping.py`: sweeps; "the host schedules them" | G | host contract |
| 117-118 | `static/panel_framework/js/`; **118** "FLS's base templates load both" | G+F | Generic: which scripts the host's base template must load. F: the FLS sentence. |
| 119-124 | Default shell, `npm run panel_framework_css`; **120-124** "FLS passes its own shell (`educator_interface/interface.html`, `accounts/account_page.html`) ... the default shell, compiled css and vendor scripts are unused here" | G+F | Generic: default shell renders when no `template_name`; a CSS/template-class change in the package needs `npm run panel_framework_css`. F: which FLS shells and that FLS compiles the framework CSS into its own Tailwind build. Host contract / components and templates. |
| 125-126 | Public names: `__all__`; `tasks`, `checks`, `field_display`, `templatetags` private | G | host contract |
| 128-141 | Component and partial inventory under `templates/cotton/`, `templates/panel_framework/partials/`, `modal/`; "`ls <package dir>/templates/cotton/` is the current list" | G | components and templates. Point at the package's reference page and `CUSTOMISING.md` primitives table rather than copy the list (the idea says so; `PKG:tests/invariants/test_customising_guide.py` already pins `CUSTOMISING.md`'s lists to the code, a stronger guarantee than a skill copy). |

### Part C. "Sites, bulk runs and the task backend" (143-175)

All of it is generic framework contract; only three sentences are FLS.

| Lines | Content | Verdict | Notes |
|---|---|---|---|
| 145-146 | "The framework imports nothing from another `freedom_ls` app, so it cannot ask `site_aware_models`..." | G+F | Rewrite generic: "the framework imports nothing from the host; the host names the request's site through `PANEL_FRAMEWORK_SITE_RESOLVER`." |
| 147-154 | Setting, default `panel_framework.sites.current_site_or_none`, `SITE_ID` wins over host name; **153-154** "FLS sets `freedom_ls.site_aware_models.models.get_cached_site` in `config/settings_base.py`" | G+F | 153-154 is F (keep as the single FLS line). |
| 155-165 | `resolve_site`, `BulkActionRun.objects.for_request/for_site/create(site=...)`, 422 "This request belongs to no site." | G | host contract. Also in `PKG:README.md:127` (setting only). |
| 166-170 | `panel_framework.W001` task backend | G | host contract (`PKG:panel_framework/checks.py:95-124`) |
| 171-175 | `panel_framework.W002` site resolver; **174-175** "FLS sets its own resolver and never sees it" | G+F | Last sentence is F (`PKG:panel_framework/checks.py:173-207`). |

The same material appears in FLS in `fls-dev/resources/multi_tenant.md:21` and `fls-dev/skills/multi-tenant/SKILL.md:15`,
both of which say "Detail in the `panel-framework` skill": those pointers must keep resolving after the split
(point at `panel-framework:host-contract`, or keep the SKILL's FLS-side summary).

### Part D. "How it looks and behaves" (177-679)

Mostly generic: these are the rules the package's templates implement and its invariant tests enforce.
The strip list (FLS names or wrappers to rewrite for the generic copy):

| Lines | Subsection | Verdict | FLS content in it |
|---|---|---|---|
| 179-243 | Triggers and buttons | G+F | 221 example "Deactivate Organisation admin" (FLS role and glossary verb); 190 uses `<c-modal-footer>`, `<c-panel-button-*>`: fine (package components). |
| 245-264 | Controls are components | G+F | 250-252 "FLS's wrappers forward to its own `c-button`, `c-back-link`" (F). 261, 258-264 name host components `<c-back-link>`, `<c-button variant="link">`: the generic skill must say `<c-panel-back-link>` and `<c-panel-button variant="link">`; the FLS skill keeps the wrapper map. 253-255 `css/panel_framework.css`, `CUSTOMISING.md`: G. |
| 266-284 | Page header | G+F | 266-278 G. 279-284 allauth page rules (`account/password_set.html`, `account/base_entrance.html`, reauthenticate): F. |
| 286-317 | Panels | G+F | 302 "(a cohort's Settings tab: Name, Staff, Status)" and 316 "one course among several": F examples to swap for neutral ones. |
| 319-391 | Tables | G+F | 336-338 badges "You", "Inactive", "Also a learner" (F examples); 353-355 "(a cohort over the report's learner limit)" (F example, rule G); 365-369 "course outline" (F example, rule G); 370-375 EditableListPanel focus and `#scope-announcer` (G: `PKG:...partials/announcer_host.html:6`, `alpine-components.js:1747`); 385 `CourseOutlineTable` in `educator_interface/panels/course/content_preview.py` (F, the worked example for child rows; a generic skill needs a package-side example instead, e.g. in `PKG:tests/stub_panels.py`). |
| 393-409 | Filters and sorting | G | none. `FILTER_SEARCH_THRESHOLD` (`PKG:README.md:235-238`). |
| 411-511 | Dialogs, sheets and the quick view | G+F | 446-449 `<c-callout>`, `<c-admonition>` host components (name them as "the host's callout" generically); 450-451 tone rule uses FLS glossary verbs Delete/Remove/Deactivate/Reactivate (verbs stay in `domain-glossary`; keep the rule generic: "a confirm that deletes is `error`, one that flips a state is `primary`"); 457-462 "Deactivate 2 cohorts?", "a Deactivate confirm ... says nothing about deleting" (F wording); 466-470 "all 3 selected learners", "Add to cohort?" (F examples); 493-497 "shell side panel (`side-panel-dialog` in `_base_interface.html`: the educator navigation, the learner course outline)" (F; the generic rule is "the host's shell navigation panel is not a framework sheet"); 502-503 "A preview opens in `#app-modal` at the wide size, titled '<title> (Preview)'" (F product rule; `data-modal-size="wide"` mechanism is G: `PKG:panel_framework/templates/panel_framework/partials/modal_host.html:100-131`; the "for previews only" policy at 504 is a framework CSS guarantee that only `[data-modal-size="wide"]` widens, G). |
| 513-538 | Selection bar | G+F | 535 `<c-dropdown-menu>` is the host component; generic: `<c-panel-dropdown-menu>`. Examples 538 ("N records changed") are neutral. |
| 540-630 | Adding and editing records, file fields | G+F | 564-567 allauth management page (F); 573-574 "Entering an email for a person who may already exist searches as you type" (F product rule, educator add-staff); 610-611 `Skill(fls-dev:file-storage)` (F; the generic skill states the host owns the storage alias and validators, and points to a host skill through a config key); 620-623 "toast from `partials/messages.html`" (F: FLS's partial; the generic version is in `PKG:README.md:166-171`, "where the host's middleware adds queued messages to the response"). |
| 632-637 | Placement | G+F | 634 "as the brand's visual system says" (F pointer). The rule (a control sits beside the thing it changes; which page of an app holds which action is the app's skill) is G. |
| 639-679 | Padding, gaps and phones | G+F | 645-648 "the learner table's Courses cell", 662-663 "for course rows" (F examples). |

Note on the idea's open question: the split of "How it looks and behaves" is **not** "mostly generic, with a few
exceptions to find". It is generic rules with FLS examples interleaved in about 20 places. The cheapest correct
split is: package skill holds each rule once with a neutral example; `fls-dev:panel-framework` holds the FLS example
list and wrapper map and does not restate the rule.

### Part E. "What enforces it" (681-765)

| Lines | Content | Verdict | Notes |
|---|---|---|---|
| 683-686 | `tests/invariants/test_templates.py` in the package fails on most rules; "FLS applies the same rules through `panel_framework.testing.template_rules`, in `freedom_ls/educator_interface/tests/invariants/test_panel_template_rules.py` and `freedom_ls/base/tests/invariants/test_panel_template_rules.py`" | G+F | The helper library `panel_framework.testing.template_rules` (`PKG:panel_framework/testing/template_rules.py`, ~30 public functions: `hand_styled_control_links`, `dialogs_missing_a_part`, `python_files_setting_the_modal_trigger_by_hand`, ...) and `panel_framework.testing.action_rules` are a **host-facing test API**: the `testing-panels` or `host-contract` skill should document how a host calls them. The FLS file paths are F. |
| 686-710 | List of package test names | G (verify) | Package-owned tests: `test_no_control_link_is_hand_styled`, ... (`PKG:tests/invariants/test_templates.py`, 62 tests). Checked: `test_no_framework_template_calls_the_host_callout` (638), `test_only_the_callout_and_the_field_error_draw_an_alert` (667), `test_no_button_hand_writes_a_touch_height` (554), `test_the_quick_view_is_never_modal` (586), `test_every_entry_trigger_names_its_entry` (808) exist in the package. **Two names in the list are FLS tests, not package tests**: `test_no_fls_panel_template_calls_the_site_callout` (`freedom_ls/base/tests/invariants/test_panel_template_rules.py:99`) and `test_no_educator_module_sets_the_modal_trigger_template_by_hand` (`freedom_ls/educator_interface/tests/invariants/test_panel_template_rules.py:154`). The SKILL's sentence "The package's tests: ..." wrongly includes them: F. The generic copy should list the rules, not test names, which drift. |
| 711-715 | Action placement; FLS `freedom_ls/base/tests/invariants/test_panel_action_placement.py` runs `action_rules.add_actions_not_in_header` | G+F | Package half (`test_an_add_action_renders_in_the_panel_header_...`) G; the FLS file is F. |
| 715-722 | Playwright: `assert_canvas_holds_only_boxes` in `freedom_ls/tests/playwright_helpers.py`; `educator_interface/tests/playwright/test_touch_targets.py` | F | Both are FLS files. The generic `testing-panels` skill can say "write the same check for your host"; the package's own Playwright tests are `PKG:tests/playwright/` (`test_component_reference_flow.py`, `test_quick_view_flow.py`, `test_data_table_flow.py`, ...). |
| 724-729 | `freedom_ls/base/tests/invariants/test_app_templates_use_app_components.py` | F | FLS-only (content-engine widgets). |
| 731-757 | "Three guards" | G+F | (1) import guard `PKG:tests/test_import_guard.py`: G, reworded "the host's module names". (2) bulk-run scoping `PKG:tests/invariants/test_bulk_run_scoping.py` G, with FLS twin `freedom_ls/educator_interface/tests/invariants/test_bulk_run_scoping.py` F; the rule (only `for_site`, `for_request`, `create` on `BulkActionRun.objects`) is a **host rule worth keeping generic**. (3) `REQUIRED_ICON_NAMES` (`PKG:panel_framework/checks.py:49-80`): G; **748** FLS wrapper `freedom_ls/base/templates/cotton/panel-icon.html` F. Note: `PKG:tests/invariants/test_icon_names.py` is the real test. |
| 753-757 | `test_panel_form_buttons.py`, `accounts/tests/test_allauth_pages.py`, `test_profile_picture_flow.py` | F | |
| 759-765 | Three more package invariants (`test_reason_mixin.py`, `test_alpine_registration.py`, `test_public_names.py`) | G | All three exist in `PKG:tests/invariants/` (also `test_cotton_names.py`, `test_icon_names.py`, `test_customising_guide.py`, `test_tokens.py`, `test_bulk_run_scoping.py`, `test_templates.py`). |

### Part F. "Visual checklist" (767-894)

A QA-time list ("What QA checks in a screenshot of a panel-framework page, at every viewport"), 45 bullets.
It is generic in rule and mostly generic in wording. It is the only part of the SKILL that serves a different
reader (QA, not a developer): it is consumed through `## Rule Files` in `.claude/sdd/config.md:94`
(`Panel-framework pages (tables, actions, dialogs, the quick view): claude_plugins/fls-dev/skills/panel-framework/SKILL.md`),
which `sdd:do_qa`, `sdd:qa_fix` and `sdd:capture-feedback` read by path (`claude_plugins/sdd/commands/do_qa.md:26`,
`qa_fix.md:25`, `skills/capture-feedback/SKILL.md:17`, `resources/do_qa_layout_review.md:82`).
FLS-named bullets:

| Lines | Bullet | Verdict |
|---|---|---|
| 836-838 | numbered list "(the course outline)" | G+F example |
| 839-841 | preview dialog "(Preview)" | F |
| 842-846 | "The shell side panel has no header and no close control" | F (shell) |
| 854-856 | "the learner table's course rows are spaced at least 8px" | F |
| 874-876 | Set-password and reauthenticate "entrance layout" | F |
| 815 | "a Deactivate dialog does not mention deleting" | F wording (glossary verb) |
| everything else | | G |

Two options the spec has to choose between, with this finding: (a) the checklist moves to the plugin as
`resources/visual_checklist.md` and `.claude/sdd/config.md:94` gains a second Rule Files line pointing at the
package copy (a path into the package checkout: a path to another plugin's file is what `plugin-writing` forbids
for plugins, but `## Rule Files` is project config, so allowed); (b) it stays in `fls-dev` and restates generic rules,
which the idea rejects ("without restating them"). Also: `capture-feedback` **rewrites Rule Files after a QA run**,
so an edit that belongs in the generic checklist would land in the package checkout, which per `CLAUDE.md`
"Extracted packages" must go through the paired worktree (`/xpkg:start_package`). `sdd:capture-feedback` has no
knowledge of that rule today.

### Summary of line ranges

- Moves (generic, after stripping FLS words): 7-10, 20-91 (minus 90-91 example), 92-141 (minus 118, 120-124), 143-175 (minus 145-146, 153-154, 174-175 wording), 179-679 (minus the strip list in Part D), 683-686 helper concept, 686-710 package rules, 731-751 guards, 759-765, 767-894 (minus the five FLS bullets).
- Stays in `fls-dev` (F): 1-5 (rewritten frontmatter), 10-16, 90-91, 118, 120-124, 153-154, 174-175, the Part D strip-list items, 684-686 file paths, 696-698 FLS test names, 703-704, 711-729, 748, 753-757, the five checklist bullets.
- Approximate size: about 85 percent of the 895 lines are generic in substance. The FLS residue is roughly 120 lines of reworded or relocated text, not a standalone body of "organisation / permission / audit" guidance.

## 2. Neighbours that point at `fls-dev:panel-framework`

Every reference below must keep resolving, or be repointed, in the same change.

| File:line | Reference | Action |
|---|---|---|
| `claude_plugins/fls-dev/skills/educator-interface/SKILL.md:9-11` | "How a table, action, filter, dialog or quick view looks and behaves is `Skill(fls-dev:panel-framework)`" | Keep; the shrunk skill still exists. Optionally add `panel-framework:*` skill names. The skill's placement table (13-30), Learner Courses tab etc. is page-by-page FLS and stays as idea says. Lines 22-23, 37, 42, 65, 72, 83, 134, 189-192 mention quick view as an FLS page behaviour: stays. |
| `claude_plugins/fls-dev/skills/alpine-js/SKILL.md` | Inventory table (rows 17-62, store row 72). Package-owned rows (File = `panel_framework`): `panelDropdownMenu` (22), `sidePanel` (24), `refreshTimer` (29), `appModal` (49), `quickView` (50), `rowDetail` (51), `childRows` (52), `tableSelection` (53), `eventRefresh` (54), `refocusAfterRequest` (55), `bulkRuns` store (72); sentence at 64 ("`quickView` and `sidePanel` declare `running: false`...") | The idea drops only `appModal` and `quickView`. **Eleven rows are package-owned**, and the other nine have the same drift problem. Decide whether to drop all package-owned rows (they are generated by `PKG:static/.../alpine-components.js` and `shell-components.js`, with `PKG:tests/invariants/test_alpine_registration.py` already guaranteeing every template `x-data` is registered) or only the two the idea names. Note: `refreshTimer` row (29) cites FLS templates (`comms/...`), `refocusAfterRequest` row (55) cites `educator_interface/panels/cohort_report_downloads.html`, and `panelDropdownMenu` row (22) says "changes in the package repo, not here": those are the FLS-specific parts to keep as "used in" if the rows stay. |
| `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md:204-264` | Verb and event rules: `deactivated`/`reactivated`, `removed`, `bulk_action` entity, "Buttons and dialogs use the verb: Deactivate, Reactivate, Remove, Delete" (235) | Stays (idea). The SKILL's tone rule (450-451) and Deactivate dialog rules (457-462, 815) restate glossary verbs; the generic skill must not. |
| `claude_plugins/fls-dev/skills/testing/SKILL.md:118` | "The panel framework's own tests live in the package repo ... FLS's tests of its panels run in the normal tiers" | Stays; add pointer to `panel-framework:testing-panels`. The idea names `_panel_test_tables` as the example of the DB-unblock rule; that fixture is **in the package** (`PKG:tests/conftest.py:40-41`, session-scoped, autouse, uses `django_db_blocker`), and FLS's `fls-dev/README.md:105` mentions it. No FLS file defines `_panel_test_tables` (grep over `**/*.py` of the FLS worktree: none). So "what a sanctioned test-only module is" must be sourced from FLS's own test-organisation text (`fls-dev/resources/testing.md`) while the fixture example now comes from the package; the generic `testing-panels` skill documents the fixture (idea: "session-scoped table creation"). |
| `claude_plugins/fls-dev/skills/template/SKILL.md:17` | "`Skill(fls-dev:panel-framework)` for a panel-framework page" | Keep. |
| `claude_plugins/fls-dev/skills/multi-tenant/SKILL.md:15`, `claude_plugins/fls-dev/resources/multi_tenant.md:21` | `BulkActionRun` is not site-aware; "See the `panel-framework` skill" / "Detail in the `panel-framework` skill" | Keep or repoint to `panel-framework:host-contract`. |
| `claude_plugins/fls-dev/skills/app-settings/SKILL.md:17`, `icon-usage/SKILL.md:15`, `git-worktree-setup/SKILL.md:29` | Mention `panel_framework` the package (copy of `AppSettings`, icon wrapper, `tailwind.panel_framework.css` link) | No skill pointer; unaffected unless wording says "the panel-framework skill". `icon-usage:15` long line not read in full; check at plan time. |
| `claude_plugins/fls-dev/README.md:27-30` | "Skills (18)... FLS-specific: ... `panel-framework`", counted from disk | Update only if the skill count or classification changes (it does not if the shrunk skill keeps its name). README states "Thin overlays (reference the `ds`/`sdd` skill, add only the FLS delta)": the shrunk skill is now this kind, but of a plugin outside the FLS tree. |
| `.claude/sdd/config.md:94` | Rule Files entry | See Part F. |
| `.claude/skills/brand-guidelines/visual.md:80,83,85,96,98,110` | "Skill(fls-dev:panel-framework): it names the component for each job and how it looks" | Keep pointing at the FLS skill (it exists). Line 80 says the FLS skill "names the component for each job": true for the FLS wrapper map, not the generic rules. |
| `.claude/xpkg/config.md:5-12` | Package registered | Untouched. |
| `CLAUDE.md:101-109` | "Extracted packages" | Untouched; any plugin text change in the package goes through a paired worktree. |

There is no reference to `panel-framework` in the `ds` or `sdd` plugins (grep of `claude_plugins/` outside `fls-dev`: none), so no cross-plugin
ripple. Memory notes `.claude/agent-memory/sdd-qa-data-helper/reference_*.md` mention the package; `CLAUDE.md` says do not use memory: ignore.

## 3. `plugin-base`: what a plugin must supply, and how init edits `claude.sh`

Files: `claude_plugins/plugin-base/commands/init.md`, `README.md`, `scripts/init_plugin.py`,
`skills/plugin-writing/SKILL.md`, `templates/settings.json`, `.claude-plugin/plugin.json`.
**There is no `templates/config.md`, `resources/init_checks.md` or `resources/init_steps.md` inside plugin-base**;
those are files each plugin ships and `plugin-base` reads.

### What a plugin supplies (`plugin-writing` SKILL:41-67, `plugin-base/README.md:10-20`)

| File in the plugin | What init does | Does the panel plugin need it? |
|---|---|---|
| `.claude-plugin/plugin.json` with `name` | `name` is `<name>` for `.claude/<name>/` (`init_plugin.py:145`). Existing examples carry `name`, `version`, `description` only (`claude_plugins/extracted-packages/.claude-plugin/plugin.json`, `fls-dev/.claude-plugin/plugin.json`). | Yes. `version` must equal the package tag. |
| `commands/init.md` | One line: run `/plugin-base:init ${CLAUDE_PLUGIN_ROOT}` through the `Skill` tool; frontmatter `description`, `allowed-tools: Read, Write, Edit, Bash, Glob, Skill` (`extracted-packages/commands/init.md`, `fls-dev/commands/init.md`). | Yes, copy that shape. |
| `templates/settings.json` | Merges into `.claude/settings.json`: adds missing keys, appends missing list items, never changes a value (`init_plugin.py:44-66`). `{{plugin}}` becomes the plugin dir (relative inside the project, absolute outside). | Yes, for one line: `"Skill(panel-framework:*)"` under `permissions.allow` (precedent `fls-dev/templates/settings.json:4`, `extracted-packages/templates/settings.json:4`). No script entries, so no `{{plugin}}`. Not `enabledPlugins`: `plugin-base`'s own template adds that for plugin-base only (`templates/settings.json`); FLS's `enabledPlugins` (`.claude/settings.json:198-205`) is set by hand or by the plugin's own init, and the idea says the plugin adds no `enabledPlugins` key. |
| `templates/config.md` | Creates `.claude/<name>/config.md`, or adds missing `## ` sections and missing `- key:` bullets (`init_plugin.py:69-109`; `KEY_BULLET = ^- ([^:]+):`). Comments (`<!-- -->`) survive in new sections. | Yes. Keys must be `- key: value` bullets under `## ` headings, blank values allowed (`fls-dev/templates/config.md` is the model, with an HTML comment pointing at the README for each key's meaning). |
| `templates/config.local.md`, `templates/gitignore`, `templates/wrapper_scripts/*` | Copy when absent / add lines / copy executable | Probably none. `config.local.md` is only needed if a machine-specific key exists (the idea's config keys are all committed). |
| `resources/init_checks.md` | Followed before anything is written; says which results stop init | Yes: package installed and in `INSTALLED_APPS`. |
| `resources/init_steps.md` | Followed after the merge; extra steps; outstanding actions | Yes: run host-contract checks, report. See finding 0.2. |

### How init finds the plugin and edits the launcher (`plugin-base/commands/init.md`)

- Step 1 (lines 12-15): `<plugin>` is `$ARGUMENTS` when it is a directory; "inside the project, write `<plugin>`
  relative to the project root with no `./` prefix". A plugin in the package checkout is **outside the project**, so
  `<plugin>` is an absolute path (`init_plugin.py:38-41` `plugin_reference`).
- Step 5 (lines 31-33): "If the project already lists its plugins somewhere, such as a script that starts Claude Code
  with each plugin, add this plugin there the same way the others are added. If it lists them nowhere, skip this step and
  say nothing." There is **no script and no `launcher_editing.md`** any more (the older `ds`-owned approach in
  `new-plugin-user-docs/research_plugin_and_concrete.md:19-22` is superseded). The edit is done by the model following
  the prose, so "the same way the others are added" is the only rule.
- Today's FLS `claude.sh:11-22` has two forms to copy:
  - in-tree: `--plugin-dir "$SCRIPT_DIR/$PLUGINS_ROOT/claude_plugins/<name>"` (the form for every FLS plugin);
  - out-of-tree: a shell variable `CONTROL_PLANE_PLUGINS=/home/sheena/workspace/control_plane_plugins/plugins` (line 11)
    and `--plugin-dir "$CONTROL_PLANE_PLUGINS/writing"` (line 14). An absolute path to a sibling clone has precedent, and
    it is machine-specific text in a committed script. Whether `claude.sh` is committed in FLS and First-Class was not
    checked (no git access in this run); `FC:claude.sh:1-9` calls itself "Generated by the django-stack (ds) plugin init".
- `FC:claude.sh:11-18` uses `PLUGINS_ROOT="submodules/Freedom-LS"` and three in-tree lines; the package plugin would need
  a path **outside** both `$SCRIPT_DIR` and the submodule: a new variable or an absolute path.
- The idea says "the way the other plugins are listed", but the other plugins are all inside the repo tree and the package
  plugin is not, so "the same way" has no exact analogue. Expect the init step to need a variable for the package checkout
  location (a machine-specific value) that is not a config key in the idea's list ("No package path ... the plugin needs
  neither"). A tension: the claude.sh line necessarily carries a package path, in a file outside `.claude/panel-framework/config.md`.
  `.claude/xpkg/config.local.md` holds the `Repo` for the same package on each machine (`xpkg` README, `init_steps.md:17-19`),
  so the path is already known per machine; the plugin could read it through xpkg's `packages.py get <package> Repo`, but that is a
  plugin-to-plugin script reach, which `plugin-writing` forbids ("A plugin reaches another plugin through a key in this
  config or by skill name, never by path").

### Layout rules to follow (`plugin-writing`)

One job; running means loaded (no checks on how Claude Code started); follow conventions, never enforce; own files via
`${CLAUDE_PLUGIN_ROOT}`; project values in `.claude/<plugin>/config.md` (`config.local.md` for machine values, gitignored);
init is one line; each rule written once (no "shared with the other plugins" copies); "Cleaning up" four-question test.
Existing layouts as reference: `claude_plugins/extracted-packages/` has `.claude-plugin/plugin.json`, `commands/{init,sync_pin,
finish_packages,start_package}.md`, `README.md`, `resources/init_steps.md`, `scripts/`, `skills/extracted-packages/SKILL.md`,
`templates/{config.md,config.local.md,gitignore,settings.json}`. `fls-dev` adds `resources/` (15 files), `templates/wrapper_scripts/`.
Both ship a `README.md` that counts skills and commands "from disk"; `fls-dev/README.md:15-23` documents each config key and which
file reads it (the model for "each key's meaning lives in one place and the template points there").

### Config-reading precedent

- `fls-dev/scripts/config_value.sh` prints one key of `.claude/fls-dev/config.md`.
- `extracted-packages/scripts/packages.py` (`list`, `get <package> <key>`, `worktree <package>`) merges `config.md` and
  `config.local.md` key by key.
- `plugin-base/scripts/init_plugin.py`'s `merge_config` is the parser the template format is designed for.
The consumer-suite script (idea) must read each consumer's `.claude/panel-framework/config.md` for the test-command key. It lives in the
package repo, so it cannot import any of these; it needs its own small `- key: value` reader. The format is the same as the three above.

### Test coverage precedents in FLS

- `tests/test_plugin_base_init.py` covers `init_plugin.py` in the FLS repo ("`tests/test_plugin_base_init.py` in the host repo covers it", README:25).
- `tests/test_sdd_portability.py:17-43` is the closest precedent for the FLS-word check: a `BANNED` dict of compiled regexes, a
  `TEXT_SUFFIXES` set, `SDD.rglob("*")`, `EXCEPTIONS: dict[str, str] = {}` ("fix the file, never add an exception"), a self-test that every
  exception still names a tool, and positive and negative fixture tests for the regexes. It bans another plugin's path and skill prefix
  (`\b(?:ds|fls-dev|xpkg):[a-z]`, line 38). The panel plugin's word list is the same shape with FLS words.

## 4. `xpkg`: the pin and release flow, so `update` does not overlap

Files: `claude_plugins/extracted-packages/commands/{start_package,sync_pin,finish_packages,init}.md`, `scripts/`, `skills/extracted-packages/SKILL.md`,
`.claude/xpkg/config.md`, `claude_plugins/fls-dev/scripts/{rebuild_after_rebase.sh,prepare_landing.sh}`.

- **Pairing**: a package is a bare repo (`Repo`) with worktrees inside it. `<Repo>/<Main branch>` is the main worktree;
  the paired worktree of a host branch is `<Repo>/<host branch>`, on a package branch of the same name (`SKILL.md:13-16`).
  `/xpkg:start_package <package>` creates and links it; `UV_NO_SYNC=1` keeps `uv run` from replacing the editable link (`SKILL.md:52-64`).
  Here: `Repo = /home/sheena/workspace/software_factory/django-panel-framework.git`, `Link worktree` blank (`.claude/xpkg/config.md:5-12`).
- **During work**: `/xpkg:sync_pin` pushes the package branch and pins the host to the commit (`sync_pin.md:21-45`): `pyproject.toml` and `uv.lock`
  only, subject `Pin <package> to <short sha>`.
- **At finish**: `/xpkg:finish_packages` (`finish_packages.md`): rebases the paired branch onto the package main, runs `Tests` (`uv run pytest`), fast-forwards main, runs `Setup`
  then `Tests`, then **follows `<main>/<Release guide>` (`RELEASING.md`) "to the point where the release commit and its tag exist locally"**, pushes branch and
  tag, runs `pin_package.sh <package> <tag>`, commits `pyproject.toml` and `uv.lock` as `Pin <package> to <tag>`, removes the paired worktree, runs `uv sync` and
  `check_package_pins.py --landing`. Without a `Release guide` it bumps the `pyproject.toml` version, edits the changelog and tags `v<version>`.
  **Consequence**: the `plugin.json` version bump belongs in `RELEASING.md` step 3, because `finish_packages` follows that file and nothing else. The idea's
  "release step in `RELEASING.md` also bumps `plugin.json`" works with no xpkg change, but `tests/check_release_tag.py` should also learn it (see section 5), or a
  release can pass `finish_packages` with a stale plugin version.
- **No overlap risk on pins**: `update` must not call `pin_package.sh`, `uv lock`, or edit `pyproject.toml`'s dependency line. The one place `update` and `xpkg`
  touch the same file is `uv.lock` / `pyproject.toml`: the idea assigns those to `xpkg` (`finish_packages` Step 5) and to the developer in a project without xpkg.
  `update`'s `ref` move in `extraKnownMarketplaces` is a file xpkg never touches (`pin_package.sh` edits the pin only; not read in full, check at plan time).
- **`update`'s "from tag" and "to tag"**: the "from" version is whatever the host last pinned (`git log -p` on `pyproject.toml`, or `uv.lock`'s recorded commit via
  `check_package_pins.py`), the "to" version is the new pin. In an xpkg project `update` runs after `finish_packages` has pinned; it can read the old pin from the previous
  commit. Keep that read in `update`, not in a script of xpkg.
- **Pins during a paired-worktree spec are commits, not tags** (`SKILL.md:49-50`: "The host branch never lands while a pin is a commit"). `update` must tolerate a
  commit pin (FLS today during this very spec would pin a commit, then a tag).
- **FLS-side script that already handles the link**: `fls-dev/scripts/rebuild_after_rebase.sh` "links paired package worktrees again" after `uv sync`; its `xpkg directory`
  config key (`fls-dev/templates/config.md:11`) is the existing pattern for one plugin reaching another's scripts by config key. A parallel, optional key for the new plugin in
  `fls-dev/templates/config.md` would follow it; it is not required if `fls-dev` reaches the panel plugin by skill name only.

## 5. The package repo (`PKG:`)

### Files and layout (v0.5.1, tag date 2026-12-06)

- Root: `README.md`, `DEVELOPING_WITH_A_HOST.md`, `RELEASING.md`, `CHANGELOG.md`, `LICENSE`, `pyproject.toml`, `package.json`, `.gitignore`, `.github/workflows/tests.yml`,
  `panel_framework/` (with `CUSTOMISING.md` inside the package), `tests/` (including `tests/clean_install_check.sh`).
- **Does not exist**: `docs/`, `scripts/`, `claude_plugins/`, `.claude-plugin/`, `CLAUDE.md`, `.claude/`, `uv.toml`. All of these are new in this spec.
- `pyproject.toml`: `version = "0.5.1"` (line 7); `[tool.hatch.build.targets.wheel] packages = ["panel_framework"]` (36-37);
  `[tool.hatch.build.targets.sdist] include = ["panel_framework", "LICENSE", "README.md", "CHANGELOG.md", "pyproject.toml"]` (39-40): **a new `docs/` file or the plugin dir would be omitted from the sdist**
  unless the list grows; a git-URL install (PEP 508 `@git+...@v0.5.1`) builds from the clone and never needs them. `testpaths = ["tests"]`, `--strict-markers`, one marker `playwright`
  (lines 42-52). `--disable-socket --allow-hosts=127.0.0.1,::1` in `addopts`.
- `[tool.ruff]` `select` includes `T20` (no `print` in production), `S` (bandit), `DTZ`, `PT`: a new `scripts/` Python file must satisfy ruff (`uv run ruff check` and `ruff format --check` run in CI,
  `.github/workflows/tests.yml:20-21`). `tests/check_release_tag.py:34` uses `# noqa: T201` for its print: a script that prints needs the same.
- `.gitignore` (read via grep): `.venv/`, `node_modules/`, `.coverage`, `.pytest_cache/`, `.ruff_cache/`. The gitignored consumer-list file needs a new line.
- CI (`tests.yml`): ruff, `makemigrations --check`, `npm ci`, stylesheet-is-committed check, `uv build`, distribution tests against the wheel, `clean_install_check.sh`, Playwright install, `uv run pytest`, then on `v*` tags
  `uv run python -m tests.check_release_tag "$GITHUB_REF_NAME"`. A new `tests/invariants/test_<plugin>_*.py` runs under the plain `uv run pytest` step (the idea's answer: "a test in `tests/invariants/`").

### README.md: install vs API reference (answers.md: "a `docs/` file holds the API reference; the README stays install and quick-start")

| Lines | Section | Kind |
|---|---|---|
| 1-6 | Title, requirements | Install / intro (stays) |
| 8-17 | Licence, Contributing | Install-side (stays) |
| 19-117 | Install (steps 1-4: dependency pin at `v0.5.1` (line 25), `INSTALLED_APPS`, Cotton loaders and `COTTON_SNAKE_CASED_NAMES = False`, `migrate`, first `BookTable` list page) | Install + quick-start (stays). Line 25 pins the tag: `RELEASING.md` step 5 already says "update the tag in the install snippet". |
| 119-127 | Settings table (`BULK_BACKGROUND_THRESHOLD`, `PANEL_TABLE_PAGE_SIZE`, `PANEL_FRAMEWORK_SITE_RESOLVER`) | API reference (moves) or stays as install config; the table has 3 rows only, and the SKILL's section on `PANEL_FRAMEWORK_SITE_RESOLVER` is far more detailed |
| 129-238 | Panels and components: Form panels (131-175), Where an action renders (177-192), Buttons (194-215), List rows (217-233), Filter search (235-238) | API reference (moves to `docs/`) |
| 240-247 | Component reference (mount `panel_framework.urls` under `DEBUG`) | Install-side but short; the entry skill must say how to mount it. `PKG:panel_framework/urls.py` has `app_name = "panel_framework"` and `path("components/", component_reference, name="component_reference")` (line 17); mounting is the host's `path("panel-framework/", include("panel_framework.urls"))`, as FC does at `FC:config/urls.py:105` (with the old `freedom_ls.` prefix). The view is `@staff_member_required` (`PKG:panel_framework/reference.py:427`); test settings expose it through `PKG:tests/urls.py:44` and `PKG:tests/root_urls.py:9-10` (`test-panel/components/`, with `admin/` so `admin:login` reverses). |
| 249-253 | Customising (points at `panel_framework/CUSTOMISING.md`) | Stays as a link |
| 255-263 | Developing (points at `DEVELOPING_WITH_A_HOST.md`; stylesheet regenerate rule) | Stays |

`panel_framework/CUSTOMISING.md` (sections: Colours 8, Templates 60, Your own shell 94, Your own Tailwind build 151, Icons 169, Primitives 223, Reference page 293) is already an API/extension reference
and is pinned to the code by `PKG:tests/invariants/test_customising_guide.py`. The `docs/` file should either sit beside it (`docs/` vs `panel_framework/CUSTOMISING.md`: two homes for reference) or the
skills should point at both. Decide where the new `docs/` file goes relative to `CUSTOMISING.md`; the existing precedent keeps the extension guide inside the package directory (shipped in the wheel).
The README is not FLS-word-clean-checked by anything; grep of README, DEVELOPING_WITH_A_HOST.md, RELEASING.md, CHANGELOG.md and CUSTOMISING.md for `freedom`/`FLS` found no hit.
`PKG:README.md` has no "plugin" mention yet, and no manual-init text: the answer "the package README gives the manual steps the templates describe" is a new README section.

### RELEASING.md and CHANGELOG.md

`PKG:RELEASING.md` (21 lines): 9 numbered steps: clean `main` with passing tests; pick version (before 1.0: fix = patch, feature or breaking = minor, breaking follows the deprecation rule);
`version` in `pyproject.toml` then `uv lock`; `CHANGELOG.md` entry with flag block; update README install tag; rebuild CSS if template or `css/` changed; commit as `Release v<version>`;
`uv run python -m tests.check_release_tag v<version>`; tag, push `main` and the tag. A step "set `version` in `claude_plugins/panel-framework/.claude-plugin/plugin.json`" fits after step 3, and
`tests/check_release_tag.py` (40 lines; `release_mismatches(tag, pyproject_text, changelog_text)` is a pure function, tested by `PKG:tests/test_check_release_tag.py`) should compare
`plugin.json`'s version too (a third argument, a third mismatch message) so CI on the tag, and step 8, fail when the plugin version lags.

`PKG:CHANGELOG.md:3-8`: the deprecation rule ("A breaking change keeps the old name, path or setting working for one tag. While it works, it emits a `DeprecationWarning` subclass with `stacklevel=2`. The next tag
removes it.") and "Each entry opens with a flag block". The flag block is a ```` ```yaml ```` fence with exactly five keys in entries 0.5.1 / 0.5.0 / 0.4.0:
`requires_migrations`, `requires_template_review`, `changed_template_paths` (list), `requires_settings_change`, `requires_tailwind_rebuild`
(`PKG:CHANGELOG.md:12-18, 26-33, 50-60`). **There is no `changed_settings` key** (unlike FLS's `upgrade_notes.md` schema, `claude_plugins/fls-dev/commands/update_upgrade_notes.md:20-37`,
which has `requires_settings_change` + `changed_settings` and also `requires_package_upgrade`, `requires_npm_install`). So `update` for the package reads **five** flags, and a settings change is named in prose.
The 0.4.0 entry carries a free-prose "Upgrade:" paragraph (lines 87-89) `update` should surface, and 0.4.0 shows a flag block followed by prose then lists, with `Added/Changed/Fixed/Removed` headings as in 0.5.0
(35-46). Versions seen: 0.5.1 (2026-12-06), 0.5.0 (2026-12-05), 0.4.0 (2026-12-03), earlier entries not read.
Entries do not use `requires_package_upgrade`; `update` has to parse by regex, not YAML (a sdist-less install has no YAML library by default; `tomllib` is stdlib, `yaml` is not).

### Test conventions for the new invariant test (`tests/invariants/`)

Precedent files: `test_reason_mixin.py` (a loop over subclasses), `test_icon_names.py` (`Path(__file__).resolve().parents[2]`, `rglob("*.html")`, set equality `derived ^ REQUIRED == set()`),
`test_customising_guide.py` (reads `CUSTOMISING.md` and pins it to code), `test_import_guard.py` (`REPO_ROOT = Path(__file__).resolve().parent.parent`; one positive scan plus parametrised self-tests of the matcher;
it also asserts the scan found a file in each directory, so it cannot pass vacuously, lines 83-85). Plain `def test_...() -> None`, `from __future__ import annotations`, no classes, no fixtures, no DB unless a fixture needs it.
Note `tests/test_distribution.py:19` sets `pytestmark = pytest.mark.django_db` "because the session-wide stub-table fixture needs a test database": `PKG:tests/conftest.py:40` `_panel_test_tables` is `autouse=True, scope="session"`,
so even a pure file-scan test triggers it; a test under `tests/invariants/` that touches no DB works fine (the existing invariants do not mark `django_db`). The new test should follow `test_icon_names.py`'s shape and add a
"found at least one skill file" guard.
`tests/test_check_release_tag.py` exists: model for a second pure-function release check.

### Host-contract system checks (list, with what each means for the `host-contract` skill)

| ID | Function | Fires when | Needs DB |
|---|---|---|---|
| `panel_framework.E001`-`E008` | `check_panels` (`PKG:checks.py:210-460`) | a `Panel` subclass reachable from the project is misconfigured (details inside the function: table key pattern `^[a-z0-9_]+$`, reserved filter keys `q`, `sort`, `page`, `export`, template existence, ...) | no |
| `panel_framework.E009` | `check_panels`, `EDITABLE_LIST_PANEL_ERROR_ID` (`checks.py:33,460`) | an `EditableListPanel` subclass has no `refresh_events` etc. | no |
| `panel_framework.E010` / `W003` | `check_icon_names` (`checks.py:135-170`) | `c-panel-icon` cannot render / renders nothing for a name in `REQUIRED_ICON_NAMES` (28 names, `checks.py:49-80`) | no |
| `panel_framework.W001` | `check_task_backend` (95-124) | `TASKS["default"]["BACKEND"]` is Django's or `django_tasks`'s immediate or dummy backend and `DEBUG` is off | no |
| `panel_framework.W002` | `check_site_resolver` (173-207) | `SITE_ID` set, default resolver, several `Site` rows; only runs with `databases` set (under `migrate` or `check --database default`) | yes |
Registered in `PKG:panel_framework/apps.py:11-23` via `register(...)` with no tags. Not in the list because they do not exist: INSTALLED_APPS, Cotton loaders, `COTTON_SNAKE_CASED_NAMES`,
`sites` app presence (the README install requires `django.contrib.sites`). Test settings: `PKG:tests/standalone_settings.py:63` sets `COTTON_SNAKE_CASED_NAMES = False`.
`init_steps.md` can run `manage.py check` (and `check --database default` for W002) and report; it cannot report "loaders missing" because nothing checks it.

### Invariant tests (how they are written, for `testing-panels`)

`PKG:tests/invariants/`: `test_alpine_registration.py`, `test_bulk_run_scoping.py`, `test_cotton_names.py`, `test_customising_guide.py`, `test_icon_names.py`, `test_public_names.py`, `test_reason_mixin.py`,
`test_templates.py` (62 tests), `test_tokens.py`. The template tests are thin: each calls a function in `panel_framework.testing.template_rules`
(`PKG:panel_framework/testing/template_rules.py`: `hand_styled_control_links`, `hand_written_tables`, `anchors_without_classes`, `hand_written_touch_heights`, `buttons_setting_their_own_size`,
`inline_forms_outside_a_form_panel`, `expand_chevrons_that_do_not_turn`, `dialogs_missing_a_part`, `dialogs_with_a_footer_inside_the_body`, `dialogs_padding_their_own_body`, `dialog_footer_problems`,
`forbidden_in_dialogs`, `loading_texts_ending_in_three_dots`, `dialogs_disabling_more_than_their_submit_buttons`, `requesting_elements_inside_a_find_form`, `dialogs_declaring_the_wide_size`,
`python_files_setting_the_modal_trigger_by_hand`, ...) with the root directory and the exempt lists as arguments, and the host calls the same functions on its own tree. Constants such as `CONTROL_TAG`
and `TRIGGER_TEMPLATE_BY_HAND` are regexes. FLS's own files (`freedom_ls/base/tests/invariants/test_panel_template_rules.py`, `freedom_ls/educator_interface/tests/invariants/test_panel_template_rules.py`)
are the host-side example. **`panel_framework.testing.*` is the host-facing test API the `testing-panels` skill must describe; today it is mentioned only in the SKILL and in `CHANGELOG.md` 0.4.0** (README mentions `action_rules` once, line 191).

### Test scaffolding the `testing-panels` skill documents (idea: "The package's own `tests/` is the source")

`PKG:tests/`: `stub_models.py`, `stub_panels.py` (docstring at lines 4-12: "depending on any consumer app ... a module-level import of `stub_models` there would register the model at an ..." the double-import hazard),
`helpers.py`, `view_helpers.py`, `cotton_helpers.py`, `conftest.py` (`_panel_test_tables` autouse session fixture, line 40: `django_db_setup`, `django_db_blocker`, `app_models[...] = StubModel` registry entries (51-59), creates only missing tables (62-79), cleans generic-FK content types (87-98), pops registry entries on teardown (105-113)), `standalone_settings.py`, `standalone_fixtures.py`,
`urls.py` (`app_name = "panel_framework_test"`; `_framework_view` calls `panel_framework_view(config=STUB_CONFIG, ...)`; catch-all `_stub_view`), `root_urls.py` (`test-panel/` and `admin/`), Playwright under `tests/playwright/` (conftest, helpers, assertions, `test_component_reference_flow.py` runs against the reference page).
The "double-import hazard" is described in the idea as "the URL resolver loads `stub_panels.py` under another module path, so `apps.get_model` runs at call time"; `stub_panels.py:1-16` is where it is explained. This is source material the skill can mirror.

## 6. FLS launcher, settings and config patterns, upgrade notes

- `claude.sh` (FLS, 22 lines): `PLUGINS_ROOT="."`, `SCRIPT_DIR`, `CONTROL_PLANE_PLUGINS=...`, then `CLAUDE_PLUGINS_LOADED=1 claude` with `--plugin-dir` per plugin: `writing` (out-of-tree variable),
  `django-stack`, `fls-dev`, `sdd`, `turn-progress`, `productivity`, `extracted-packages`, `plugin-base` (lines 13-21), then `"$@"`. The `SessionStart` hook in `.claude/settings.json:237-246` hard-stops
  when `CLAUDE_PLUGINS_LOADED` is unset: the `--plugin-dir` route is the established way, and the new line goes before `"$@"`. The header comment says "Each plugin's init adds its own `--plugin-dir` line above `"$@"`".
- `.claude/settings.json:177-178` already allows `Skill(plugin-base:*)` and `python3 claude_plugins/plugin-base/scripts/init_plugin.py:*`. `Skill(panel-framework:*)` is not there; it arrives only if the plugin's `templates/settings.json` carries it.
  `enabledPlugins` (198-205) has `ds`, `fls-dev`, `sdd`, `productivity`, `xpkg`, `plugin-base`; **no `turn-progress`** although `claude.sh:18` loads it, so `enabledPlugins` is not strictly kept in step with `--plugin-dir`.
  `FC:.claude/settings.json` has only `ds`, `fls-dev`, `sdd` (56-60) and allows `Skill(ds:*)`, `Skill(fls-dev:*)`, `Skill(sdd:*)` (17-19).
- Config pattern: `.claude/<plugin>/config.md` with `## ` sections and `- key: value` bullets: `.claude/fls-dev/config.md` (`## Concrete Projects`: the First-Class path on line 5; `## Plugins`: `sdd directory`, `ds directory`, `xpkg directory`
  as paths from the project root), `.claude/xpkg/config.md` (per-package `###` blocks), `.claude/sdd/config.md` (hook keys, `## Rule Files`, `## Vocabulary Sources`), `.claude/ds/config.md`.
  `fls-dev:init` fills **another plugin's** hook keys (`fls-dev/resources/init_steps.md:20-80`: Design/Plan Review/Review/Documentation/QA hooks and `## Testing Skills` in `.claude/sdd/config.md`). The idea's config keys "related host skills by name"
  is the same mechanism in reverse: a `fls-dev:init` extra step can fill `.claude/panel-framework/config.md` keys, once `/panel-framework:init` has created it. Ordering: `/panel-framework:init`, then `/fls-dev:init` again, as `fls-dev` already
  tells the user for `sdd` (`init_steps.md:22-24`).
- `.claude/fls-dev/config.md:5` lists `/home/sheena/workspace/first_class/First-Class-LMS.git/main` under `## Concrete Projects`; `fls-dev:update_concrete_projects` and `concrete:update_fls` (43 mentions of "concrete" in the former) drive FLS-to-First-Class integration. The idea puts a second plugin source out of scope there.
- `fls-dev:update_upgrade_notes` (`claude_plugins/fls-dev/commands/update_upgrade_notes.md`): writes `<spec-dir>/upgrade_notes.md` (YAML frontmatter + `# Upgrade notes`, `## Breaking changes`, `## Manual steps`) as an `sdd:document` hook ("Upgrade notes: fls-dev:update_upgrade_notes"). Flags: `requires_migrations`, `requires_template_review` +
  `changed_template_paths`, `requires_settings_change` + `changed_settings`, `requires_package_upgrade` + `changed_packages`, `requires_npm_install` + `changed_npm_packages`, `requires_tailwind_rebuild`. **Upgrade notes live in each spec directory**, which moves to
  `spec_dd/3. done/<date>_<spec>/upgrade_notes.md` at close (example: `spec_dd/3. done/2026-12-06_10:06_extract_panels_framework-5-package-and-install/upgrade_notes.md`, read lines 1-60). Step 4 of that command says "A path under `spec_dd/2. in progress/` is invalidated by the spec's own move to `spec_dd/3. done/`, so cite one that survives closure". This spec's notes therefore belong in
  `<spec-dir>/upgrade_notes.md`, not a separate file. Its flags for this change: `requires_migrations: false`, `requires_template_review: false`, `requires_settings_change: false` (new project-side settings: none; `.claude/settings.json` and `claude.sh` edits are manual steps, not Django settings), `requires_package_upgrade: false` (if the plugin ships under an existing tag) or `true` if the package is re-pinned, `requires_tailwind_rebuild: false`. The First-Class route is prose under "Manual steps". The 0.5.0-spec-5 notes show the existing prose register.
- `fls-dev` README conventions: lists skills/commands/resources "counted from disk" (README:25-92); adding or removing skills in `fls-dev` needs README count edits. The shrunk `panel-framework` skill keeps its name, so the count stays.

## 7. First-Class (`FC:`)

- `FC:claude.sh`: 19 lines, header "Generated by the django-stack (ds) plugin init". `PLUGINS_ROOT="submodules/Freedom-LS"`, `--plugin-dir` for `django-stack`, `fls-dev`, `sdd` only. No `plugin-base`, no `xpkg`, no `turn-progress`, no `productivity`.
- `FC:.claude/settings.json` (73 lines): allow list includes `Skill(ds:*)`, `Skill(fls-dev:*)`, `Skill(sdd:*)` and script entries with globs (`Bash(.claude/fls-dev/scripts/*.sh:*)`, which `fls-dev`'s own template says Claude Code does not expand inside a `:*` rule, `.claude/settings.json:4` comment in FLS);
  `deny` has `Write(submodules/**)`, `Edit(submodules/**)`: **First-Class refuses edits to the FLS submodule**, so any plugin that lives in the submodule can never be edited from there, and the generic plugin would be loaded from a different checkout. `enabledPlugins` has `ds`, `fls-dev`, `sdd`. SessionStart hook identical to FLS's.
- `FC:.claude/` has `ds/config.md`, `fls-dev/config.md`, `fls-dev/config.local.md`, `sdd/config.md`, `sdd/config.local.md`. No `plugin-base`-managed config; `FC:.claude/fls-dev/config.md` is the old format (`## Dev Credentials`, `## Project Settings`, `## QA Dev Data`) with no `## Plugins` section: it predates `plugin-base`. `FC:.claude/ds/config.md:25-30` "Rebuild script: .claude/fls-dev/scripts/rebuild_after_rebase.sh".
- Tests: `FC:pyproject.toml:106-165`: `DJANGO_SETTINGS_MODULE = "config.settings_dev"`, `testpaths = ["tests", "apps", "submodules/Freedom-LS/freedom_ls"]`, `python_files = ["tests.py", "test_*.py", "*_tests.py"]`, `addopts` with `--strict-markers -m 'not playwright and not fls_internal and not ci_only and not weasyprint and not dev_tooling'`
  plus four `--deselect` entries. Markers (158-165): `playwright`, `ci_only`, `fls_internal`, `weasyprint`, `dev_tooling`, **`needs_fls_host`** ("needs FLS's real templates, icon set or URLconf; deselected when the panel framework's unit tests run on their own": a leftover from the in-tree panel framework). First-Class's own tests (grep of `{tests,apps}/**/test*.py`): `tests/test_fls_conformance.py`, `test_header_bar.py`, `test_footer_bar.py`, `test_workflow_heredocs.py`, `apps/admin_dashboard/tests/*` (`test_views.py`, `test_admin.py`, `test_dashboard.py`, ...), `apps/lead_forms/tests/*`, `apps/landing_pages/tests/*`, `apps/qa_helpers/tests/*`, `apps/project_setup/tests/*`.
  **No test file in First-Class mentions `panel`** (no `*panel*.py` file; grep for `panel_framework|django-panel-framework` over `config/**`, tests and docs found only `config/settings_base.py:136` and `config/urls.py:105`). Its "panel-related" tests today are the FLS panel tests that run through `testpaths` (`submodules/Freedom-LS/freedom_ls`), which still use the **in-tree** `freedom_ls.panel_framework`.
- Selection options for "panel-related tests", given the answer ("the test command read from the consumer's `.claude/panel-framework/config.md`; each host decides"): in FLS, no panel marker exists (`pyproject.toml` grep: only the dependency line matches `panel`); candidates are path patterns (the FLS invariant files `freedom_ls/base/tests/invariants/test_panel_*.py`, `freedom_ls/educator_interface/tests/`, `accounts/tests/test_allauth_pages.py`, ...) or `-k panel`;
  FLS's own test runner is `.claude/ds/scripts/select_tests.sh` / `run_tests.sh` (allow-listed `.claude/settings.json:73-75`) and `fls-dev/scripts/ds_runner.py`, `[tool.test_tiers]`. For First-Class the command would run `uv run pytest <paths>` from the First-Class root; the consumer's venv must have the package editable-linked (README `DEVELOPING_WITH_A_HOST.md:36-53`: `uv pip install --no-deps -e <path>` after every `uv sync`, `UV_NO_SYNC=1`), which First-Class cannot do until it depends on `django-panel-framework`.
  The consumer-suite script relies on the editable install (idea), so it should check the link first (`uv run --no-sync python -c "import panel_framework; print(panel_framework.__file__)"`, `DEVELOPING_WITH_A_HOST.md:78-85`) and refuse a consumer on the locked copy.
- Which consumers exist for the list file today: FLS `main` worktree (`/home/sheena/workspace/lms/freedom-ls-worktrees/main`) and any FLS feature worktree; First-Class only after its submodule moves.
- First-Class's install route for the plugin, as the idea says to document: (a) add `plugin-base` to its `claude.sh`/`enabledPlugins` first (not in its submodule at all), then `/panel-framework:init`; or (b) the marketplace route: `extraKnownMarketplaces` `github` source pinned by `ref` plus `enabledPlugins` (idea). Route (b) needs no plugin-base, but then `/panel-framework:init` is unavailable (it calls `/plugin-base:init`), and the README manual steps (answers.md Q1) apply. Note `FC:.claude/settings.json` denies writes under `submodules/**` but not to a marketplace cache.

## 8. Conflicts with other specs and in-progress work

- `spec_dd/2. in progress/` holds: `new-plugin-user-docs`, `sacaa-compliance-assessment-controls-1-score-moderation`, `-5-test-disturbance`, `-6-minimum-learning-time`, `-7-course-restart`, and this spec. None edits `fls-dev:panel-framework`, `alpine-js`, `educator-interface` or `claude.sh`:
  a grep of those specs for `panel-framework`, `claude_plugins/fls-dev`, `plugin-base`, `claude.sh`, `alpine-js` finds `new-plugin-user-docs` research notes about `claude.sh` (describing the superseded `launcher_editing.md` approach, `research_plugin_and_concrete.md:19-30`) and `sacaa-...` ideas citing `fls-dev:notifications`. **`new-plugin-user-docs` will add another generic plugin and its `--plugin-dir` line to `claude.sh`**, the same file this spec edits: a textual merge conflict on `claude.sh:13-22` is likely if both land in one window, easy to resolve. It also plans a `tests/test_<plugin>_portability.py` modelled on `tests/test_sdd_portability.py` (research line 49): the same shape as this spec's FLS-word test, but in the FLS repo; this spec's lives in the package repo.
  The sacaa specs touch educator-interface code and pages but not the skills split here; a later sacaa implementation that adds a panel-framework rule would need to put it in whichever side it belongs to (note for `/sdd:capture-feedback`).
- `spec_dd/1. next/roadmap.md` (read lines 177-198): `extract_panels_framework-6-claude-plugin` is the last (sixth) spec and the only one listed under "In progress" of the effort. Lines 28-29, 73, 281-283 list three ready/unprioritised follow-ups in "Panel framework":
  `panel-framework-close-and-toast-response` (closes the dialog and shows a toast without a swap: touches `EditAction.success_message` territory, README 166-171, and the SKILL's "toast" paragraph 620-623),
  `panel-framework-dialogs-without-javascript` (touches the SKILL's 452-454 "a confirmation is a modal ... without JavaScript"), and `panel-framework-shell-adoption` (FLS's educator, account and learner layouts extend the package's shell: touches SKILL 119-124 and 493-497 and the FLS shell wording that stays). They are ordered after this spec in practice: each will edit the package skills, so this spec's split decides where their doc changes land. They do not conflict in time (all "ready", none started).
- `extract-semantic-icons-app-4-claude-plugin` (`spec_dd/1. next/extract-semantic-icons-app-4-claude-plugin/idea.md`) is **blocked by this spec** (`roadmap.md:453`), and says "Layout, marketplace entry and install route follow whatever `extract_panels_framework-6-claude-plugin` settled" (idea lines 17-18, 63-69, 85-87) and "Follows the panel plugin spec ... version handling, the generic-content check, the pointer pattern in `fls-dev`". It also states the semantic-icons repo is at `/home/sheena/workspace/lms/django_apps/semantic_icons` (not under `software_factory`), whose pin/path convention differs from this package's. Its idea assumes **one skill and no commands**, "The panel plugin's init and update commands are not repeated here unless ... settled that every package plugin carries them". Its decisions inherit: (1) whether `init` is in every package plugin (config file for generic plugin?), (2) the FLS-word check shape: test in `tests/invariants/` (this spec's answer), (3) where the dev doc lives (`docs/<name>.md` default; this spec's answer: `docs/` file API reference, README links).
  It also lists `fls-dev:icon-usage` (`SKILL.md`, `resources/configuring-icons.md`, `resources/custom-icon-backend.md`) as its split target: the panel plugin's config key "related host skills by name ... including its icon skill" is the hand-off, so this spec's config must name the icon skill by key, not by `fls-dev:icon-usage`.
- Concurrency: `CLAUDE.md` says several processes work in one worktree; this spec edits `claude_plugins/fls-dev/skills/*` and `claude.sh` in the FLS worktree, and plugin files in a **paired package worktree** (`<Repo>/extract_panels_framework-6-claude-plugin`), per `CLAUDE.md` "Extracted packages". There is no package worktree at that path yet to check (not inspected; `git worktree list` not run: no Bash in this run). The first step of the work is `/xpkg:start_package django-panel-framework`.
- **Loading the plugin while it is in progress**: `claude.sh` can only load one copy. During the spec the plugin dir to load is the paired worktree's (live edits); after release it is `main`'s. The `--plugin-dir` line therefore either is machine-edited at release or goes through a variable. This is the same problem the `rebuild_after_rebase.sh` link step solves for Python (`fls-dev/scripts/rebuild_after_rebase.sh` "links paired package worktrees again"); a parallel link for the plugin dir is not in the idea.
- **Permissions**: `FLS/.claude/settings.json` has no `Bash(...)` allow for the new script in the package repo; a consumer-suite script run from FLS or the package repo needs one in whichever project runs it, or runs from the package checkout's own session (no `.claude/` there at all: PKG has no `.claude/settings.json`). `finish_packages` and `start_package` scripts are allow-listed by exact name (`.claude/settings.json:125-127`).

## 9. Candidate reuse and decisions this research hands to the spec

Reuse:
1. `plugin-base:init` + `plugin-writing` for init, config and settings merge (nothing to build).
2. `tests/test_sdd_portability.py` shape for the FLS-word check; `PKG:tests/invariants/test_icon_names.py` / `test_import_guard.py` for the package-repo form.
3. `PKG:tests/check_release_tag.py` and `PKG:tests/test_check_release_tag.py` for the `plugin.json` version check; `RELEASING.md` step 3 for the bump.
4. `PKG:tests/invariants/test_customising_guide.py` as precedent for pinning a `docs/` file to code lists.
5. `fls-dev/templates/config.md` shape and `fls-dev/resources/init_steps.md` ("a blank key takes the value below") for a `fls-dev:init` step that fills `.claude/panel-framework/config.md`.
6. `extracted-packages/scripts/packages.py` and `fls-dev/scripts/config_value.sh` as reference parsers for `- key: value` config (the package-repo script needs its own copy).
7. The reference page (`PKG:panel_framework/reference.py`, `reference/_examples.html`) as the single example source; `PKG:tests/playwright/test_component_reference_flow.py` as the Playwright model for `testing-panels`.

Decisions to settle (no answer yet in `answers.md`):
- **D1.** Which of the alpine-js `panel_framework` rows go (two named, eleven package-owned).
- **D2.** Where the visual checklist lives (resource in the package plugin vs stays in `fls-dev`), and how `## Rule Files` at `.claude/sdd/config.md:94` reaches it. Include what `capture-feedback` does when a rule belongs in the package.
- **D3.** Whether a `docs/` file sits beside `panel_framework/CUSTOMISING.md` or replaces its place in the README map, and whether sdist `include` grows (`pyproject.toml:39-40`).
- **D4.** The source `update` reads the changelog from (finding 0.4).
- **D5.** How the `claude.sh` line learns the plugin directory (variable vs absolute path vs xpkg `Repo`), and which package worktree it names while a spec is open (section 8).
- **D6.** Which "host-contract checks" the plugin can mirror when only W001-W003 and E001-E010 exist (finding 0.2); whether to add the missing install checks, which the idea's "Out of scope: Changing framework code" forbids.
- **D7.** First-Class sequencing: its submodule predates `plugin-base`, `xpkg` and `django-panel-framework` (finding 0.3). The upgrade notes' First-Class section can only describe the route; it cannot be exercised until FLS is pulled into First-Class.
- **D8.** Per-key config list with the "key stays only if a skill or command fails without it" test: from the code, the candidates that pass are: test command (consumer-suite script and `update`), host test skill name (testing-panels), section modules (not found needed anywhere in `PKG`; `PanelFrameworkConfig` has only `declared_settings` such as `PANEL_FRAMEWORK_SITE_RESOLVER`: check whether "section modules" is real before keeping it), page-shell component/base template (`PKG:CUSTOMISING.md` "Your own shell"), related host skills (icon skill, file-storage skill). Nothing in the code reads `.claude/panel-framework/config.md` yet.

status: ok · reason: complete; web not used (all findings from disk)
