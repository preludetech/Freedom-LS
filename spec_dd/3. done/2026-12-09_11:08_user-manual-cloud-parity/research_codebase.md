# Research: codebase (user-manual-cloud-parity)

Paths are relative to the project root unless absolute. FC = First Class repo,
`/home/sheena/workspace/first_class/First-Class-LMS.git/main`. I had no shell, so no `git log` was
run; FC history claims below come from files, not commits.

## 1. Plugin files the three keys touch

All under `claude_plugins/user-docs/`.

| File | What lives there today | Change |
| --- | --- | --- |
| `resources/config_keys.md` | One `- **<Key>**:` bullet per key, under sections Manual, Audiences, Browser and server, Images, Project guides, Commits and ideas, Diagrams, Upstream. Placeholders `<PORT>`, `<PROJECT_ROOT>`, `<KB>`, `<DIR>` are explained inside the bullets. Closing text of `Upstream` says "All five stay blank..." | Add three bullets. `After seed` must name `<PERSONA_MAP>` and `<FLOW_ID>`. |
| `resources/flow_map.md` | Flow shape (Personas line is `<persona> \| <audience> \| <email> \| <password> \| <display name>`) and the "Layering on an upstream flow map" section (Inherit, Override, Replace, Omit, Project flow; Order; Source; Audiences). Ends "Without `Upstream flow map`, the effective flow map is the project's flow map." | Add a "Persona map" layer: applied to the effective flow map after layering. Map applies to inherited and project flows alike. |
| `templates/config.md` | Blank key lines in the 8 sections; only `Flow map: .claude/user-docs/flows.md` carries a value | Add 3 blank key lines. Section placement is constrained by tests (see section 7). |
| `README.md` | Lines 16, 25, 40, 57-73 describe init, the config keys and upstream layering | Mention the keys. |
| `commands/render_manual.md` | Step 3 item 1 starts one server "by Step 2 of `document_flow.md`, leaving out its seed item"; item 2.1 runs the flow's `Seed` unless `none`; item 2.2 follows `document_flow.md` in hook mode with `render`. Step 1 builds the effective flow map and prints a table. | Baseline seed once at the start of Step 3 (after the server starts, before the first flow). After seed after 2.1 for every flow, seed or not. Persona map applied in Step 1 so the printed table shows the mapped personas. |
| `commands/document_flow.md` | Step 1.1 finds the flow in the effective flow map. Step 1.4 spawns the `Data helper`. Step 2 item 3 (standalone) runs the flow's seed. Step 3 logs in "as the persona". | Baseline seed at the start of Step 2 (standalone) because the idea says every run; after seed after item 3. In hook mode the caller (`render_manual`, `update_user_manual`) owns seeding. |
| `commands/update_user_manual.md` | Step 4: start the server, per selected flow run seed then `document_flow.md` in hook mode, stop. It also builds the effective flow map in Step 1.3. | Not named in the idea, but it runs flow seeds the same way as `render_manual`. If it keeps the old behaviour, a project with an After seed gets mapped personas on `render_manual` and unmapped ones on `update_user_manual`. Decide in the spec. |
| `commands/init.md`, `resources/init_steps.md` | Init copies `templates/` and lists blank keys (see test `test_init_steps_create_the_flow_map_and_list_blank_keys`) | Check whether init needs a mention; `fls-dev/resources/init_steps.md` names every template key (see section 7). |

### Every place a persona's email, password or display name is read

Only prose; the plugin has no code that parses the flow map. The consumers are the model following
the markdown:

- `resources/flow_map.md` line 13 (shape), lines 27-29 (Personas bullet, including the
  `none`/`none` rule for personas that never sign in), line 72-73 (audience rule).
