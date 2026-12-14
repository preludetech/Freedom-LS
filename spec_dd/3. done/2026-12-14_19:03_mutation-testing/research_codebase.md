# Research: codebase (what a mutmut 3 spike on `freedom_ls/form_engine` touches)

Researched 2026-12-07 in the `mutation-testing` worktree. Read-only: no commands could be run (no shell
in this worker), so every number below comes from file reads and greps. Line counts are `grep -c '$'`
counts (blank lines included); function counts are `def` lines including methods and nested defs. Nothing
was measured by running tests, so no timing is first-hand except those quoted from existing FLS reports.

## 1. form_engine source layout

Path: `freedom_ls/form_engine/`. About 91 .py files; the non-test, non-migration modules:

| Module | Lines | defs | Notes |
|---|---|---|---|
| `models.py` | 1661 | 75 | Django models; mostly class bodies (not mutated by mutmut), methods are |
| `conditions.py` | 481 | 35 | `SittingPath` dataclass (L61, large, ~175 lines of methods) + `load_form_tree`, `answers_by_question`, `_condition_holds`, `_kept_children`, `_on_path_children`, `compute_path`, `_path`, `served_path`, `current_path`, `frozen_path`, `full_path`, `sitting_path`. Imports `.live_tree`, `.models` (needs Django) |
| `served_paper.py` | 154 | 9 | `new_seed`, `_scope_rng`, `shuffle_with_locks[T]` (PEP 695 generic function, L42), `_served_options`, `_drawn_units[T]`, `_served_children`, `build_served_paper`, `served_child_ids`, `ensure_served_paper`. Uses `random.Random`, `secrets`, `.units.shuffle_units` |
| `paging.py` | 211 | 15 | `is_answered`, `_answered_ids`, `_furthest_answered_page`, `_resume_page_number`, `resume_page_number`, `page_accessibility_limit`, `build_page_links`, `unanswered_required_on_page/in_form`, `first_page_number_with_unanswered_required`, `_question_numbers`, `unanswered_required_message`, `rejected_answers_message`, `answered_counts` |
| `page_flow.py` | 235 | 10 | `CurrentPage`/`PageSubmission` frozen slotted dataclasses, `page_at`, `resolve_page`, `off_path_landing`, `submit_page`, `page_context`, `render_form_page` (touches `HttpRequest`/`render`) |
| `scoring.py` | 40 | 2 | `is_quiz_answer_correct`, `evaluate_quiz_answers`. Imports only stdlib at runtime (`TYPE_CHECKING` for models), so the purest module |
| `schema.py` | 456 | 10 | pydantic schema |
| `phone_numbers.py` | 307 | 24 | pure-ish; `phonenumberslite` |
| `typed_answers.py` | 252 | 10 | pure-ish, no `models` import at import time |
| `queries.py` | 338 | 16 | ORM queries |
| `units.py` | 42 | 3 | `shuffle_units` helper used by served_paper |
| `submissions.py` 66/5, `sitting_locks.py` 33/2, `sweeps.py` 66/2, `session_access.py` 53/4, `live_tree.py` 43/4, `uploads.py` 111/2, `views.py` 225/7, `admin.py` 359/20, `exports.py` 197/5, `templatetags/form_engine_tags.py` 134/6, `declarations.py` 42/3, `permissions.py`, `receivers.py`, `signals.py`, `config.py`, `enums.py`, `urls.py`, `apps.py` | small | | |

The five modules the idea names total about 1121 lines and 71 defs (conditions 35, paging 15, page_flow 10,
served_paper 9, scoring 2). That is a small mutant population: roughly 71 functions. mutmut 3 yields several
mutants per function, so a few hundred to low thousands is the likely order of magnitude (not measured).
`models.py` has 75 defs by itself and, if `freedom_ls.form_engine*` is used as the selector as the research
file suggests, it, `schema.py`, `phone_numbers.py`, `queries.py` and `admin.py` would all be mutated too; the
idea's "five modules" focus would need `only_mutate`/`do_not_mutate` or a narrower selector to stay true.
Total defs in non-test, non-migration form_engine code is roughly 245.

Import graph of the five core modules (matters for "which tests reach which function"):
- `scoring.py`: no runtime imports of FLS code.
- `conditions.py` imports `.live_tree`, `.models`; `paging.py` imports `.conditions`, `.enums`, `.models`,
  `.submissions`; `page_flow.py` imports `.conditions`, `.models`, `.paging`, `.typed_answers`;
  `served_paper.py` imports `.conditions`, `.live_tree`, `.models`, `.units`.
- Every one uses relative imports (`from .models import ...`), which should survive copying into
  `mutants/freedom_ls/form_engine/` as long as the package structure is copied intact.
- `form_engine` does not import `panel_framework` anywhere (grep on `panel` over the app finds nothing),
  so the extracted package is not on form_engine's import path.

## 2. form_engine tests

Location: `freedom_ls/form_engine/tests/`. There is NO `conftest.py` inside form_engine's tests; only
`tests/helpers.py` (3 defs, 95 lines). Fixtures come from the root and `freedom_ls/` conftests (section 3).
No form_engine `__init__.py` is missing: `tests/`, `tests/invariants/`, `tests/migrations/`,
`tests/playwright/`, `tests/templatetags/`, `tests/components/` all have `__init__.py` (so the test tree is a
package: `freedom_ls.form_engine.tests...`). That matters for mutmut: it copies `tests` dirs and the module
names are importable.

Test files, with total lines and `def` counts (def count approximates test functions, class methods and
helpers; parametrize inflates the real collected count):

