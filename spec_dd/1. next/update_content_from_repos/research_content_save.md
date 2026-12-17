# Research: how a content save works today, and what multi-repo saving needs

Scope: read-only. Code under `freedom_ls/content_engine/` unless noted. Written for cutting `idea.md`.

## 1. The command today

`content_save` (`management/commands/content_save.py`; `common.py` is empty, `content_validate.py` is a 12-line wrapper):

- `content_save PATH [PATH ...] SITE_NAME [--generate-uuids] [--allow-course-retire]`.
- The site is chosen by `Site.objects.get(name=site_name)` inside `_write_sources`. Site name only, no id or domain.
- Each PATH is a directory (or file) inside a git repo. Layout is free-form: every file under it is read (`get_all_files`). `.md`, `.yaml` and `.yml` are content (`CONTENT_SUFFIXES`). Everything else is a `File` (image, audio, doc).
  - Names starting `_` or `.` are skipped.
  - `.fls-content.yaml` at the repo root holds an `ignore:` list (`ignore_list.py`).
  - Course, part, topic and form structure comes from `children:` lists and folder auto-discovery (`collection_children`).
- Identity:
  - Content rows are identified by the `uuid` in front matter (or the YAML section). Rows are `update_or_create(id=uuid, site=site)` in `save_with_uuid`.
  - Slug and path are not identity. Slugs are derived from the title (a course slug may be authored) and are unique per site. A clash with a different row is refused by `_refuse_slug_collisions`, retired rows included.
  - `file_path` is stored on rows, relative to the source path.
  - `File` rows are the exception: identity is `(site, file_path)` (`unique_file_path_per_site`), found by `get_or_create` in `save_file_to_db`.
  - A file with no uuid is refused unless `--generate-uuids`. With the flag, the command writes the uuid, a course slug and category/option uuids into the working tree, which must then be committed.
- Preconditions (`command`): `check_source_paths` (exists, no duplicates or nesting, ignore list valid), `check_committed` (each path in a git repo, HEAD readable, no submodules, no uncommitted/staged/untracked files, skipped when `settings.DEBUG`), `check_has_content`, then `validate()` per path. All of this runs before any write. `_write_sources` re-runs the placement checks, `_refuse_relative_path_collisions` (two paths in one run holding the same relative file path) and `_refuse_missing_uuids`.
- Transaction: `_write_sources` is `@transaction.atomic`. All paths in one run are written as one save. Any failure rolls back every row. Note: the command itself calls `save_content_to_db` with `retire_missing=True` always.
- Record: a successful run with `source_commits` writes `ContentSave(site, saved_at, generate_uuids)` plus one `ContentSaveSource(order, repo_path, commit)` per path (`models/content_saves.py`). `repo_path` is the path relative to the repo root. The repo itself is not recorded (no URL or name). Nothing outside tests reads these models, and no screen shows them.

## 2. What happens to content absent from the tree

Retire, never delete (`retired_at` column on `RETIRABLE_MODELS`: Course, CoursePart, Topic, Activity, Article, Form, FormPage, FormContent, FormQuestion, QuestionOption, CourseCategory, File).

- `_retire_missing(site, ledger, run_time)` takes every live row of the SITE (`model._base_manager.filter(site=site, retired_at__isnull=True)`) not in `ledger.seen` and sets `retired_at`.
- Scope is the whole site, not the course or the tree. Any run with `retire_missing=True` (the command always) retires every other repo's content on that site.
- `docs/user_manual/reference/about-loading-course-content.md` states this: "One load covers the whole site... Give every folder your site loads from in each run." Today's only multi-repo mechanism is passing several paths to one run.
- Guard: `_refuse_course_retire` aborts, naming the courses, if a live course of the site is in no path (bypass with `--allow-course-retire`). It is a partial safety net for the multi-repo case. It does not cover topics, forms, questions, articles, files and the rest.
- A row returning to the source is un-retired (`retired_at=None` written by `save_with_uuid` and `save_file_to_db`). Counts are printed as `Retired: N (...). Un-retired: N.`
- Hard deletes in a save (all scoped to what a loaded course or part names, not to absence): `CourseReferencePart` rows a loaded course no longer lists (`sync_reference_parts`), `FormQuestionTopic` and `FormQuestionCoursePart` rows (`replace_question_sections`), the placement of a part moved to `reference:` (`remove_part_placement`, with its deadline overrides and extensions via `part_placement_removed`), and stale `CoursePartChildDueDate` rows for loaded courses. `mark_dropped_questions` sets `dropped_from_source_at` on questions of loaded forms only, so it is per-form and safe across repos.
- Signals, all sent inside the save's transaction (`signals.py`):
  - `collection_items_synced`: `deadlines/signals.py` moves due dates with a moved child.
  - `part_placement_removed`: `deadlines/signals.py` and `learner_progress/signals.py`.
  - `course_retirement_changed`, once per course whose tree had a retire or un-retire: `learner_progress/signals.py` recomputes progress.
  - `form_questions_dropped`: `revision/signals.py`.
  - A receiver that raises rolls the save back.
  - Retire-driven signal work scales with retired rows. A wrongly retired repo is therefore also a bulk progress recompute plus a reverse on the next save.