- `commands/document_flow.md`:
  - Step 3 intro: "log in as the persona" (the email and password are the login).
  - Step 3: "An actor whose persona has `none` for email and password works outside the browser, and
    gets a settings page". The persona map must leave `none`/`none` untouched.
  - Step 3: "To switch actors, sign out through the UI, then sign in as the next persona".
  - Step 1.2: a flow written from a description needs Personas with audience folders.
  - Step 5 writes pages by `resources/page_standard.md`; the display name appears in page text and
    screenshots (the page standard line 138 covers settings pages).
- `commands/render_manual.md` Step 1: the table lists each actor's page, not email.
- `resources/page_standard.md` mentions personas only at line 138.
- Prose in `resources/config_keys.md` mentions no persona.
- `scripts/check_manual.py` never reads personas, the flow map or config keys except
  `Image size limit (KB)` (`config_limit_line`, `image_size_limit_kb`; it reads
  `.claude/user-docs/config.local.md` then `config.md`, lines starting `- Image size limit (KB):`).

## 2. How the effective flow map works today

`resources/flow_map.md` "Layering on an upstream flow map":

- Applies only when `Upstream flow map` is set. Effective map = upstream map with the project's
  `##` sections applied. Forms: Inherit (no section), Override (same id, fields given replace
  upstream; list fields `Personas`, `Actors`, `Uses`, `Concepts` replace the whole list), Replace
  (`- Replaces: <id>`), Omit (`- Omit: <reason>`), Project flow (new id).
- Order: upstream order, replacements in the target's place, then project flows.
- Source per effective flow: `upstream`, `override`, `replaces`, `project`. `upstream` and
  `override` are "inherited flows"; `document_flow.md` "An inherited flow" uses the upstream page
  as a draft and `upstream_flow` front matter.
- Every command builds it the same way: `render_manual` Step 1, `document_flow` Step 1.1,
  `update_user_manual` Step 1.3 all say "built by the `Layering on an upstream flow map` section".
  So the persona map belongs as one more sentence there, plus a statement of the order: layering
  first, then the persona map over each flow's `Personas` line (match on the upstream persona
  email; replace email, password and display name; audience, persona name and `none` personas
  unchanged).
- Open point for the spec: persona-map rows key on "upstream persona email" but a flow's persona
  can be a project override with a different email. The map should apply to whatever email the
  effective flow has.

FLS's own map (`.claude/user-docs/flows.md`): 24 flows, no upstream layering, config
`Upstream *` keys all blank. Flow ids: navigate-to-educator-interface, open-the-admin-panel,
open-a-course, open-a-cohort-report, continue-a-course, view-course-content, message-a-learner,
configure-messaging, read-a-learners-conversations, shuffle-a-quiz, draw-quiz-questions,
quiz-declaration, quiz-time-limit, quiz-attempt-limits, open-a-quiz-attempt, inactivity-auto-exit,
quiz-disturbance, review-a-quiz-attempt, give-a-staff-role, question-bank-access,
moderate-a-quiz-mark, give-extra-attempts, force-delete-a-user, retire-content.

Persona rows in FLS's map use these emails (all `qa_create_*` seeded): `edu@qa.test` (Eve
Educator, from `qa_create_direct_messaging_scenario`), `demodev@email.com` (DemoDev Admin, Seed
`none`), `demodev_s1@email.com` (DemoDev Learner One, `qa_create_course_player_learner`),
`qa.nonholder@qa.test` / `testpass123` (QA Non-holder, `qa_create_question_access_scenario`),
plus per-flow ones. Persona map rows therefore name upstream emails like these.

Seeds used by FLS flows (one command each): `qa_create_direct_messaging_scenario`,
`qa_create_course_player_learner`, `qa_create_question_access_scenario`,
`qa_create_quiz_declaration_scenario [--extra-course-slug ...]`, `qa_create_attempt_review_scenario`,
`qa_create_disturbance_quizzes`, `qa_create_mark_moderation_scenario`,
`qa_create_extra_attempts_scenario`, `qa_create_force_delete_users`,
`qa_create_retire_walkthrough_scenario`; `open-the-admin-panel` has Seed `none`.