| File | Lines | defs | Subject |
|---|---|---|---|
| `test_models.py` | 2272 | 164 | models, includes 1 `transaction=True` test (L1717) |
| `test_conditions.py` | 1197 | 78 | `pytestmark = django_db` (L47) |
| `test_views.py` | 1183 | 74 | |
| `test_schema.py` | 1011 | 79 | 18 parametrize uses |
| `test_scoring.py` | 1003 | 40 | |
| `test_queries.py` | 939 | 56 | |
| `test_served_paper.py` | 855 | 57 | 9 parametrize uses |
| `test_admin.py` | 850 | 59 | |
| `templatetags/test_form_engine_tags.py` | 824 | 61 | |
| `test_paging.py` | 716 | 51 | |
| `test_exports.py` 502/40, `test_page_flow.py` 503/36, `test_submissions.py` 409/27, `test_typed_answers.py` 413/47, `test_question_versions.py` 356/32, `test_phone_numbers.py` 311/25, `test_answer_templates.py` 227/16, `test_sweeps.py` 185/13, `test_uploads.py` 137/16, others small | | | |

Sizes: 22k lines across all form_engine .py including source and migrations; test code about 15k lines.
Parametrize usage: 90 `parametrize` occurrences over 19 files.

Collected counts (from FLS reports, not re-measured):
- `test_organisation/test_cost_ranking.md` (generated 2026-11-27, commit 8c8efd5b2, 16 CPUs, `-n 4`,
  excludes playwright): `freedom_ls/form_engine` = **2659 tests, 36.6 s summed test cost, 3% of the suite**
  (suite: 19,289 tests, 1177 CPU s, 355 s wall). Ranking row: `test_served_paper.py` 1533 tests, 7.8 s.
- `spec_dd/1. next/faster-test-runs/research_test_timings.md` (2026-11-21): the single largest
  parametrised test in the repo is `form_engine/tests/test_served_paper.py::test_shuffle_with_locks_keeps_locked_items_at_their_index`,
  **1,400 cases at about 0.04 s each** (about 56 s serial). That test alone is more than half of
  `test_served_paper.py`'s collected cases. It targets `shuffle_with_locks`, so every mutant in that
  function will re-run up to 1,400 cases unless mutmut's per-test selection or the spike excludes it.
  Whole-suite figures from that file: 19,507 tests, 8,277 parametrized, 66 s to collect.

`transaction=True` tests in form_engine (the database-safety concern, question 2 of the idea):
- `tests/migrations/test_0012_formprogress_furthest_page.py` L21: 1 test (migrates schema back and forth).
- `tests/migrations/test_0021_backfill_question_versions.py` L113, 126, 138, 150, 165, 182, 201, 216: 8 tests
  (each migrates the schema backwards and forwards).
- `tests/test_models.py` L1717: 1 test.
- `tests/test_question_versions.py` L140, 152, 169: 3 tests (trigger error aborts the transaction).
- `tests/test_sweeps.py` L151: 1 test.
- `tests/playwright/test_admin_answers_layout.py` L30: module-level `pytestmark = [pytest.mark.playwright, django_db(transaction=True)]`
  (2 test defs; also needs a live server).
So 14 non-Playwright `transaction=True` tests plus 2 Playwright ones. The migration tests are the dangerous
ones for fork-sharing: they run migrate backwards and forwards on the shared test database, and the
research notes say "Tests marked `django_db(transaction=True)` show about 1 s of teardown each" (flush).
They mostly cover migration files, which mutmut does not mutate (migrations are module-level, and
`*/migrations/*` is already omitted from coverage config), so excluding them from mutant runs is nearly free
signal-wise. A `pytest_add_cli_args` of `--ignore=freedom_ls/form_engine/tests/migrations` plus `-m 'not playwright'`
would drop 9 of the 14. The remaining 5 (`test_models.py:1717`, `test_question_versions.py` x3, `test_sweeps.py:151`)
exercise real code (trigger, sweeps) and would need deselecting by node id or `-k`.

Playwright: exactly one form_engine file, `tests/playwright/test_admin_answers_layout.py` (77 lines, 2 defs;
`pytest.mark.playwright` on the module). Marker `playwright` exists, so `-m "not playwright"` excludes it.

Invariant tests in form_engine: one, `tests/invariants/test_import_independence.py` (46 lines, 1 test
function parametrised over 5 modules: scoring, signals, submissions, typed_answers, phone_numbers). It
launches a **subprocess** (`sys.executable -c "import freedom_ls.form_engine.{module}; assert 'freedom_ls.form_engine.models' not in sys.modules"`, `cwd=REPO_ROOT`
where `REPO_ROOT = Path(__file__).resolve().parents[4]`). Consequences under mutmut: (a) from inside `mutants/`
the `parents[4]` resolves to `mutants/`, so the subprocess imports the mutated copy if `mutants/` is on
`sys.path` through cwd; (b) the subprocess is a fresh interpreter, so it will not see mutmut's in-process
`MUTANT_UNDER_TEST` switch and will not kill any mutant, it only tests imports; (c) it needs to start Django-free
interpreters, about 5 process spawns. It is exempted from test-mirroring (`test_organisation/mirroring_exemptions.txt` L15)
and is not helpful for mutation testing; the idea already says invariants are excluded unless proven useful.
Note there is also `tests/components/test_correct_answer_mark.py` (Cotton template tests, no Python module
mirror, exempt L16) and `test_answer_templates.py` (exempt L30): both test templates, which mutmut cannot mutate,
so they only add run time per mutant if they happen to reach a function.

