# Research: codebase (update_content_from_repos-1-repo-ownership)

Question: what in the existing codebase does this work touch, reuse or conflict with?

Verified against the worktree at HEAD `8b559d8c8`. All paths are relative to the worktree root. Line
numbers are of that tree. The parent research (`research_content_save.md`,
`research_platform_hooks.md`) is not repeated; where I checked a claim of theirs it is marked
"verified" or "corrected".

## 0. Findings that change the spec

1. **Vocabulary clash on "content repo".** The code and docs already use "content repo" / "content
   repository" for the whole git repository, and "source path" for a directory given to
   `content_save`. `ContentSaveSource.repo_path` (`freedom_ls/content_engine/models/content_saves.py:32`)
   and `SourceCommit.repo_path` (`content_save.py:2002`) mean "the source path relative to its git
   repo root". `check_committed` (`content_save.py:2361`) docstring says "Each content repo root's
   `.fls-content.yaml`". `docs/product/content-editing-workflow.md` lines 12, 30, 51 say "content
   repo(sitory)" for the git repo. The new model is a registered record of such a repo, so the name
   is compatible, but the spec must say once that **content repo** (the model) means the registered
   repo and must keep **source path** for the directory. `domain-glossary` has no entry for content
   repo, source or save (checked: only **live**, **retired**, `FormQuestionVersion`/`source_commit`
   rows are near it, `SKILL.md:299-300`, `:147`). The spec should add glossary rows: **content repo**,
   **owner** (the content repo that last saved a row), **content save** (`ContentSave`). Avoid "source"
   for the model (taken by `ContentSaveSource`, `_ParsedSource`, `SourceCommit`).
2. **The idea's "never renders the stored value" is not what `WebhookSecretForm` does.**
   `freedom_ls/webhooks/forms.py:181-184` uses `PasswordInput(render_value=True)` on edit, which puts
   the (decrypted) value into the page HTML. The admin's `masked_value`
   (`freedom_ls/webhooks/admin.py:276-281`) also shows the last four characters of the plaintext. Do
   not copy either. A token form needs `render_value=False`, a "leave blank to keep" `clean_` method
   (that part of `clean_encrypted_value`, `forms.py:190-195`, is reusable) and no tail display (or
   only "set / not set").
3. **`on_delete=PROTECT` on an owner FK blocks deletion for retired rows too**, but the recorded
   answer says deletion is refused only while *live* rows are owned (answers.md Q2). A plain
   `PROTECT` column (or a PROTECT FK in an ownership table) refuses on retired rows as well, and the
   Django admin's protected-objects page would list every owned row across 12 models. The spec has to
   pick: (a) `SET_NULL` plus an explicit live-row check in the admin delete path
   (`has_delete_permission` / `delete_model` / `delete_queryset` on the new `SiteAwareModelAdmin`
   subclass, with a message naming counts per model), or (b) ownership rows `CASCADE`, with the same
   live-row check. Either way the check is code, not the FK. `ContentSave.content_repo` is
   `SET_NULL, null=True` (history keeps the save, loses the link), matching the answer.
4. **Layering decides column vs table (section 4).** `form_engine` imports nothing from
   `content_engine` (grep of `form_engine/models.py` for `content_engine`: no match);
   `content_engine` depends on `form_engine` (`content_engine/migrations/0002_course_application_form.py:11`,
   `0012_...:11`, `content_save.py:113-123`). An owner FK on `Form`, `FormPage`, `FormContent`,
   `FormQuestion`, `QuestionOption` pointing at a `content_engine` model makes `form_engine`
   depend on `content_engine`, a circular app dependency.