FLS config (`.claude/user-docs/config.md`): `Flow map: .claude/user-docs/flows.md`; Data helper
`sdd:qa-data-helper | claude_plugins/fls-dev/resources/qa_data_helper.md`; `Role table audiences:
educator`; `Dev server start: uv run --directory <PROJECT_ROOT> python manage.py runserver <PORT>`;
`Screenshot prep` hides `#djDebug` and `#debug-branch-badge`; all `Upstream *` keys blank. The idea
says FLS sets none of the three new keys, so FLS config gains only three blank lines.
`tests/test_user_docs_fls_wiring.py::test_config_holds_every_template_key` requires the FLS config
to hold every template key, so those blank lines are mandatory.

## 3. FC's config and how its last render ran

- `.claude/user-docs/config.md` (FC): same as FLS plus `Upstream name: Freedom-LS`, `Upstream path:
  submodules/Freedom-LS`, `Bug classification`, `Upstream flow map:
  submodules/Freedom-LS/.claude/user-docs/flows.md`, `Upstream manual:
  submodules/Freedom-LS/docs/user_manual`. Its `Screenshot prep` collapses the debug toolbar
  ("click #djHideToolBarButton") rather than hiding `#djDebug` (matches FC idea "Dev chrome").
  `Permission sources guide`, `Role table audiences`, `Diagram` guide paths differ in places; FC
  has no `Permission sources guide` or `Role table audiences` lines at all (stale vs the template).
- `.claude/user-docs/flows.md` (FC): header comment only, zero flows. So FC inherits all 24 FLS
  flows unchanged, including their `Seed` lines, which still say `qa_create_*` with no site
  argument. This is the setup the new keys must serve.
- FC `config/settings_dev.py:22`: `FORCE_SITE_NAME = "First Class"`.
- FC `apps/project_setup/management/commands/make_dev_site.py`: renames the Site at domain
  `127.0.0.1:8000` to `FORCE_SITE_NAME` ("renamed from 'DemoDev'"), so a dev DB there has no
  Site named `DemoDev`.