Tests that need no database: not enumerable by grep reliably, but `test_scoring.py`, `test_paging.py`,
`test_page_flow.py`, `test_served_paper.py`, `test_conditions.py`, `test_units.py` carry 242 occurrences of
`django_db|mock_site_context|^import pytest|pytestmark` between them, of which `test_conditions.py` has a module-level
`pytestmark = pytest.mark.django_db` (all DB). The pure logic is therefore tested with DB-backed tests for
conditions/paging/page_flow (factories build `Form`, `FormPage`, `FormQuestion`, `FormProgress` rows) while
`shuffle_with_locks` and `is_quiz_answer_correct` are the likelier no-DB cases. Whether a file is DB-bound
should be checked by the implementer; I did not read the test bodies.

## 3. Conftest chain and `mock_site_context`

Chain (pytest `rootdir` = repo root; `testpaths = ["freedom_ls", "tests", "claude_plugins/fls-content"]`):
1. `conftest.py` (root): `from freedom_ls.conftest import *`, then `del playwright`; defines
   `pytest_xdist_auto_num_workers` capping `-n auto` at `min(4, cpu_count)`. Hooks must live in a conftest, so
   this is why it is here.
2. `freedom_ls/conftest.py`: the shared fixtures. Autouse: `_disable_force_site_name` (module scope,
   `override_settings(FORCE_SITE_NAME=None)`), `_clear_django_cache`, `_isolate_media_root`
   (`settings.MEDIA_ROOT = tmp_path`), `_disable_preview_overrides`, `fast_password_hasher` (session,
   MD5 override), `_clear_course_access_backend_cache`, `_clear_rule_kind_cache`, `_clear_messaging_policy_cache`
   (connects a `setting_changed` receiver), `_clear_deadline_policy_cache`. Non-autouse: `site`
   (`SiteFactory`), `mock_site_context(site)` (wraps `freedom_ls.tests.site_context.site_context`), `staff_client`,
   `logged_in_client`, `course_with_topic`, `article_with_image`, `site_aware_request`, `live_server_site`,
   `mock_legal_blobs`, `legal_repo_mock`, `database_task_backend`, `make_temp_file`, `pathless_*_storage`.
   The playwright fixtures are imported from `freedom_ls.tests.playwright_fixtures`.
3. No form_engine-local conftest. Other apps have `freedom_ls/<app>/tests/conftest.py`; none applies to
   form_engine. form_engine tests import `freedom_ls.form_engine.factories` and `freedom_ls/accounts/factories`.

`mock_site_context` (`freedom_ls/conftest.py` L311, impl `freedom_ls/tests/site_context.py::site_context`): sets a
`mock.Mock()` request into the thread-local `freedom_ls.site_aware_models.models._thread_locals`, clears and
repopulates `django.contrib.sites.models.SITE_CACHE["testserver"]`, and patches three names
(`freedom_ls.site_aware_models.models.get_current_site`, `django.contrib.sites.shortcuts.get_current_site`,
`django.contrib.sites.models.SiteManager.get_current`) with `mock.patch`. All of it is per-process / per-thread
state set inside the test. mutmut 3 forks the child **after** warm-up, before each mutant's tests, so the
thread-local and `mock.patch` state set inside tests is set up fresh in the child and does not carry over; the
risk is the opposite, state that was set during the **stats/warm-up phase** in the parent (for example an open
DB connection, `functools.cache` caches such as `get_course_access_backend`, `get_rule_kind`, `get_messaging_policy`,
`get_deadline_policy`, which the autouse fixtures clear around each test, so they should be safe).
Session-scoped `fast_password_hasher` uses `override_settings` and is applied in each process that runs the
fixture; under mutmut's fork it is inherited, which is fine.

The `freedom_ls/conftest.py` imports `freedom_ls.course_access.loader`, `freedom_ls.comms.messaging_loader`,
`freedom_ls.deadlines.loader`, `freedom_ls.registration_rules.loader` lazily inside fixtures. Those apps are
outside the mutated paths. If `mutants/` holds only a copy of `freedom_ls/form_engine`, the rest of
`freedom_ls` must still be importable from the same `sys.path` entry: mutmut 3 copies the whole source tree
named in `paths_to_mutate`/`source_paths` and `also_copy`, so `also_copy` must list at least the rest of
`freedom_ls`, `config`, `conftest.py` and `manage.py`/`pyproject.toml` (the research file's note about #456/#486/#504
applies).

## 4. pytest config (`pyproject.toml` `[tool.pytest.ini_options]`)

- `DJANGO_SETTINGS_MODULE = "config.settings_dev"`, `python_files = ["tests.py", "test_*.py", "*_tests.py"]`
- `env = ["DJANGO_ALLOW_ASYNC_UNSAFE = True"]` (pytest-env), `timeout = 300` (pytest-timeout, per test),
  `testpaths = ["freedom_ls", "tests", "claude_plugins/fls-content"]`.
- `addopts = "--strict-markers -m 'not ci_only and not weasyprint and not dev_tooling' --disable-socket --allow-hosts=127.0.0.1,::1 --tracing=retain-on-failure --screenshot=only-on-failure --dist loadfile"`.
  Concerns for mutmut: `-m` in addopts will be combined with any `-m` mutmut passes (the last `-m` wins in
  pytest, so `pytest_add_cli_args` of `-m "not playwright and not ci_only ..."` replaces the default, and the
  `dev_tooling` and `weasyprint` exclusions must be restated); `--strict-markers` means a typo in a marker
  expression fails; `--disable-socket` allows only localhost, so the Postgres at `127.0.0.1:6543` works;
  `--dist loadfile` only matters with `-n`; Playwright's `--tracing` and `--screenshot` options come from
  `pytest-playwright`, which is a dev dependency, so they work as-is but are pointless in mutant runs
  (and use disk).