## 3. Provenance: any source/origin field?

None on content rows. `file_path` is relative to the source path root, so two repos' rows are indistinguishable by path. `ContentSaveSource.repo_path` and `commit` exist, but only as history per save, with no repo identity, and not linked to rows.

Smallest way to scope "absent means removed" to one repo:

1. A repo identity (the idea's site-scoped content repo model, or just a stable slug/FK).
2. Add a nullable FK or key `content_repo` on the 12 retirable models, set by every save from that run's repo. This is the invasive part: 12 models plus migrations plus a backfill. All existing rows get null.
3. Make `_retire_missing` filter `content_repo=<this repo>`, plus rows with null (legacy) only for the first save that claims them, or only when explicitly adopted. Leave `ledger.seen` as is.
4. Cheaper alternative without schema change on 12 tables: an ownership table (`content_repo`, model label, row id), or retire by a seen-set derived from `ContentSave` history, e.g. only rows whose last save's source was this repo. Both need row-to-save linkage, which does not exist. A single table keyed by row uuid (+ `File` path) with a repo FK is probably the least invasive; it avoids touching the 12 models but needs joins in `_retire_missing`.
5. Alternative with no data change: keep "one run = the whole site" and have the new service always pass ALL the site's configured repos (clone/pull each, one save). This is safe and needs no schema work, but each deploy of one repo re-reads and re-writes all repos (see section 6), and it cannot do "deploy to staging only for repo A". It avoids retiring but is not "per-repo update".
6. `retire_missing=False` already exists as a parameter of `save_content_to_db` (not exposed by the command). A repo-scoped save could use it and skip retirement. That never retires anything (removed content stays live), so it is only a stopgap.

Collisions that go beyond retirement when two repos share a site:
- `File` identity is `(site, file_path)`. Repo B with `images/a.png` silently overwrites repo A's row and stored file (`_refuse_relative_path_collisions` only checks within one run). Template tags look files up by relative path alone, per site. Needs either a repo prefix or a refusal across repos.
- Course/article/category slugs are unique per site. Cross-repo clashes are refused today only if the other row already exists (works across runs too, since it reads the DB).
- Cross-repo references: course `children:`, `reference:`, form `sections:` and `application_form` resolve by path inside the loaded tree (`validate_children_lists`, `validate_reference_lists`, `content_by_path`). A course in repo A cannot name a part in repo B in a separate run. `organisations`/`shared_with` and `dashboard_category` resolve against the DB by slug, so they work across runs (categories must be saved first).
- `CourseCategory`s come from a `COURSE_CATEGORIES` document in one repo. A course in repo B naming a category from repo A works only if A was saved first.

Different sites: no issue. Every query is `site=site` and the retire sweep is per-site, so a repo per site is already isolated. Only the `Site.objects.get(name=...)` lookup is exposed. Same repo to two sites (staging/prod are normally separate deployments, not sites) works as two runs.

## 4. Media/files

- Non-content files become `File` rows (`models/files.py`) with a `FileField` on the storage alias `CONTENT_MEDIA_STORAGE_ALIAS` (default `course_media`, `config/settings_base.py`). The object key is `content_engine/{stem}{pk}{ext}`.
- Images are re-encoded to WebP by `ImageCache`. The cache lives in the source tree in `_optimised/` with manifests, and the save WRITES those cache files into the repo working tree (and prints "Commit them alongside the content change"). A server-side checkout that does a save would produce an untracked/modified `_optimised/` dir that makes the next `check_committed` refuse, unless the cache is committed upstream or the clone is thrown away or reset each time.
- Storage writes are not transactional. A rollback leaves uploaded objects behind (comment in `save_file_to_db`). A replaced object is deleted on commit via `transaction.on_commit` when its key changes, or inline when it is the same key.
- Audio duration is read with mutagen on every save.

## 5. Dulwich

`dulwich>=0.24.0` (pyproject) is used in `freedom_ls/base/git_utils.py` only, and in tests (`freedom_ls/tests/git_repos.py`, `base/tests/test_git_utils.py`). Used by the save safety spec (done: `spec_dd/3. done/..._content-save-safety`) for read-only checks: `find_repo_root`, `uncommitted_paths` (porcelain.status), `tracked_files`, `submodule_paths`, `head_commit_of`. No clone, fetch or pull code exists. dulwich supports `porcelain.clone/fetch/pull` (pure Python, no `git` binary), but that is unbuilt and untested here. Auth for private GitHub repos (token/deploy key) is entirely new. The branch helpers in `git_utils` (`get_current_branch`, `branch_to_db_name`) are for dev DB naming and unrelated.

## 6. Cost and safety while learners use the site

- Heavy: yes, proportional to the whole tree, every time.
  - The CPU/IO cost is per-file parse + validate (validate runs once per path in the command and the placement checks again in `_write_sources`).
  - Per file: a `File.objects.get_or_create`, plus re-save to storage for EVERY non-content file on every run (the save is unconditional, even when unchanged). Image encoding is skipped by the manifest cache when unchanged, but the bytes are still re-uploaded to storage.
  - Per content row: roughly 1 `update_or_create`, plus extra queries for slug uniqueness, `ContentCollectionItem`/`CoursePartChildDueDate` update_or_create per placement, question versions.
  - No timing numbers were run or found. My estimate, from code only: a few thousand queries and a few hundred storage writes for `demo_content/`, i.e. seconds to tens of seconds, dominated by storage writes. A real site with hundreds of images and audio is minutes. Needs measurement before choosing sync vs background task.
- Long transaction: the whole run is one `atomic` block, including the storage uploads and signal receivers (progress recompute, deadlines). It holds row locks on touched rows for the duration, and `update_or_create` rewrites every row (changes `updated_at` even if unchanged?). Learners reading are fine (MVCC), but writes (progress, answers) against rows being rewritten can wait. Not verified under load.
- Visibility: all learners see the new content the moment the transaction commits. Docs say "Learners see the new content straight away. A quiz attempt already under way keeps the questions it started with" (question versions).
- Concurrency: nothing prevents two saves for the same site at once (no lock, no advisory lock, no "save in progress" row). Two simultaneous runs would fight over the same rows and the `(site, slug)`/`File` constraints. A UI/API trigger needs a lock (e.g. one running save per site) before it is exposed.
- Not a request-time job: no queue found for saves. `deadlines/tasks.py` shows a task layer exists (check which backend) for any future async run. Not investigated here.
- Mutation of the checkout: with `--generate-uuids` the run edits files; with a default run it still can edit the working tree (course `slug` on_commit write only when `write_slug=generate_uuids`, i.e. only with the flag, and `_optimised/` cache files). For CI/UI use, `generate_uuids=False` is the right mode, and authors commit uuids themselves.
- Refusals are `CommandError` text, designed for a terminal (`_refusal` with "run again with ..."). A UI or API needs these as structured results. The `save_content_to_db` function prints through `click.echo` rather than returning a result, so a service layer needs a refactor or output capture.

## 7. Existing specs and ideas

- `spec_dd/1. next/update_content_from_repos/idea.md` (this one). `spec_dd/2. in progress/` is empty.
- No other idea or spec in `spec_dd/1. next` is about content sources or repos. Mentions of `content_save` elsewhere are incidental (research files for protected video, test-out, question model, reference-material-content, roadmap lines about `reference:` handling).
- Done and relevant: `spec_dd/3. done/2026-11-22_10:30_sacaa-compliance-content-versions-and-access-1-content-save-safety/` (the clean-commit check, dulwich, `ContentSave` records, retire instead of delete). Docs: `docs/user_manual/reference/about-loading-course-content.md` and `docs/user_manual/author/retire-course-content.md`.

## Implications for the cut

1. The "retire from other repos" risk is real and total today: `_retire_missing` sweeps the whole site, and the command hard-codes `retire_missing=True`. Course-only guard exists; nothing else.
2. The idea needs a repo identity (the proposed site-scoped content repo model) AND row-to-repo ownership recorded at save time. Retirement can then be scoped to `repo == this repo`. Decide the storage of ownership (column on 12 models vs one ownership table) and the adoption of existing rows (null owner) as an explicit design decision. This is likely its own slice.
3. Cheapest safe first slice (no ownership schema): the content repo model holds ALL repos of a site, and one "save" always loads every repo of that site together via `save_content_to_db(paths, ...)`. It reuses the existing safety and `ContentSave` history. Cost: every save re-reads the whole site, and per-repo staging/prod promotion is by deployment, not by repo.
4. Shared-site, multi-repo also needs: cross-repo `File` path clashes (silent overwrite today), category ordering, and cross-repo path references (not resolvable across separate runs).
5. The service layer is a refactor, not a wrapper: `save_content_to_db` prints and raises `CommandError` with terminal text, so the UI/API need structured results (retired counts, refusals, question versions) and a per-site run lock plus a runs record. `ContentSave`/`ContentSaveSource` can be extended (repo FK, status, who triggered, branch) rather than replaced.
6. Git fetch: dulwich has no clone/pull code in the repo yet. Private-repo credentials, branch config, a place for checkouts on the server (and resetting `_optimised/` writes) are new. The "clean committed tree" check must pass on a fresh checkout, and `generate_uuids` must stay False (authors commit uuids).
7. Run weight and the single long transaction mean the UI/API should start the save in the background and report progress/outcome. Measure `demo_content/` before deciding. CI/CD then calls the same API.
8. Staging then prod is two deployments each with their own content repo rows and credentials. No "environment" concept is needed in the model if so. Settle this before the cut.

status: ok
