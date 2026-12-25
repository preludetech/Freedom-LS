# Testing — FreedomLS addendum

This addendum extends the `ds` testing resource (pulled in by `Skill(ds:testing)`) with the FreedomLS site-aware, marker-taxonomy, and de-branding material. Read the `ds` resource first. See also `Skill(fls-dev:testing)`.

## Setup

FLS default settings module is `config.settings_dev` (where the generic resource says "point pytest at your test settings module").

## `mock_site_context` fixture — pervasive

Any DB test touching a site-aware model must take the `mock_site_context` fixture; never manually set `site`.

```python
@pytest.mark.django_db
def test_creation(mock_site_context):
    instance = MyModelFactory()
    assert instance.site is not None
```

## FLS module/model examples

Where the generic resource uses `myapp` / `articles` / `subscriptions`, FLS's concrete equivalents include:

- Factory import: `from freedom_ls.accounts.factories import UserFactory`.
- HTMX tests: `learner_interface:initiate_course_access`, `learner_interface:view_course_item` (GET to view, POST with `mark_complete` to complete), `educator_interface:interface` (with `organisation_slug` and `path_string="cohorts"`), with `TopicFactory`, `UserCourseRegistrationFactory`, `CourseFactory`, `id="progress-bar"`, and `enrolled` / `course_id` trigger payloads.
- Auth-bypass example: `from freedom_ls.educator_interface.panels.learner.import_views import learner_import`, using `educator_interface:learner_import` and `organisation_slug`.

## Markers

The taxonomy (`playwright`, `fls_internal`, `ci_only`, `weasyprint`, `dev_tooling`), what the default run and each CI job select, and the downstream filter string are in the marker section of `Skill(fls-dev:testing)`.

**Reach-for-`fls_internal`-last rule:** every test that stays portable is real integration signal for a downstream. Before marking a test `fls_internal`, ask whether it genuinely depends on FLS's own repo/brand/demo state, or whether it's a contract test wearing a brand-literal disguise.

**Scoping the marker:** prefer a file-level `pytestmark = pytest.mark.fls_internal` only when *every* test in the file is brand/demo-coupled (e.g. a file that only ever reads `demo_content/`). In a mixed file, mark the individual `fls_internal` tests instead.

## Test organisation — FLS specifics

- **Granting permissions:** `Skill(fls-dev:testing)` has the rule, including where `assign_object_role` is the only grant that works.
- **Stub models:** "some object with an assignable role" is the common FLS case for the stub-model technique, in `role_based_permissions`' own tests.
- **Cross-cutting tests:** checks over the shipped `demo_content/` live in a `tests/demo_content/` subpackage and carry `fls_internal`. `test_organisation/mirroring_exemptions.txt` lists every cross-cutting subpackage.

## Test tiers — FLS specifics

`[tool.test_tiers]` in `pyproject.toml` extends the generic lists in `select_tests.py`:

- `none`: `spec_dd/**` holds spec documents no test reads (legacy layout; central specs live outside the repo), and `claude_plugins/**/*.jsx` are course-author components that no test executes.
- `escalation`: `config/**` is the settings package every test runs under. `site_aware_models` and `content_base` are the bases every model and content type builds on, so a change there reaches apps the dependency map shows only indirectly.
- `tooling`: this repository hosts the plugins, so `claude_plugins/*/scripts/**` and `claude_plugins/*/templates/**` map to the top-level `tests/` directory where their tests live. `claude_plugins/fls-content/**` maps to its own tests and to `content_engine`'s validator tests, which exercise the content it ships. `claude_plugins/*/**/*.md` maps to the tests its `[[tool.test_tiers.tooling]]` entry in `pyproject.toml` lists, which check the shared integration procedure.
- `tooling`, icons: `scripts/generate_icon_subset.py` and `freedom_ls/icons/data/**` map to `tests/test_generate_icon_subset.py`, the generator test that also compares the bundled icon data with upstream.
- `tooling`, demo content: `demo_content/**` maps to the six targets that read it: the `tests/demo_content/` subpackages of `content_engine`, `learner_interface` and `blog`, `freedom_ls/content_engine/tests/test_validate.py`, `claude_plugins/fls-content/validate/tests/test_validator.py` and `freedom_ls/qa_helpers/tests/management/commands/test_seeds_with_persona_map.py`. A new test that reads `demo_content/` goes under one of these, or its path joins the list. The rule applies with or without `narrow`.
- `narrow = true`: a batch's targeted run selects by module, not by app. A changed module selects its own app's tests plus the test files that import it, so a targeted run of a leaf module in `base` selects `base`'s own tests plus the test files that import that module. `factories.py`, `signals.py`, `middleware.py`, `urls.py`, `apps.py`, fixtures and conftests below an app narrow too. Still `full`: the project `escalation` globs above (`config/**`, `site_aware_models`, `content_base`), migrations, the root and `freedom_ls/` conftests, dependency files and unmapped tracked paths.
- What `narrow` leaves to the full run: `implement_plan`'s final full run catches a cross-app model named by string (`"app.Model"`, `apps.get_model`), receivers wired in `AppConfig.ready`, dotted paths in settings, and a template that includes another app's template. The owning app's whole tests directory always runs, so these links inside one app are covered. The `finish_worktree` checkpoint and paths main brought in (`--upstream-range`) still select by app.

## Standalone runs

The icons app has a standalone run, with no FLS settings or conftest. `Skill(fls-dev:testing)` gives the command and what its configuration sets. The panel framework's tests run in its package repo.

## Collection safety — FLS example

Where the generic resource uses `myproject.optional_feature` / `WidgetFactory`, FLS's concrete target is `freedom_ls.course_applications` / `CourseApplicationFactory`, with the conftest at `freedom_ls/course_applications/tests/conftest.py`.

## De-branding techniques

- **Ambient-default config.** Assert the structure, not the value the ambient icon set happens to produce: `re.search(r'viewBox="0 0 \d+ \d+"', result)`, not `viewBox="0 0 24 24"`. Prove it flexes with a second case that stubs a glyph set of a different size.
- **Pinned config stays as-is.** A test whose subject is one specific icon set pins it with `@override_settings(SEMANTIC_ICONS_SET="lucide")` and may assert that set's literals. A test that stubs one set without pinning `SEMANTIC_ICONS_SET` gets the pin added.
- **Theme values read through the code.** A test that loads a real theme `.css` and asserts a derived colour or font stack breaks the day someone re-skins the theme. Feed an explicit token dict instead (`resolve_color({"color-primary": "#283593"})`) and cover the shipped themes with a check that resolution succeeds.
- **Independent oracle for shipped assets.** Monkeypatch the image-dimension reader to a fixed size and assert a hand-computed result, never one derived from the shipped logo.
- **Shadowed partial.** A downstream replaces marketing copy wholesale, so assert the partial's template name (`[t.name for t in response.templates]` reports the lookup name, so a shadow still matches) or a documented structural hook. `html.split("Some Heading")` is the same bug: under a shadow it raises `IndexError` rather than failing.
- **Demo content.** A file that reads `demo_content/`, which the packaged distribution excludes, gets `pytestmark = pytest.mark.fls_internal`.
- **Top-level `config`.** A test that reaches the project's own `config` package is `fls_internal`, or pins the one value it needs with `override_settings`. The marker section of `Skill(fls-dev:testing)` has the rule.