- Markers: `playwright`, `ci_only`, `fls_internal`, `weasyprint`, `dev_tooling`.
- Plugins affecting runs: `pytest-randomly` (random order and reseeding each test; CI pins
  `--randomly-seed`; the cost ranking uses `-p no:randomly`; mutmut's per-mutant runs should disable it so the
  stats phase and mutant phases see the same order, and so mutant timings are comparable), `pytest-xdist`,
  `pytest-socket`, `pytest-timeout`, `pytest-split`, `pytest-cov` (coverage `parallel = true`, `branch = true`,
  `relative_files = true`, `source = ["freedom_ls"]`, so `--cov` writes `.coverage.*` files),
  `time-machine`, `pytest-mock`, `factory-boy`.
- **`--reuse-db` is not configured anywhere** (grep for `reuse-db|reuse_db|create-db` in pyproject, shell, py,
  md, yml: no config hit; only plugin/test/spec files mention it). `faster-test-runs-2-reuse-test-database`
  (`spec_dd/1. next/faster-test-runs-2-reuse-test-database/idea.md`) is a *pending* idea: "Every pytest invocation
  spends about a minute applying 167 migrations", "same setup takes about 4s" with reuse (measured),
  "Each xdist worker pays the minute too", "The dev Postgres held 31 `test_*` databases". Until that lands,
  every mutmut stats run, clean run and each worker/process that creates a test database pays ~55-65 s of
  migrations (the ranking reports DB setup 54.5 s across 4 workers). mutmut forks mutant children from one warm
  process, so the cost is paid once per mutmut process (and once per xdist worker if `-n` is used for the stats
  or clean run), not per mutant. This is a spike-relevant timing constant.