5. **Content is deliberately not in the admin today.** `freedom_ls/content_engine/` has no
   `admin.py` (glob: none). `docs/product/admin-interface.md:10` and the section "Content and Forms
   Are Not in the Admin" (`:133-137`) say so, and say the admin protects rows from deletion. The new
   `ContentRepo` admin is the first content_engine admin; those two places need an explicit
   exception, and `docs/product/security-and-data-handling.md:175` ("Webhook secrets only ... the
   only application-level encryption at rest") needs the content repo token added.
6. **A second, narrower sweep exists beside `_retire_missing`.** `_refuse_course_retire`
   (`content_save.py:1599-1613`) reads `Course._base_manager.filter(site=site, retired_at__isnull=True)`
   against the parsed course uuids. The backstop after the sweep (`:2181-2182`) reads
   `ledger.retired[Course]`, so it follows `_retire_missing` for free once that is scoped.
   Only the pre-check at `:1608` needs the owner filter.

## 1. The save pipeline: concrete seams

File: `freedom_ls/content_engine/management/commands/content_save.py` (2601 lines). The module is
both the Click command and the library (`save_content_to_db` is called directly by tests,
`freedom_ls/tests/demo_content_fixtures.py`, `freedom_ls/course_access/tests/test_loader.py`,
`dev_tools` and downstream projects; 21 references in the module, ~265 in the main test file).

| Symbol | Line | What it does today | Change this spec needs |
| --- | --- | --- | --- |
| `RETIRABLE_MODELS` | 130-143 | 12 models: Course, CoursePart, Topic, Activity, Article, Form, FormPage, FormContent, FormQuestion, QuestionOption, CourseCategory, File. Order drives the count line. | Unchanged; ownership covers exactly this tuple. |
| `_key_field` / `_row_key` | 146-154 | `file_path` for `File`, else `pk`. | Reuse. A `File`'s identity in `ledger.seen` is the relative path, not its pk. |
| `_RunLedger` | 157-180 | `seen`, `retired`, `retired_before`, `question_versions`. `saw(row)` adds `_row_key`. | Owner claim reads `ledger.seen` after the writes (see 2). |
| `_retire_count_line` | 192-214 | Loops `RETIRABLE_MODELS`. | Unchanged. |
| `_courses_with_retirement_changes` | 236-249 | Reads `ledger.retired` / `ledger.unretired`. | Unchanged; scoped automatically. |
| `save_with_uuid` | 430-523 | `update_or_create(id=uuid, site=site, defaults=fields)` at `:509`, else `create(...)` at `:513`; sets `retired_at=None` in `fields` (`:480`); validates every key of `fields` is a model field (`:488-501`); a second `instance.save()` for markdown at `:519`. | Where an owner *column* would be written (via `extra_fields`/`fields`). No pre-write ownership check exists. A uuid held by another repo on the same site is overwritten silently by `update_or_create`. |
| `save_file_to_db` | 1427-1526 | `File.objects.get_or_create(site, file_path, defaults=...)` at `:1449`; on update sets fields and `retired_at=None` (`:1468`); `file_obj.file.save(..., save=True)` at `:1502`/`:1505`. | `File` identity is `(site, file_path)` (`unique_file_path_per_site`, `files.py:73-75`). A different repo's file at the same path is silently overwritten (and its storage object deleted, `:1497`/`:1499`). A pre-write refusal must run before this function, because storage is written inside it. |
| `_refuse_relative_path_collisions` | 1559-1583 | Refuses two source paths of the *same run* holding the same relative path. Names both source paths. | Does not see rows from earlier runs or other repos. The cross-repo File refusal is a sibling, reading the DB. Reuse its message shape (`_refusal`, `:2205`). |
| `_refuse_course_retire` | 1599-1613 | Live courses of the site not in the parsed uuids. | Add the owner filter for a repo-scoped save. |
| `_write_source` | 1623-1994 | Writes files then content; calls `ledger.saw` at: File `:1643` (path added directly to `ledger.seen[File]`, not via `saw`), categories `:1677`, topics `:1683`, activities `:1692`, articles `:1700`, courses `:1716`, parts `:1725`, forms `:1735`, form pages `:1776`, form content `:1802`, questions `:1820` and options `:1822`. | One `saw` per retirable row. The ledger already lists every row written. |
| `_retire_missing` | 2079-2089 | Per model: `live = model._base_manager.filter(site=site, retired_at__isnull=True)`; `exclude(<key>__in=ledger.seen[model])`; bulk `update(retired_at, updated_at)`. | Add the owner filter to `live`. |
| `_write_sources` | 2093-2202 | `@transaction.atomic`. Resolves `Site` (`:2104`), parses all sources, runs the placement refusals (`:2115-2137`), `_refuse_course_retire` (`:2138-2140`), snapshots `ledger.retired_before` site-wide (`:2146-2153`), writes sources, `_retire_missing` (`:2178`), course backstop (`:2181`), `course_retirement_changed` signals, then `ContentSave` + `ContentSaveSource.bulk_create` (`:2189-2200`) only when `source_commits is not None`. | The one function that gains a `content_repo` parameter. `retired_before` is only compared with `ledger.seen` (`unretired`, `:178-180`), so leaving it site-wide is harmless (rows not seen are never in the intersection). |
| `save_content_to_db` | 2031-2076 | Public wrapper, keyword-only `generate_uuids`, `source_commits`, `retire_missing`, `allow_course_retire`. Prints retire count only when `retire_missing`. | Add keyword `content_repo: ContentRepo | None = None`. Default keeps every existing caller unchanged. |
| `command` (Click) | 2543-2600 | Options `--generate-uuids`, `--allow-course-retire`; hard-codes `retire_missing=True` (`:2598`); `source_commits` always passed (`:2597`), so a command run always writes a `ContentSave`. | Add the new option (name TBD, e.g. `--content-repo NAME`), a parameter on `command`, and the lookup of the repo by `(site, name)` with a `CommandError` through `_refusal` when absent. The docstring (`:2564-2577`) says "Content the site holds ... is retired"; it needs the scoped wording. |

`content_save` also exposes `check_source_paths` (`:2451`), `check_committed` (`:2361`),
`check_has_content` (`:2512`): the new option does not change them. Per answers.md Q3 the path is the
content directory itself and `ContentRepo.content_path` is **not** applied by the command, so nothing
here needs to resolve a sub-path (that arrives in spec 2 where a clone happens).

Multiple source paths with one repo: the command accepts several paths as one save (`paths` is
`nargs=-1`, `:2544`; `_write_sources` loops `:2165`). The idea says "a checkout"; the spec should say
whether `--content-repo` with more than one path is allowed (nothing in the code prevents it, and
all rows get the one owner) or refused.

### Every site that writes a retirable row

All writes go through two functions plus two post-writes, so ownership has few places to be set:

- `save_with_uuid` (called from `save_topic :628`, `save_activity :648`, `save_article :718`,
  `save_course_categories :739`, `save_course :901`, `save_course_part :994`, `save_form :1011`,
  `save_form_page :1059`, `save_form_content :1082`, `save_form_question :1116`, and the option
  save at `:1135`). 12 call sites would each need an owner argument if the owner were threaded;
  `_write_source` (`:1623`) is the only caller of those `save_*` functions.
- `save_file_to_db` (`:1427`), called only at `:1644`.
- Non-retirable rows that follow a content row and carry no ownership: `ContentCollectionItem`
  (`:1909`), `CoursePartChildDueDate` (`:1979`), `CourseReferencePart` (`:1321`),
  `FormQuestionTopic`/`FormQuestionCoursePart` (`:1247`), `SavedQuestionVersion`
  (`save_question_version`). They are not in `RETIRABLE_MODELS` and have no `retired_at`; the idea
  does not give them owners. Note for the spec: a repo-scoped save still rewrites placements
  (`sync_reference_parts :1292`, the `.delete()` at `:1986-1992`) of any course it saves. Cross-repo
  references are out of scope, so this is fine, but a course in repo A listing a part owned by repo B
  would be refused by the cross-repo write refusal (`content_by_path` only holds this run's rows, so
  it fails earlier with "child not loaded", `:1931`).
- Outside the pipeline: `dev_tools/management/commands/danger_content_delete.py:128-138` deletes all
  content rows (with `.objects.all().delete()`); an ownership table keyed by pk needs to be cleared
  there too, a column needs nothing. Factories (`content_engine/factories.py`) build rows with no
  owner, which is exactly the "existing rows start with no owner" state, so no factory change is
  needed unless tests want an owner trait.

**Recommended hook shape (derived from the above):** do not thread an owner through `save_*`.
Instead (a) a pre-write function `_refuse_foreign_owned(site, repo, sources)` next to
`_refuse_course_retire` (called at `:2138-2140`, before any storage write), built from the parsed
uuids (`item.uuid`, option uuids, category entry uuids, `source.all_files` relative paths for
`File`, as `missing_uuids :2243` and `_refuse_course_retire` already enumerate); and (b) a post-write
`_claim_rows(site, repo, ledger)` right before `_retire_missing` (`:2177`) that sets the owner for
every key in `ledger.seen`. Everything that can be refused is refused before the first write, in the
same style as `_refuse_missing_uuids` (`:2273`), listing every clash (row, kind, owner name) in one
`_refusal(...)`. A run with `--generate-uuids` has uuid-less items with nothing to clash; a uuid
generated on the fly is new, so it cannot be owned.

Open point the spec must settle: a *retired* row still has an owner. Another repo supplying its uuid
or file path: refuse (the idea says "owns"), or allow because it is retired? The row's owner is
"the repo that last saved it", so a retired row stays attributed; the idea's own wording points to
refuse. Also `_refuse_slug_collisions` (`:690-706`) and `_refuse_category_slug_collisions`
(`:657-687`) already refuse a different row holding a slug and name its uuid; with ownership they could
also name the owning repo (nice-to-have, not requested). Course slugs: `reserved_course_slugs`
(`:2159-2164`) is per-run.

## 2. Models: where the owner would live

- `RETIRABLE_MODELS` (12) split across two apps and three definitions of `retired_at`:
  - `BaseContent` (`freedom_ls/content_base/models.py:45-78`, abstract, in `INSTALLED_APPS`
    `config/settings_base.py:132`, no migrations) defines `retired_at` once for: `Course`,
    `CourseCategory`, `CoursePart`, `Topic`, `Activity`, `Article`, `Form`, `FormPage`, `FormContent`,
    `FormQuestion` (10 models, via `TitledContent`/`MarkdownContent`).
  - `QuestionOption` (`freedom_ls/form_engine/models.py:510-552`) and `File`
    (`freedom_ls/content_engine/models/files.py:31-83`) each repeat `retired_at` by hand, with their
    own `RetirableManager` (`content_base/models.py:22`).
- Primary keys: `SiteAwareModel.id` is a `UUIDField` pk (`site_aware_models/models.py:166-167`) for all 12,
  `File` included. So `(model, pk)` identifies any row; `ledger.seen[File]` is the odd one (path),
  and `ledger.retired[model]` is already a set of pks for every model (`:2089`).
- Migrations (latest: `content_engine/migrations/0022_...`, `form_engine/migrations/0033_...`):
  - **Owner column:** 1 new migration in `content_base`? No: `content_base` has no migrations, so a
    field added to abstract `BaseContent` produces one `AddField` per concrete model in the apps that
    own them: 7 in `content_engine` (Course, CourseCategory, CoursePart, Topic, Activity, Article,
    File), 5 in `form_engine` (Form, FormPage, FormContent, FormQuestion, QuestionOption) = 12
    `AddField`, 2 migrations, plus the `ContentRepo` model migration and `ContentSave.content_repo`
    (content_engine). The `form_engine` migration depends on `freedom_ls_content_engine`, whose
    `0002_course_application_form` already depends on `freedom_ls_form_engine`: circular app
    dependency (works only by migration-graph luck, and is a layering break). `makemigrations`
    must also be re-run for downstream projects that subclass `BaseContent`: any extension model
    gets the column, which is a breaking schema change for them.
  - **Ownership table:** 1 migration in `content_engine` (create `ContentRepo`, the ownership model,
    `ContentSave.content_repo`). No change to `form_engine` or `content_base`, no downstream impact.
- Queries, column: `_retire_missing` `live.filter(content_repo=repo)` (one extra `WHERE`, indexable);
  `_refuse_course_retire` the same; owner checks are `filter(pk__in=...)` per model. Writes: owner is
  a normal field in `fields` (so `save_with_uuid` validation at `:488-501` passes), but a whole-site
  save must *not* write it (answers.md Q1): `update_or_create(defaults=fields)` simply omits it, which
  preserves the owner. A new row from a whole-site save gets null.
- Queries, table (one row per `(site, model, row pk)` with a `content_repo` FK; keyed by pk, so
  `File` works once the row exists, `:1449`): `_retire_missing` becomes
  `live.filter(pk__in=Ownership.filter(site, model_label, repo).values("row_id"))`, i.e. a
  subquery per model (12 per run). `File` already needs path→pk for the claim step because
  `ledger.seen[File]` holds paths. There are no FKs from the ownership table to the 12 models, so
  deletion of a row (e.g. `danger_content_delete`) leaves orphans unless cleaned; a
  `GenericForeignKey` or `model` + `row_id` pair has no integrity. Unique constraint
  `(site, model, row_id)` gives "one owner per row". "Claim" = `update_or_create`, "retire only own
  rows" is the join above. Whole-site save: writes nothing to the table (Q1) with no special case.
- Fit with the actual code: the column puts the filter in two existing queries and costs a 12-table
  schema change across two apps plus the layering break; the table costs one new model, a subquery,
  and a claim/orphan story, and keeps `form_engine` and `content_base` untouched. Because the
  recommended hook shape (section 1) already centralises the claim (`ledger.seen` after writes) and
  the refusal (before writes), the table approach adds no extra call sites. The one thing a column
  gives for free is `on_delete` integrity and a `list_filter` on any future content admin. The deletion
  rule in finding 3 is code either way. **Researcher's lean: the table**, with the
  decision left to the spec author because the idea marks it open and a hybrid (the table but with a
  `SET_NULL`-style FK to `ContentRepo` and an explicit "live owned rows" count helper) is also
  possible. If the spec chooses the column, it must name where `ContentRepo` lives so
  `form_engine` does not import `content_engine` (e.g. put `ContentRepo` in `content_base`, which
  has no migrations today, so that becomes its first, or reference it by string and accept the
  app cycle).

## 3. `ContentSave` / `ContentSaveSource`

`freedom_ls/content_engine/models/content_saves.py` (46 lines): `ContentSave(SiteAwareModel)` has
`saved_at`, `generate_uuids` only. `ContentSaveSource` has `content_save` FK with `on_delete=PROTECT`
(`:26-28`), `order`, `repo_path`, `commit` and a unique constraint `(content_save, order)`.
Created at `content_save.py:2189-2200`, only when `source_commits is not None`. Add
`content_repo = ForeignKey(ContentRepo, null=True, blank=True, on_delete=SET_NULL, related_name=...)`
(next migration is `content_engine/0023_...`). `repo_path` is unrelated to the new model despite the
name (see 0.1).

Other references to update: `content_engine/models/__init__.py` (exports), `factories.py:157-175`
(`ContentSaveFactory` has no repo; add a `ContentRepoFactory` on `SiteAwareFactory`),
`tests/models/test_content_saves.py`, `tests/demo_content/test_content_save_command.py`,
`test_content_save.py` (10 references). No admin and no view reads `ContentSave` today; the docs say
"No screen shows this record yet" (`docs/user_manual/reference/about-loading-course-content.md:88`).

## 4. Existing patterns to reuse

- **`SiteAwareModelAdmin`** (`freedom_ls/site_aware_models/admin.py:26-32`): unfold `ModelAdmin`
  with `exclude = ["site"]`. Reference subclass: `WebhookSecretAdmin`
  (`freedom_ls/webhooks/admin.py:269-281`), registered with `@admin.register`. The admin does not
  set `site` itself: `SiteAwareModelBase` (`site_aware_models/models.py:132`) fills it (verify in
  `models.py` when writing the plan). Validation of `(site, name)` uniqueness while cleaning needs
  `ConstraintValidationFormMixin` (`site_aware_models/forms.py:25`), as `WebhookSecretForm` does
  (`webhooks/forms.py:164-195`, `site` un-excluded from validation). Copy that pairing, then fix
  the `render_value` problem (0.2).
- **`EncryptedTextField` / `SALT_KEY`**: package `django-fernet-encrypted-fields>=0.3.1`
  (`pyproject.toml:24`; import `from encrypted_fields.fields import EncryptedTextField`, mypy
  override `pyproject.toml:426`). Only user today: `WebhookSecret.encrypted_value`
  (`freedom_ls/webhooks/models.py:434`, migration `webhooks/migrations/0001_initial.py:83`). Keying:
  `config/settings_base.py:687-703` (comment block + `SALT_KEY = _webhook_salt`, dev fallback salt
  from a hardcoded string, env `WEBHOOK_ENCRYPTION_SALT`); prod fail-fast
  `config/settings_prod.py:61` via `fls_defaults.require_webhook_encryption_salt()`, tested in
  `freedom_ls/deployment/tests/test_settings_defaults.py:55-313`. Key derivation uses
  `SECRET_KEY` + `SALT_KEY`, rotation via `SECRET_KEY_FALLBACKS`. The setting names say "webhook";
  the reuse needs no new setting, but the spec should state that the token shares the webhook salt
  (and is lost together with it on rotation). `EncryptedTextField` returns decrypted `str`; leaving
  the form field blank on edit must keep the stored value (see `clean_encrypted_value`,
  `webhooks/forms.py:190-195`).
- **`on_delete=PROTECT` patterns** (grep of `models*.py`): `ContentSaveSource.content_save`
  (`content_saves.py:26`), `FormQuestionVersion.question` (`form_engine/models.py:604-606`),
  `FormProgress.form` (`:896`), `FormQuestion` FKs on answers (`:1671`, `:1708`),
  `audit_log/models.py:86,98`, `course_applications/models.py:160`, `hr_attributes/models.py:87,107,127,152,159`.
  None blocks conditionally on a live/retired column; the "refused while live rows owned" rule is
  new code. The docs note that these protections show in the admin
  (`docs/product/admin-interface.md:137`), the style to follow in the refusal text.
- **Refusal style**: `_refusal(headline, groups, fix, limit=)` (`content_save.py:2205-2224`) with
  `❌` headline, grouped lines, fix last; tests assert on it. Use it for the cross-repo refusal and for
  the unknown-repo error.
- **`SiteAwareManager` / `_base_manager`**: the save pipeline reads with `model._base_manager` and an
  explicit `site` because it runs with no request (`content_save.py:226`, `:698`, `:1169` comment).
  Any new query on the owner must do the same, and filter on `site` explicitly.

## 5. Tests and fixtures to build on

- `freedom_ls/content_engine/tests/management/commands/test_content_save.py` (7000+ lines):
  - `_save_from_repos(site, *paths)` (`:5454`): `call_command("content_save", *paths, site.name, "--traceback")`
    after `drop_ambient_request()`; add the new option here for the repo-scoped tests.
  - `_commit_tree(directory, files)` (`:5343`) builds a committed dulwich repo; `_topic_text`
    (`:5449`); `test_three_source_paths_load_as_one_save` (`:5460`); `test_the_same_relative_path_in_two_paths_is_refused_naming_both`
    (`:5571`) is the model for the cross-repo File refusal test.
  - `_write_source_with_one_of_each(root, **page_flags)` (`:6464-6501`): one row of every
    retirable model; with `REMOVALS`/`REMOVAL_CASES` (`:6523-6560`) parametrised over all 12 models. The
    ownership tests (every model gets the owner; the sweep retires only the repo's own missing rows)
    should reuse this parametrisation. Retirement tests: `:6565-6680`; course guard `:6702-6790`;
    count line `:6794-6885`.
  - Fixtures: `site`, `mock_site_context` (from `conftest.py`), `time_machine` for
    `RETIRED_AT_RUN`.
- `freedom_ls/tests/git_repos.py`: `init_repo`, `commit_all`, `committed_content_repo` fixture
  (one committed topic, uuid `TOPIC_UUID`), `add_linked_worktree`, `detach_head`,
  `add_committed_submodule`; dulwich only, no `git` binary. Enough for two-repo scenarios; nothing
  to add unless tests want a helper that builds a second repo with an overlapping `images/a.png`.
- Other test files that touch the pipeline: `content_engine/tests/models/test_content_saves.py`,
  `tests/demo_content/test_content_save_command.py`, `tests/test_signals.py`,
  `dev_tools/tests/test_danger_content_delete.py`.
- Admin tests for a similar model: `site_aware_models/tests/test_admin.py` (the `ReadOnlyAdminMixin`
  tests, `:139`) and `webhooks` tests for the secret admin (not read; the plan should locate them).

## 6. Docs to update

- `docs/user_manual/reference/about-loading-course-content.md` (frontmatter `source_files`,
  `captured: 13364ba2a`): lines 38-42 ("Everything loads at once", "The files are the whole site");
  the input table `:55-60` (add the new option); section "One load covers the whole site"
  `:113-119`; the step list `:141-146`; `:226-227` ("check you gave every folder the site loads
  from"). Say that a save as a content repo retires only that repo's content and that an unowned row
  is never retired by it. The `source_files` list will need `freedom_ls/content_engine/models/...`
  and the admin file.
- `docs/product/content-editing-workflow.md` (lines 12, 30, 51 use "content repo(sitory)"),
  `docs/product/admin-interface.md:10,133-137`, `docs/product/security-and-data-handling.md:175`.
- `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`: add content repo, owner, content save.
- `.claude` memory file `reference_demo_content_loader.md` mentions `save_content_to_db`; no action.

## 7. Conflicts and risks, in one list

1. Circular app dependency if the owner is a column on `form_engine` models (0.4, section 2).
2. `PROTECT` vs "refuse only while live rows are owned" (0.3).
3. Credential form: copying `WebhookSecretForm` renders the stored token (0.2).
4. `ledger.seen[File]` holds a path, other models a pk (`:1643`, `:146-154`): the claim step and the
   `File` refusal need path to pk.
5. The cross-repo refusal must run before `save_file_to_db` (storage writes are outside the DB
   transaction, as the comment at `:2111-2114` already says for placement errors).
6. `save_content_to_db` is public API for downstream projects: the new keyword must default to `None`
   and leave behaviour identical (idea requirement; the existing `retire_missing=False` default and
   the command's hard-coded `retire_missing=True` at `:2598` stay).
7. `_write_sources` is `@transaction.atomic` (`:2092`): ownership claims and the `ContentSave` row
   roll back with a failed run (the course backstop at `:2181` raising `CommandError` rolls back
   claims too). Good, but the claim must happen inside that function.
8. Existing rows with no owner plus a repo-scoped save: the claim sets the owner on rows it writes
   including previously unowned ones (the idea says "A repo claims the rows it saves"). A repo's first
   save therefore cannot retire the unowned remainder. `_refuse_course_retire` with a repo counts only
   its own courses, so an unowned legacy course is never flagged either.
9. Uniqueness: `(site, name)` constraint for `ContentRepo` with the `unique_*_per_site` constraint
   naming style used elsewhere (`unique_article_slug_per_site`, `articles.py:92`).

status: ok
reason: all requested areas read and verified against the worktree; the column-vs-table decision is weighed and left to the spec author (lean: ownership table)