- How the last render got past the `DemoDev` default: the files show the flow Seed commands were
  never changed (FC `flows.md` is empty), so the seeds ran with their default and would have
  raised `Site 'DemoDev' not found`. What the FC files show is the workaround, not a code fix:
  `.claude/agent-memory/fls-dev-qa-data-helper/bootstrap_and_gotchas.md` says each command needs
  the site passed explicitly as `"First Class"` (positional for `qa_create_course_player_learner`,
  `qa_create_course_visibility`, `qa_create_form_question_types`, `qa_create_rich_dashboard_learner`,
  `qa_create_course_access_types`, `qa_create_application_docs_scenario`; `--site-name` for
  `qa_create_password_reset_learner`), and that `create_demo_data` creates five sites
  (Demo, DemoDev, Bloom, Prelude, Wrend), where DemoDev's domain `127.0.0.1:8000` collides with
  First Class's. FC's `spec_dd/fls_integration/*/frontend_qa.md` files all say "the dev site is
  First Class, not DemoDev; use `--site-name "First Class"`". The `Data helper` agent
  (`sdd:qa-data-helper`, step 1.4 of `document_flow.md`) is the likely mover; the render's
  `render_manual` step 3.2.1 runs the literal Seed line. I cannot confirm from files alone which
  path the last render took. The FC manual still shows `DemoDev` and `demodev_s1` in captured
  text (`docs/user_manual/admin/choose-who-learners-can-message.md:155` "Messaging config for
  DemoDev"; `force-delete-a-user.md:206`, `:238`, `:244` "DemoDev"), which means those renders
  ran against a DB that held a `DemoDev` Site (or an FLS-seeded default organisation still named
  `DemoDev`: FC's qa report states "DemoDev is still the name of First Class's default
  organisation after the site rename"). Treat this as unresolved and check with `git log
  docs/user_manual` in FC before settling.
- FC's own idea for this work: `spec_dd/1. next/user-manual-cloud-parity/idea.md` (FC). It names
  its baseline command, after-seed command, persona map and the "Your Brand" data folder.

## 4. FLS `qa_create_*` seeds and `FORCE_SITE_NAME`

Defaults are hard-coded in click declarations, about 100 commands under
`freedom_ls/qa_helpers/management/commands/`. Three declaration shapes occur:

- positional: `@click.argument("site_name", default="DemoDev")` (e.g.
  `qa_create_course_player_learner.py:189`, `qa_create_quiz_declaration_scenario.py:165`,
  `qa_create_organisations.py:67`, `qa_create_report_brand_organisations.py:104`).
- option: `@click.option("--site-name", default="DemoDev", ...)` (e.g.
  `qa_create_direct_messaging_scenario.py:525`, `qa_create_question_access_scenario.py:424`).
- also `qa_create_organisation_scenarios`, `qa_create_password_reset_learner`,
  `qa_create_application_review_accounts`, etc. The file count with `DemoDev`/`FORCE_SITE_NAME`
  matches is about 100 `management/commands/*.py` files plus about 20 tests under
  `freedom_ls/qa_helpers/tests/management/commands/`.
- Lookup is `Site.objects.get(name=site_name)` with a `Site.DoesNotExist` -> `ClickException`
  ("Site '...' not found. Available: ...").
- Docs say `DemoDev` in docstrings and help text in many files.

`FORCE_SITE_NAME` facts:

- Setting declared in `freedom_ls/site_aware_models/config.py` (`FORCE_SITE_NAME: str | None`,
  `Setting(default=None)`), read as `config.FORCE_SITE_NAME`
  (`from freedom_ls.site_aware_models.config import config`).
- `freedom_ls/site_aware_models/models.py:51-77` (`get_cached_site`): when set, looks up
  `Site.objects.get(name=...)`; raises with "FORCE_SITE_NAME=... does not match any Site".
- FLS dev: `config/settings_dev.py:158` `FORCE_SITE_NAME = os.environ.get("FORCE_SITE_NAME",
  "DemoDev")`. So FLS dev already resolves the default from FORCE_SITE_NAME with a DemoDev
  fallback. FC's `config/settings_dev.py` pins `"First Class"` (own file). The tests blank it:
  `freedom_ls/conftest.py:52-65` and `tests/conftest.py:8-9` force `FORCE_SITE_NAME = None`.
- Inside a management command, `get_cached_site` is not used by the seeds (they `Site.objects.get`
  directly), so no seed reads `FORCE_SITE_NAME` today. Only `qa_create_organisation_scenarios`
  (docstring line 11, 104) and `qa_create_superuser_without_organisations` mention it.
- Implementation options for the spec: (a) a shared helper in `freedom_ls/qa_helpers/` returning
  `config.FORCE_SITE_NAME or "DemoDev"` used as the click `default=`; (b) leave the seeds alone and
  let the baseline/After seed commands (project-owned) pass the site explicitly in the flow's
  `Seed` line. Option (a) touches about 100 files and the click `default` is evaluated at import
  time, so a callable default (`default=lambda: ...`) is needed for environment/settings override.
  Tests under `freedom_ls/qa_helpers/tests/` rely on the explicit `DemoDev` default
  (`conftest` forces `FORCE_SITE_NAME = None`, so a fallback of `"DemoDev"` keeps them green).
  This is the only reasonable shape; changing the default to no-fallback would break them.
- `docs`: a FLS skill/doc lists the commands' defaults in the `.claude/agent-memory/sdd-qa-data-helper/`
  notes (not source of truth).

## 5. "Your Brand" partner Organisation

### Model

`freedom_ls/organisations/models.py` `Organisation(SiteAwareModel, TimestampedModel)`:
`logo` (`organisation_logo_upload_to`), `logo_on_dark` (`...-on-dark`), `profile_logo`
(`...-profile`), `bio` (CharField, line 108). Upload paths from `_logo_upload_path`, storage from
`get_organisation_logo_storage`. `LOGO_FIELD_NAMES = ("logo", "logo_on_dark", "profile_logo")`.
`save()` sweeps superseded logo objects. Validators: `validate_organisation_logo_extension`,
`validate_organisation_logo` (`freedom_ls/organisations/validators.py`: `MAX_BYTES`,
`LOGO_MIME_TYPES`). Check that `.jpeg` passes the extension validator; the existing fixtures are
png and webp only. `FieldFile.save()` skips model validators (existing seeds rely on that), so
the validators only matter for admin or form upload.

Helpers: `freedom_ls/organisations/utils.py` `ensure_organisation(site, name, slug_base=None) ->
(Organisation, bool)` (get-or-create by name, or by slug when `slug_base` given),
`get_default_organisation(site)`, `organisation_of(target)`.

### Existing seed pattern to copy

- `freedom_ls/qa_helpers/management/commands/qa_create_organisations.py`: six orgs including one
  with logo, one with profile logo and bio (`WITH_PROFILE_LOGO_NAME = "Skyline Aviation"`,
  `PROFILE_LOGO_PATH`), one wide. Pattern: `ensure_organisation`, then
  `if not org.logo: with PATH.open("rb") as fh: org.logo.save(PATH.name, File(fh), save=True)`,
  `bio` set only when empty. Idempotent, never replaces a logo already set.
- `qa_create_report_brand_organisations.py`: `QA Dual Logo` has `logo` and `logo_on_dark` from
  `LOGO_LIGHT_PATH`/`LOGO_DARK_PATH` (imports from `qa_create_organisations`).
- `qa_create_dev_org_baseline.py`, `qa_create_organisation_scenarios.py`, `qa_create_single_org_educator.py`,
  `qa_register_org_course.py`, `qa_create_org_course_scope_scenario.py` also create orgs (not read
  in detail).

### Where static seed assets can live

- Existing directory: `freedom_ls/qa_helpers/fixtures/` (`RT-logo.webp`, `fc-light-bg.png`,
  `fc-dark-bg.png`, `dronex-logo.png`), referenced as
  `Path(__file__).resolve().parent.parent.parent / "fixtures"` (`qa_create_organisations.py:40`).
  That is the stable location for the two jpegs (`Logo on light.jpeg`, `Logo on dark.jpeg` in the
  spec dir): `freedom_ls/qa_helpers/fixtures/your-brand-light.jpeg` and `...-on-dark.jpeg`.
- Packaging: `pyproject.toml` `[tool.setuptools.packages.find] include = ["freedom_ls*"]` (line
  86) and a comment at line 209 that `qa_helpers` is developer tooling. Check whether package
  data (non-.py files) is included for installs from the submodule; FC consumes FLS as a git
  submodule (`submodules/Freedom-LS`), so a path-based read works there without package-data.
- Profile logo: the idea says "light, dark and profile". There are only two jpegs. The profile
  logo (`organisation-mark.html` uses `organisation.profile_logo`, with `size-full object-contain
  p-[8%]`) can use the light jpeg, or a third file; settle in the spec.
- Spec dir files today: `spec_dd/2. in progress/user-manual-cloud-parity/Logo on dark.jpeg`,
  `Logo on light.jpeg` (spaces in the names; the seeds should read renamed copies).

### Which seed/flows would host it

- No existing seed or flow-map entry creates a partner org with branding for an educator view. The
  flows for educator pages (`navigate-to-educator-interface`, `open-a-cohort-report`,
  `view-course-content`, `message-a-learner`, `read-a-learners-conversations`, `open-a-quiz-attempt`,
  `review-a-quiz-attempt`, `give-a-staff-role`, `question-bank-access`, `moderate-a-quiz-mark`,
  `give-extra-attempts`, `retire-content`) use these seeds: `qa_create_direct_messaging_scenario`,
  `qa_create_question_access_scenario`, `qa_create_attempt_review_scenario`,
  `qa_create_mark_moderation_scenario`, `qa_create_extra_attempts_scenario`,
  `qa_create_retire_walkthrough_scenario`. The org that appears is the default org of the Site
  (named by the site, e.g. `DemoDev`), or `qa_create_question_access_scenario`'s `--organisation-slug`
  org, or the Northside/Southside orgs in `qa_create_direct_messaging_scenario` (docstring line 14).
- Options:
  1. Add "Your Brand" (with logos) to the shared seed path used by the educator flows. There is no
     single shared helper across those commands; each calls `ensure_organisation` itself.
     A small shared helper `ensure_your_brand_organisation(site)` in `freedom_ls/qa_helpers/`
     (new module, e.g. `brand.py`) would be called from the seeds that host the educator flows.
  2. Put it in one baseline command that FLS's own flow map runs (but FLS sets none of the three
     keys by the idea's own "Settled" bullet). FLS's manual is then rebuilt by seeds only.
  3. Reuse `qa_create_organisations`/`qa_create_report_brand_organisations` as the host by adding
     "Your Brand" to the six-org set and listing it in a flow's Seed. Neither is in any current
     FLS flow.
- Decide whether an educator user must be a member of the org, or a role holder, for it to show:
  see the next section.

### Where organisations appear

Educator interface (`freedom_ls/educator_interface/`):

- Scope resolution: `scoping.py` (`EDUCATOR_SCOPE`, `resolve_organisation`,
  `may_create_organisation`, URL kwarg `organisation_slug`, session key
  `educator_interface_last_organisation_slug`, `accessible_to=organisations_accessible_to` from
  `freedom_ls/learner_management/queries.py`). An educator sees only orgs they can access, and the
  panel framework (`django-panel-framework`, outside this repo, in `.claude/xpkg/config.md`) renders
  the organisation switcher/scope UI. I found no educator template with an org logo: grep for
  `logo_on_dark|profile_logo` in `**/templates/**` returns only
  `content_engine/templates/cotton/organisation-mark.html` (profile logo) and the reports
  templates; `organisation-mark` and `organisation-byline` cotton components are used by
  `learner_interface/.../course_detail.html` and `course_organisation_chip.html` (learner side),
  not by the educator interface. So the educator interface shows org names today, not org logos.
  If the manual's educator screenshots must show the partner logo, that is a product change
  outside the idea ("Don't build functionality that is not explicitly requested"); the spec must
  say whether it only seeds the org (visible as name in switcher, cohort/course rows,
  `course_shared_by.html`, `cohort_courses.html`) or also adds logo rendering.
- Educator templates mentioning organisation: `partials/course_shared_by.html`,
  `partials/staff_only_admin_callout.html`, `panels/cohort_staff.html`, `panels/course_content.html`,
  `panels/dashboard_region.html`, `panels/learner_account.html`, `modal/*` confirmations,
  `data-table-cells/{cohort_courses,course_title,staff_member,...}.html`.
- Panels: `panels/dashboard/panels.py` (`request.organisation`), `panels/staff/*`,
  `panels/learner/*`, `panels/cohort/*`, `panels/course/*` all take the scoped org.

Reports (`freedom_ls/reports/`):

- `indexes.py:968` `load_organisation_logo_data_uri(organisation)`: reads `organisation.logo` only
  (via `storage.open`), returns a base64 `data:` URI, validated with
  `check_logo_safety`/`MAX_BYTES`; None falls back to the wordmark. Never reads `logo_on_dark` or
  `profile_logo`.
- `templates/reports/partials/title_page.html`: cover brand slot
  (`data.organisation.logo_data_uri`, `wordmark_name`, `wordmark_size_class`, `name`);
  `site_logo_on_dark_url` is the site logo on the dark band, not the organisation's.
  `report.html` passes `site_logo_url`, `site_logo_on_dark_url`.
- `render.py` imports `LOGO_MIME_TYPES, MAX_BYTES` from `organisations/validators.py`. Check
  those cover JPEG (the idea's logos are `.jpeg`); line 224-232 notes the loader accepts three
  image mediatypes. If JPEG is not one of them, the cover falls back to the wordmark and the
  logo will not show in the PDF. Confirm in `organisations/validators.py` before the spec.
- Existing report QA seeds to reuse: `qa_create_report_cohort`, `qa_create_report_course`,
  `qa_create_report_fixtures`, `qa_create_report_brand_organisations`. The report belongs to
  the cohort's organisation (`Cohort.objects.select_related("organisation")` in `indexes.py:226`),
  so "Your Brand" must own the cohort whose report the flow opens: flow `open-a-cohort-report`
  (Seed `qa_create_question_access_scenario`, Start `/educator/cohorts`) is the report flow
  today, and its cohort lives in the org named by `--organisation-slug` (default is the site's
  default org).

Learner side: `organisation-mark.html` and `organisation-byline.html` (content_engine cotton)
and `course_organisation_chip.html` show partner marks on course cards, so partner branding
reaches learner screens when a course is shared with the org (`course.organisations`).

## 6. Where the cohort/flow mapping for baseline matters

- `qa_create_dev_org_baseline.py` exists in `qa_helpers/commands` and is the closest existing
  "baseline" seed (not read in detail). `freedom_ls/dev_tools/management/commands/create_demo_data.py`
  creates five sites (Demo, DemoDev, Bloom, Prelude, Wrend), `demodev@email.com` superuser.
  `content_save demo_content DemoDev` loads `demo_content/` (`demo_content` in repo root).
- The FLS manual's data depends on `create_demo_data --yes` + `content_save demo_content DemoDev`
  per `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md:70` ("Empty branch DB").

## 7. Tests and scripts that parse config or the flow map (constraints on the change)

All are plain pytest files under `tests/`; none parse FC. Run with `uv run pytest tests/test_user_docs_*.py`.

- `tests/test_user_docs_init.py`:
  - `SINGLE_VALUE_KEYS` list (lines 22-50): every key must exist in `templates/config.md` AND have a
    `- **<Key>**:` bullet in `resources/config_keys.md`. Add the three new keys here. Names
    chosen in the plugin become fixed: `Baseline seed`, `After seed`, `Persona map`.
  - `SECTIONS` (lines 51-60): the template and `config_keys.md` must have exactly these `##`
    headings, in order. The new keys must go in an existing section (Project guides is the
    closest) or the tests are updated with a new section.
  - `test_only_the_flow_map_ships_with_a_value`: the template may carry no value other than
    `Flow map`.
  - `test_config_keys_resource_names_the_placeholders` (parametrised): add
    `("After seed", ["<PERSONA_MAP>", "<FLOW_ID>"])`.
  - `test_each_role_key_closes_its_section` (line 140): check what it asserts before editing the
    `Project guides` section.
  - `test_flow_map_resource_names_the_four_parts_of_a_flow` (line 199): the four `- Seed:` ...
    parts.
- `tests/test_user_docs_fls_wiring.py`:
  - `test_config_holds_every_template_key`: FLS `.claude/user-docs/config.md` must contain every
    template key (blank allowed).
  - Line 270 check: `claude_plugins/fls-dev/resources/init_steps.md` must name every template
    key in backticks (`f"\`{key}\`" in init`), so the three new keys need a line in that file too.
  - `_flow_map()` (line 284) parses `.claude/user-docs/flows.md` by regex (`## id`, numbered
    `N. persona -> page` lines) and asserts `EXPECTED_FLOWS` (lines 116+) and the exact flow
    order. If flows.md changes (it should not for this spec), update these.
  - `PATH_KEYS` (line 108): FLS config keys that must name existing paths. Not affected unless a
    new key is added there.
- `tests/test_user_docs_commands.py`:
  - Line 100: `document_flow.md` must not contain `- Seed:` (shape lives in `flow_map.md`).
  - Lines 269-305: `flow_map.md` must contain "`Upstream flow map`" and
    "(`Personas`, `Actors`, `Uses`, `Concepts`)". Keep those literal strings.
  - README tests at lines 179, 257 (check what they assert before rewriting `README.md`).
- `tests/test_user_docs_portability.py`: checks plugin files for project specifics (the idea's
  "plugin stays free of project specifics"). Read it before writing prose: names like "First
  Class", "FLS" or paths may be forbidden in the plugin's resources.
- `tests/test_user_docs_check_manual.py`, `tests/test_user_docs_collect_images.py`: cover
  `scripts/check_manual.py` and `collect_images.sh`; unaffected, since `check_manual.py` reads only
  `Image size limit (KB)` from config.
- `tests/test_claude_launcher.py` mentions user-docs; not related.
- No test or script parses `Personas` lines, so the persona map is applied only by the prompt
  prose in the commands. Any new format claim (columns, separator) in `flow_map.md`/`config_keys.md`
  is unverified by code. If the spec wants it checked, add pytest string assertions in the style
  above.

## 8. Conflicts and risks

1. `SECTIONS` exact-match tests (above): place the keys inside an existing section or update both
   tests and both docs.
2. `test_only_the_flow_map_ships_with_a_value`: template lines stay blank.
3. Two readers of the new keys must agree on placeholders: `After seed` uses `<PERSONA_MAP>` and
   `<FLOW_ID>`, in the same style as `Dev server start`'s `<PORT>`. `Persona map` is a path;
   `<PERSONA_MAP>` expands to that path (a blank `Persona map` leaves the placeholder empty or
   the run rejects it; the spec must say which).
4. `update_user_manual.md` Step 4 duplicates the seed loop of `render_manual.md` Step 3.2.1. If
   only `render_manual` and `document_flow` change, `update_user_manual` quietly skips the three
   keys.
5. `document_flow.md` hook mode is called after the caller has already seeded; the baseline seed
   in the idea runs "at the start of every render_manual and document_flow run". In hook mode
   `render_manual` ran it once, so `document_flow` must skip it in hook mode (it is marked
   *standalone*), otherwise the baseline seed runs for each of ~25 flows.
6. FC's own `config.md` lacks `Role table audiences` and `Permission sources guide` lines (template
   drift), so FC's side must re-run `/user-docs:init` anyway; not an FLS change.
7. FLS seeds use `DemoDev` with no fallback to `FORCE_SITE_NAME`; changing about 100 click defaults
   is wide. Decide scope: the idea says "If projects need to". A project that sets its own
   `Baseline seed` and `After seed` can still run the unchanged flow seeds only if those seeds
   resolve the site. With inherited FLS seeds and a site named "First Class", every inherited
   flow's `Seed` fails unless the site resolves from `FORCE_SITE_NAME`; that makes the
   `FORCE_SITE_NAME` default needed in practice for FC (the `Data helper` workaround is not
   reliable).
8. Educator interface has no organisation logo rendering today (section 5), so "FLS's own manual
   shows partner branding in the educator interface" may need a view/template change, or the
   spec must restrict itself to seeding and to reports.
9. JPEG acceptance by the report logo loader and the organisation logo validators is not
   verified here; check `freedom_ls/organisations/validators.py` (`LOGO_MIME_TYPES`,
   extension list) and `freedom_ls/reports/render.py:224-232`.
10. `Organisation.logo` field values are stored via the deployment storage
    (`freedom_ls/deployment/storage.py`); a manual render on a dev machine writes seed images
    to dev media, outside git.

status: ok