- Per-worktree DB naming: `config/settings_dev.py` L102-138: `_db_name = branch_to_db_name(get_current_branch(BASE_DIR))`
  (`freedom_ls/base/git_utils.py::branch_to_db_name`: lower-case, non `[a-z0-9]` to `_`, cut to 50 chars, prefix
  `db_`). For this worktree the branch is `mutation-testing`, so the dev DB is `db_mutation_testing` and the test DB
  is `test_db_mutation_testing` (`"TEST": {"NAME": f"test_{_db_name}", "TEMPLATE": "template0"}`); xdist workers get
  `test_db_mutation_testing_gw<N>` (pytest-django suffix). Connection: user `fls_dev`, host `127.0.0.1`, port
  `6543`, Postgres (docker). `application_name` is `pytest:<worker>:<db_name>` truncated to 63 chars.
  **Copying to `mutants/` does not break this**: `get_current_branch(base_dir=BASE_DIR)` reads git metadata
  (`find_repo_root` follows `.git` file and `commondir`; read from `config/settings_dev.py`'s own location). If
  `config/` is copied into `mutants/config/`, `BASE_DIR` becomes `<worktree>/mutants`, which sits inside the
  worktree's git root, so the repo-root walk still finds this worktree's `.git` file and yields the same branch;
  verify when running. The session cookie name `sessionid_<db>` follows the same branch.
- Per-mutant children share the one test DB name. With fork, two children writing the same test database from
  separate connections, even inside per-test transactions, see their own transaction only, but any
  `transaction=True` test truncates tables (flush) and will wipe rows other children's non-transaction tests
  hold uncommitted-and-visible only to themselves (no harm), but a flush takes locks (`TRUNCATE`
  needs ACCESS EXCLUSIVE) that block other children until they finish; migration tests that migrate backwards
  alter the schema under everyone. Hence excluding `transaction=True` tests is the first thing to try.
  pytest-django's own `--reuse-db` DB lifecycle in children is unproven.

## 5. `.claude/ds/scripts/run_tests.sh` and how it picks capacity

`.claude/ds/scripts/run_tests.sh` (generated by ds init) just `cd`s to the project root and
`exec uv run python claude_plugins/django-stack/scripts/run_tests.py "$@"`. All logic is in
`claude_plugins/django-stack/scripts/run_tests.py`:
- Accepts only commands starting `pytest`, `python -m pytest`, `python3 -m pytest`, `uv run pytest`,
  `uv run --directory <dir> pytest` (`ACCEPTED_PREFIXES`; anything else exits 2). **`mutmut run` is therefore not
  runnable through this wrapper**; the spike would call mutmut directly (or through `uv run mutmut ...`), and any
  agent permission that only allows `run_tests.sh` will not cover it.
- Memory guard: reads `/proc/meminfo` `MemAvailable` and `/proc/pressure/memory` PSI; per setting: env var, then
  `[tool.test_tiers.memory]`, then default. In this repo `pyproject.toml` sets `max_workers = 4`, `per_worker_mb = 768`
  (defaults: `per_worker_mb` 1024, `reserve_mb` 2048, `max_workers` cpu_count, `psi_some_avg10_limit` 10.0,
  `wait_timeout_s` 600, `max_retries` 2, `oom_score_adj` 500). Worker count `k = min((MemAvailable - reserve_mb) // per_worker_mb, ceiling)`;
  it waits (poll 5 s) until `fit >= 1` and PSI some avg10 <= 10; after 600 s it runs `-n 1`. A start jitter of up to
  5 s de-synchronises concurrent worktrees. When the command has `-n`, it appends its own `-n k`
  (`attempt_command`) and `--max-worker-restart=0`; a number the caller passes is a ceiling; `-n 0` stays serial.
- `uv run python run_tests.py --capacity <unit-mb>` prints how many units of that many MB fit in free memory (>= 1).
  That is the hook for sizing mutmut parallelism (e.g. `--capacity 768` times 0.5 for the "half the cores" cap
  in `answers.md`); mutmut's own `--max-children` is the setting to feed.
- Crash retry: a worker that dies is retried with halved workers, 30 s then 60 s back-off, `DS_TEST_MEMORY_GUARD=off`
  disables the guard. It sets `TMPDIR=/var/tmp` if unset. `oom_score_adj` 500 is written to the pytest child so
  the kernel kills tests before editors.
- Separate cap in the root `conftest.py::pytest_xdist_auto_num_workers`: `-n auto` means at most 4 workers (the
  dev Postgres/"shared dev server" limit). The run-test-tier machine config is in `[tool.test_tiers]`: `narrow = true`,
  `markers = "not ci_only and not weasyprint"`, `none` (spec_dd/**, `*.jsx`), `escalation` (`config/**`,
  `freedom_ls/site_aware_models/**`, `freedom_ls/content_base/**`), a `remote` tier (`remote_full_run.py`,
  `DS_TEST_REMOTE=off` to run locally) and `[[tool.test_tiers.tooling]]` glob-to-tests rules (e.g. `scripts/*_test_costs.py`
  -> `tests/test_rank_test_costs.py`). The idea says these do not change. A new `[tool.mutmut]` table sits beside
  them and should not interact; but see section 8: `tests/test_test_tiers.py` and `claude_plugins` scripts parse
  `pyproject.toml` with `tomllib`, so a new top-level `[tool.mutmut]` is harmless to them unless they validate
  unknown tool tables (not checked).
- The machine is 16 CPUs (cost ranking header), "other worktrees active" (timings research), so "about half the cores"
  from `answers.md` = 8 children.

## 6. Invariant tests that could trip on mutmut-generated names or `mutants/`

mutmut 3 renames/generates in the copied files: for each function `foo` it writes `x_foo__mutmut_orig`,
`x_foo__mutmut_1`, ... plus a trampolining `foo`, a module-level `x_foo__mutmut_mutants` dict, and for methods
`xǁClassǁmethod__mutmut_*`. These exist only in `mutants/`, never in the source tree, so any test that is run
from the real tree is unaffected. Things that walk the tree and might see `mutants/` or the generated names:

- `freedom_ls/base/tests/invariants/test_panel_action_placement.py`: `pkgutil.walk_packages(freedom_ls.__path__, "freedom_ls.")`
  importing every `panels` module (excluding `tests`) and `action_rules.subclasses_of(PanelAction)`, which comes from
  `panel_framework.testing`. It walks `freedom_ls.__path__`: from the real tree, that is the real package. From
  `mutants/` it would be the mutated copy, and `walk_packages` would also import the trampolined modules. Not form_engine
  (no panel module there), but part of the copied tree and imports many apps; **an `importlib.import_module`
  of the copy puts mutated code under every test that imports it**. Only runs if selected.
- `freedom_ls/base/tests/invariants/test_conftest_fixture_scope.py` uses pytest's `pytester` to run a probe project;
  needs the `pytester` plugin and its own temp dirs; unaffected by `mutants/` but slow to spawn.
- Other `pkgutil/importlib/dir()/__subclasses__/apps.get_models/rglob` users found by grep:
  `freedom_ls/{icons,learner_progress,deadlines,learner_management,educator_interface,course_applications}/tests/invariants/*`,
  `freedom_ls/{webhooks,organisations,mail,deployment}/tests/*`, `freedom_ls/*/tests/test_migrations.py`, plus ~30 files in `tests/` (plugin
  and tooling tests such as `test_security_patterns.py`, `test_test_tiers.py`, `test_run_tests.py`, `test_check_test_mirroring.py`).
  None is in form_engine and none is selected by `-k`/path restriction to `freedom_ls/form_engine/tests`. mutmut's own test
  selection (from the stats-phase trace) only ever picks tests that executed a mutated function, which will not
  include these unless they import form_engine functions.
- Repo tooling that scans source trees and will see `mutants/` if it exists in the working tree (these use `.rglob("*.py")` over
  app directories or `git ls-files`): `claude_plugins/django-stack/scripts/check_test_mirroring.py` L90
  (`app.directory.rglob("*.py")`) and `generate_app_map.py` L135/164/486 (`root.rglob("apps.py")`), which would find
  `mutants/freedom_ls/*/apps.py` as additional apps if `root` is the repo root and `mutants/` is not excluded. These are
  pre-commit and CI lint hooks (`app-map-fresh`, `test-mirroring`, `lint-imports`, `mypy`, `ruff-check`, `ruff-format`, `bandit`)
  in `.pre-commit-config.yaml`; hooks run on staged files (and pre-commit only sees tracked files), but `generate_app_map.py --check`
  and `check_test_mirroring.py` walk the filesystem. `ruff` has `extend-exclude = ["migrations", "staticfiles", "media", "spec_dd"]`
  and mypy `exclude = [...]`: neither lists `mutants`. ruff and mypy respect `.gitignore` for ruff (ruff does by default),
  mypy does not. So `mutants/` needs adding to `.gitignore` (the idea says so) and probably to mypy `exclude` and to the
  scripts' exclusions if anyone runs lint with a `mutants/` directory present. The app-map and mirroring scripts need a closer check
  by the implementer.
- `test_organisation/import_contracts.toml` has a `form_engine` contract (id `"form_engine"`, L201-205:
  `source_modules = ["freedom_ls.form_engine.factories", "freedom_ls.form_engine.tests"]`: tests import only form_engine's runtime deps).
  `lint-imports` is run with `--config test_organisation/import_contracts.toml` from the repo root; it analyses importable packages
  rooted at the cwd, so `mutants/freedom_ls` would not be analysed unless it is named. Nothing in the test run imports import-linter.
- `test_organisation/mirroring_baseline.txt` and `mirroring_exemptions.txt`: form_engine entries: exemptions for
  `tests/invariants/`, `tests/components/`, `test_answer_templates.py`, `test_question_versions.py`. No test mirrors source layout by
  *name* inside pytest; the check is a lint script.

## 7. Packaging, install layout, `uv`, `django-panel-framework`

- `pyproject.toml` has **no `[build-system]`**; `[tool.setuptools.packages.find]` is present but inert. In `uv.lock`,
  `name = "freedom-ls"`, `source = { virtual = "." }` (L1127-1129). A virtual project is **not installed into the venv**, so
  there is no editable install of `freedom_ls` (a grep of `.venv/lib/python3.13/site-packages` found no `freedom_ls` entry and no `__editable__*`
  finder or `.pth` file for it; only `distutils-precedence.pth`, `a1_coverage.pth`, `_virtualenv.pth`). `freedom_ls`, `config`, and `tests`
  import from the **current working directory / pytest rootdir** (rootdir `conftest.py` plus `rootdir` insertion via `rootdir/conftest.py` makes
  `freedom_ls.conftest` importable because pytest prepends the rootdir to `sys.path` in the default "prepend" import mode). This is
  the key for question 1: mutmut's #486 issue (copy breaks editable installs) **does not apply** to `freedom_ls` itself; instead what matters is
  that the working directory used for the mutant run (`mutants/`) is what lands first on `sys.path`, so `mutants/conftest.py`
  and `mutants/freedom_ls/` must exist and be complete. `also_copy` has to bring the root `conftest.py`, `config/`, the rest of
  `freedom_ls/` (all apps in `INSTALLED_APPS`), `pyproject.toml` (pytest config and settings), `test_organisation/` if any
  test reads it, plus non-Python assets (templates, static, `demo_content/` for apps that need it; form_engine tests render
  templates).
- Templates and migrations matter: Django app templates live in `freedom_ls/*/templates/`; if only `.py` files are copied, template loading
  from `mutants/` would fail (`APP_DIRS`). mutmut copies the whole tree for `source_paths` (all file types) but only mutates `.py`.
  `config/settings_base.py` computes paths from `BASE_DIR` (e.g. `FLS_THEMES_DIRS`, comments L56), so `BASE_DIR` in `mutants/` is `mutants/`,
  so `themes/`, `static/`, `staticfiles`, `node_modules`, `tailwind` outputs must be copied or the theme-wiring tests will fail
  (not form_engine tests probably, but `fls_internal`-flavoured settings). This is a concrete "what breaks" list: anything under `BASE_DIR`
  outside `freedom_ls/`.
- `django-panel-framework`: a **git dependency** `django-panel-framework @ git+https://github.com/preludetech/django-panel-framework.git@v0.5.2`
  (`uv.lock` L799-801, rev `3cd1ffb...`), installed as a normal (non-editable) package in `site-packages` (module name `panel_framework`);
  form_engine does not import it. `.claude/xpkg/config.md`: repo `/home/sheena/workspace/software_factory/django-panel-framework.git`, main branch `main`,
  "Link worktree:" empty (no editable link configured at present). Per CLAUDE.md, a change to the package is done in the package worktree, never in
  site-packages; the spike changes nothing in it. For `mutants/` it does not matter *unless* `uv sync` or link tooling produces an editable
  link: then `panel_framework` would resolve via an absolute `.pth` path, which survives copying (it points outside the tree). The site-packages
  copy in this worktree's `.venv` was not found by name search (the name-glob returned none; likely the dir is `panel_framework`, not found by my glob);
  treat as unverified. Plain `uv run` from the worktree root uses the worktree `.venv`; `mutants/` must be run with that same venv (run `mutmut`
  from the worktree root, not from inside `mutants/`).
- Python is 3.13 (`requires-python >= 3.13`; run_tests/CI use 3.13), so mutmut's `sys.monitoring` line tracking (3.12+) is available. PEP 695 generics are used in
  form_engine (`def shuffle_with_locks[T](...)`, `def _drawn_units[T](...)` in `served_paper.py`): the spike should check that
  mutmut 3's libcst-based rewriting handles PEP 695 type-parameter syntax, which is a newer syntax (libcst support exists but a mutmut trampoline for
  generic functions is unproven). **A specific spike risk for `served_paper.py`**.
- `from __future__ import annotations` is used by all five core modules; `@dataclass(frozen=True, slots=True)` classes in `page_flow.py` and
  `@dataclass(frozen=True, eq=False)` `SittingPath` in `conditions.py` have methods that mutmut mutates, with `slots=True` meaning trampolined methods
  must be set at class creation (mutmut handles methods via `xǁClassǁmethod` names; slots is another possible rough edge).

## 8. `.gitignore`, dev dependency groups, coverage tooling

- `.gitignore` (84 lines): ignores `htmlcov/`, `.coverage`, `.coverage.*`, `.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/`,
  `.import_linter_cache/`, `.sdd-work/`, `.ds-work/`, `test-results/`, `qa-screenshots/`, `media/`, `staticfiles/`, `gitignore/`, `*.sarif`, and more.
  **No `mutants/` entry** and no `mutmut`/`.mutmut-cache` entry yet (grep for `mutmut|mutants` over toml/py/yml/yaml/cfg/.gitignore: none).
  Add `mutants/` (the idea says so). mutmut 3 also writes `mutants/mutmut-stats.json` and per-file `.meta` files inside `mutants/`, so one entry covers them.
- Dev dependency lists: **both** `[project.optional-dependencies] dev` and `[dependency-groups] dev` exist in `pyproject.toml` and are kept as near-duplicates
  (the group has `pyyaml>=6.0.3` the extra does not; otherwise the same ~36 entries). `uv sync --locked` is used in CI, so `uv.lock` must be updated.
  mutmut should be added as a dev dependency in the **dependency-group** `dev` (and probably the `optional-dependencies` extra as well, to keep the two in step; the duplication is a
  pre-existing convention that the implementer should keep consistent). Already present test-related deps: `pytest>=8.4.2`, `pytest-django>=4.11.1`,
  `pytest-env`, `pytest-mock`, `pytest-playwright`, `pytest-cov>=7.0.0`, `pytest-randomly>=4.1.0`, `pytest-socket>=0.7.0`, `pytest-xdist>=3.8.0`,
  `time-machine>=3.2.0`, `pytest-timeout>=2.4.0`, `pytest-split>=0.11.0`, `factory-boy`, `import-linter>=2.15`, `mypy` via `django-stubs[compatible-mypy]`, `pyright>=1.1.408`, `bandit`, `ruff`.
  mutmut 3's own deps (libcst, textual, pytest, coverage, junit-xml, setproctitle, ...) would be added; `libcst` pulls a native build in some versions. Not checked.
- Coverage tooling: `[tool.coverage.run]` (branch, parallel, relative_files, `source = ["freedom_ls"]`, omit `*/migrations/*`, `*/tests/*`, `*/conftest.py`, `manage.py`, `*/qa_helpers/*`,
  `*/dev_tools/*`), `[tool.coverage.report]`. Used with `--cov` in CI's unit jobs (`.github/workflows/tests.yml`: 6 unit groups x `-n auto --cov`, combined in the `coverage` job with
  `COVERAGE_FAIL_UNDER: 92`). `a1_coverage.pth` is in site-packages (pytest-cov / coverage subprocess hook): **a `.pth`-driven coverage subprocess hook is active in every Python
  process of the venv when `COVERAGE_PROCESS_START` is set**; mutmut's forked children and its stats run, which uses its own coverage-like tracing, should not set it. Relevant: mutmut's stats
  phase relies on `sys.monitoring` on 3.12+ and may collide with the `coverage` plugin if `--cov` is accidentally in `addopts` (it is not; `--cov` is only passed on the CI command line).
- `scripts/record_test_costs.py` (a pytest plugin, run with `-p scripts.record_test_costs`) and `scripts/rank_test_costs.py`: `rank_test_costs.py` runs
  `[sys.executable, "-m", "pytest", "-p", "scripts.record_test_costs", "-p", "no:randomly", "-n", "4", "--no-cov", "-m", "not ci_only and not weasyprint and not playwright",
  "--ignore=freedom_ls/educator_interface/tests/invariants/test_permission_matrix.py", "--ignore=tests/test_rank_test_costs.py"]`, writes `test_organisation/test_cost_ranking.md`
  (CPU seconds, wall seconds, per-area table with `freedom_ls/form_engine | 2659 | 36.6 | 3%`, per-file and top-200 per-function costs, DB setup/teardown across workers, load average and
  CPU pressure at start and end). It is the **existing tool for per-test cost** and is directly reusable to rank form_engine tests by cost to pick which tests to exclude, and as a template for the spike's
  "CPU time, wall time, load average, CPU pressure" run-conditions block (`/proc/pressure/cpu` read in `PRESSURE_PATH`). It will not be affected by `mutants/` (it runs from `REPO_ROOT`).
  `tests/test_rank_test_costs.py` tests it.
- Beyond that no mutation, Hypothesis, or `pytest-testmon`-style tooling is configured (Hypothesis is not in dev dependencies: relevant to out-of-scope item).

## 9. `faster-test-runs` spec and timings research

Under `spec_dd/1. next/` (roadmap `faster-test-runs/idea.md`, 13 sub-ideas):
- Research: `spec_dd/1. next/faster-test-runs/research_test_timings.md` (summarised above; measured 2026-11-21 on `main@9b4ecddb9`, 16-core 30 GB machine, serial, no coverage),
  `research_batch_test_load.md`, `research_finish_worktree_reruns.md`.
- Pending ideas: `faster-test-runs-2-reuse-test-database` (**not yet done**; relevant: 55-65 s DB setup per process, 3.9 s with `--no-migrations`, 4 s with a reused DB),
  `-7-claude-cloud-test-runs`, `-9-machine-wide-test-run-limit` (relevant: a machine-wide limit would also apply to mutmut runs; not yet built),
  `-11-record-failed-full-runs`, `-12-reliable-full-run-record`, `-13-checkpoint-shared-paths`.
- Done (under `spec_dd/3. done/`): `faster-test-runs-1-fast-password-hasher` (the MD5 session fixture `fast_password_hasher` in `freedom_ls/conftest.py`),
  `-3-permission-matrix-test`, `-4-playwright-tests`, `-5-full-suite-on-github-actions` (CI at `.github/workflows/tests.yml`), `-6-prune-slow-tests`
  (has `pruned_tests.md`: **tests previously pruned for speed; relevant to "deleting tests" being out of scope**), `-8-narrower-targeted-tier` (`select_tests.py`),
  `-10-rerun-only-failures-in-a-batch`.
- Key timing facts to reuse for the spike's cost model: collection of the whole suite 66 s (so any mutmut stats/clean run that collects `testpaths` pays it; restricting
  to `freedom_ls/form_engine/tests` cuts this); about 0.36 s per test average in `accounts` (294 s for 657 tests, 54 s DB setup); `transaction=True` about 1 s teardown each;
  Argon2 vs MD5 hashing (MD5 is already applied via `fast_password_hasher`, so form_engine's user-creating tests are already cheap).
- `test_organisation/test_cost_ranking.md` (2026-11-27): form_engine 2659 tests, 36.6 s summed cost, so a *full serial pass* of form_engine's tests is about 37 s of test body plus
  per-process DB setup (about 55 s) and collection of the app only. Mutants run only the tests that reach the line, so a plausible per-mutant time is well under the 37 s full pass,
  but `shuffle_with_locks` mutants will cost up to 1,400 x 0.04 s = 56 s each if every parametrised case is re-run (summed 7.8 s for `test_served_paper.py` in the ranking shows a lower per-case cost under `-n 4` with warm caches; the two sources differ by about 7x and should be reconciled by measurement).
- CI note: `.github/workflows/tests.yml` runs on push to `main` and on dispatch; jobs are `lint`, `type-check`, `unit-tests` (6 groups, 15 min cap), `playwright-tests` (2), `standalone-tests` (icons),
  `coverage`, `test-verdict`. The idea puts CI out of scope, so none of these change, but the `lint` job runs `generate_app_map.py --check`, `lint-imports` and `check_test_mirroring.py`; a committed
  `mutants/` would break them (it is gitignored, so it will not be committed).

## 10. What the spike touches, reuses, conflicts with (summary)

Touches:
- `pyproject.toml`: new `[tool.mutmut]` table, new dev dependency in both `[project.optional-dependencies].dev` and `[dependency-groups].dev` (the repo keeps both), `uv.lock` regenerated.
- `.gitignore`: add `mutants/`.
- A new `mutants/` tree at the worktree root (generated; copy of `freedom_ls/`, `config/`, root `conftest.py`, `pyproject.toml`, templates and static assets under `BASE_DIR`).
- Test fixes for real gaps in `freedom_ls/form_engine/tests/*` (per `answers.md`).

Reuses:
- `scripts/rank_test_costs.py` and `scripts/record_test_costs.py` for per-test cost ranking and run-conditions recording; `test_organisation/test_cost_ranking.md` for baseline numbers.
- `run_tests.py --capacity <MB>` for sizing the child count; the `[tool.test_tiers.memory]` values (`max_workers = 4`, `per_worker_mb = 768`).
- The existing markers (`playwright`, `ci_only`, `weasyprint`, `dev_tooling`) to build mutmut's `pytest_add_cli_args` and `pytest_add_cli_args_test_selection`.
- Existing DB naming (`test_db_mutation_testing`) and fast hasher fixture.

Conflicts / risks, ordered by likely impact:
1. **No test-DB reuse yet** (`faster-test-runs-2` pending): every process that makes the test DB pays ~55-65 s. Per-child databases (the idea's option "one database per child") would pay that per child unless built from a template database; `"TEST": {"TEMPLATE": "template0"}` is already set in settings, so a per-child clone would need a different template.
2. **`transaction=True` and migration tests** (14 non-browser tests): flush and schema migrate on the shared DB. Exclude `tests/migrations/` and the 5 other `transaction=True` tests, or run them single-child.
3. **`-m` in `addopts`** is replaced by a later `-m`; restate `not ci_only and not weasyprint and not dev_tooling and not playwright`. `pytest-randomly` should be disabled (`-p no:randomly`) for deterministic mutant runs; `--tracing`/`--screenshot` options are noise.
4. **`mutants/` is not importable without `also_copy`** of root `conftest.py`, `config/`, the other apps, templates, static, `pyproject.toml`; `BASE_DIR` becomes `mutants/`. Branch/DB naming should still resolve because `get_current_branch` walks up to the worktree's `.git`.
5. **PEP 695 generics** (`shuffle_with_locks[T]`, `_drawn_units[T]`) and **slotted frozen dataclasses** (`page_flow.CurrentPage`/`PageSubmission`) are likely trampoline rough edges.
6. **The `test_import_independence.py` subprocess probe** uses `REPO_ROOT = Path(__file__).resolve().parents[4]` and a fresh interpreter: harmless but kills no mutants and is slow; exclude.
7. **Repo scripts that `rglob`** (`generate_app_map.py`, `check_test_mirroring.py`) will see `mutants/` if it exists when they are run; add to their excludes or delete `mutants/` before committing. `ruff` honours `.gitignore`; `mypy` needs `exclude` (does not list `mutants`).
8. **Playwright**: one form_engine module (`tests/playwright/test_admin_answers_layout.py`), excluded by `-m "not playwright"`; the root conftest's `playwright` fixture handling (`del playwright`) is unaffected.
9. **`run_tests.sh` will not accept `mutmut`**, so the spike cannot go through the memory guard; the load cap has to be applied through mutmut's `--max-children` and the answers.md "about half the cores" rule, and checked by `--capacity`.
10. **16 cores, shared machine**: the ranking was run at `-n 4`; the idea's "half the cores" cap (8) is twice that, so Postgres connection count (each child one connection; `application_name` is `pytest:-:<db>` for all children) and `max_connections` of the dev Postgres should be checked.

## Sources (files read)

- `spec_dd/2. in progress/mutation-testing/idea.md`, `answers.md`, `research_mutation_testing.md` (first 60 lines)
- `pyproject.toml`, `.gitignore`, `uv.lock` (lines 799-801, 1127-1129), `.github/workflows/tests.yml`, `.pre-commit-config.yaml` (grep), `.claude/xpkg/config.md`
- `conftest.py`, `freedom_ls/conftest.py`, `freedom_ls/tests/site_context.py`, `config/settings_dev.py` L85-172, `freedom_ls/base/git_utils.py::branch_to_db_name`
- `.claude/ds/scripts/run_tests.sh`, `claude_plugins/django-stack/scripts/run_tests.py`
- `freedom_ls/form_engine/*.py` (greps), `freedom_ls/form_engine/tests/**` (greps), `tests/invariants/test_import_independence.py`
- `freedom_ls/base/tests/invariants/test_panel_action_placement.py`
- `scripts/rank_test_costs.py` (first 60 lines), `test_organisation/test_cost_ranking.md` (first 40 lines), `test_organisation/mirroring_exemptions.txt` (grep), `test_organisation/import_contracts.toml` (grep)
- `spec_dd/1. next/faster-test-runs/research_test_timings.md`, `spec_dd/1. next/faster-test-runs-2-reuse-test-database/idea.md`

status: ok
