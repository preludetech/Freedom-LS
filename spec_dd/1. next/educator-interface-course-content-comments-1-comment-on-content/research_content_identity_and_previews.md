# Research: content identity, change detection and previews

Read-only research for the idea in `idea.md`. Terms follow the `domain-glossary` skill (placement = `ContentCollectionItem`, child, collection, course share).

## 1. What a comment could anchor to

All content models inherit `BaseContent(SiteAwareModel, TimestampedModel)` (`freedom_ls/content_base/models.py:45`). `SiteAwareModel` gives every one a **UUID primary key** (`freedom_ls/site_aware_models/models.py:166-167`) and a `site` FK. `BaseContent` adds `file_path` (CharField 500, relative to the content root, `:50`), `meta`, `tags` and `retired_at` (`:64`). `TitledContent` adds `title`, `subtitle`, `description`, `slug` (`:104-115`).

| Model | File | Site-aware | Identity |
|---|---|---|---|
| `Course` (`MarkdownContent, TitledContent`) | `content_engine/models/courses.py:194` | yes | uuid pk, `file_path`, slug |
| `CoursePart` (`TitledContent`, no markdown body) | `courses.py:615` | yes | uuid pk, `file_path`, slug unique per site (`:645`) |
| `Topic` (`TitledContent, MarkdownContent`) | `content_engine/models/topics.py:17` | yes | uuid pk, `file_path`, slug unique per site (`:42`) |
| `Activity` | `topics.py:51` | yes | same as Topic. Not in the course outline or previews. |
| `Form` (`TitledContent, MarkdownContent`) | `form_engine/models.py:87` | yes | uuid pk, `file_path`, slug unique per site (`:205`) |
| `FormPage` (`TitledContent`; FK `form`, `order`) | `form_engine/models.py:225` | yes | uuid pk, `file_path`; no slug uniqueness. A page is previewed on its own. |
| `FormContent`, `FormQuestion` | `models.py:274`, `:324` | yes | text items and questions inside a page. Not individually previewable. |
| `ContentCollectionItem` (placement) | `courses.py:677` | yes (+`TimestampedModel`) | uuid pk; generic FK `collection` (Course or CoursePart) and `child` (Topic, Form or CoursePart); `order`. Not a content row. |

- The frontmatter `uuid` **is** the row pk: `update_or_create(id=uuid.UUID(item.uuid), site=site, ...)` (`content_save.py:508-511`). When a file has no uuid, `content_save` creates a row and writes the new uuid back into the file (`:512-515`, `update_file_with_uuid` `:294`).
- `slug` is re-derived from the title on every save (`:503-506`), so it changes when a title changes and is **not** a stable identity. `file_path` changes when a file is moved. Only the pk is stable.
- Course outline previews are keyed by placement pk (`item=<ContentCollectionItem.pk>`) and form page pk (`page=<FormPage.pk>`) (`panels/course/content_preview.py:136,188`). The same Topic or part can be placed in several courses. A comment that records the content pk and the course pk therefore needs no new link to the placement.
- A comment on a part, a topic or a form can use `GenericForeignKey` (`content_type` + `object_id` UUID), the way `ContentCollectionItem` does (`courses.py:688-696`). The pk is globally unique, so no `site` filter is needed beyond the usual `SiteAwareModel`.

## 2. Re-import behaviour, retirement, versions

- **Update in place.** A changed file keeps its pk: `update_or_create(id=..., defaults=fields)` with `retired_at` forced to `None` (`content_save.py:478-480,508-511`). A moved file keeps its pk and gets a new `file_path` (`:483-485`). A file with no uuid gets a new row, so a comment on the old row would be orphaned.
- **Removal is retirement, never deletion.** With `retire_missing`, `_retire_missing` sets `retired_at = run_time` and `updated_at = run_time` for every live row the run did not see (`:2079-2089`). A row that returns to the source is un-retired (`_RunLedger.unretired`, `:178-180`). Retirable models are `RETIRABLE_MODELS` (`:129`). `Course._base_manager` is used so retired rows stay visible. Retiring a course is refused without `--allow-course-retire` (`:1586-1613`).
- **Retired rows still load.** The default manager is `RetirableManager` and it filters nothing (`content_base/models.py:22-29`); `not_retired()` is opt-in. `ContentCollectionItem.child` is a generic FK, which resolves through the base manager, and the outline already renders retired children with `retired=child.is_retired` (`content_preview.py:140,165,199,211`). The preview shows retired questions (`show_retired: True`, `:553`). So a comment can load and display a retired Topic, Form, page or part. A placement may be deleted from the collection when a course's items are re-synced (`content_save.py:~1990`, `.exclude(pk__in=kept).delete()`), so the preview row of a removed placement is gone even though the child row survives.
- **No version, hash or commit on content rows.** `TimestampedModel` gives `created_at` and `updated_at` (`auto_now`, `site_aware_models/models.py:181-182`). There is no `content_hash`, `version` or `source_commit` on `Course`, `CoursePart`, `Topic`, `Form` or `FormPage`.
- **`updated_at` is not a change signal.** `save_with_uuid` runs `update_or_create` and then, for any row with content, calls a full `instance.save()` (`:516-519`). That bumps `updated_at` on every run whether or not the markdown changed. The code comment "readers find changed rows by updated_at" (`:2085`) refers to retirement only. I did not run it to confirm the bump for rows with empty `content`.
- **`source_commit` is stored only on `FormQuestionVersion`** (`form_engine/models.py:617`, `CharField(max_length=64, blank=True)`; `saved_at` at `:616`). It is written by `save_question_version` when a question's version changes (`models.py:720-749`), from the `source_commit` argument threaded through `content_save.py:1105,1155,1627,1816`. `ContentSave` and `ContentSaveSource` (`content_engine/models/content_saves.py:7-45`) record, per run and per source path, the full HEAD sha. It is read once per source path by `check_committed` through `head_commit_of(source)` (`content_save.py:2361-2404`, `SourceCommit` `:1997`). The run is site-wide, with no per-row link, and `generate_uuids=True` means the recorded commit predates the uuids written into files. The sha is repo HEAD, not the last commit that touched a file.
- **In-progress spec `update_content_from_repos-1-repo-ownership`** (`spec_dd/2. in progress/.../idea.md`): adds a site-aware content repo model and records "the content repo that last saved" each retirable row (`:30-34`), and `ContentSave` records the content repo (`:42`). It adds **owner (repo) only, no per-row commit, hash or updated info.** Whether ownership is a column per model or an ownership table is still open. A comment feature can show the owning repo name next to `file_path` once that lands, but should not depend on it.

## 3. Cheapest reliable "changed since this comment"

Options:
- **`updated_at`**: no new field, but bumps every run (see §2). Rejected: comments would flag as changed after every `content_save`.
- **Commit sha**: per-row sha does not exist. Repo HEAD moves with every commit anywhere in the repo, so it flags every comment. Rejected. It also needs a content_save change.
- **Hash of the row's source content**: **recommended.** When the comment is made, store a `sha256` of the fields that make up what the educator saw (`title`, `subtitle`, `description`, `content` for markdown models, plus form page and question text for a form) on the comment. "Changed" means the hash recomputed from the current row differs. "Retired" means `retired_at is not None`. It needs no change to `content_save`, no migration on content tables and no wait for the repo-ownership spec, and it ignores save-time churn. The hash covers the stored `content` after `markdown_translate`, so image-link rewrites count as a change only when the source changes. A Form hash needs a defined walk over its pages, text items and questions; that definition belongs in the spec. The alternative is a stored `content_hash` column written by `save_with_uuid`, which is cheaper to read but touches every content type and needs a backfill.
- A rendered-HTML snapshot is larger and noisier than a hash (it changes when templates change). Quoted text the educator typed can be stored as plain text next to the hash.

## 4. Educator interface course outline and previews

Sources: `claude_plugins/fls-dev/skills/educator-interface/SKILL.md` ("Course outline and content previews") and `freedom_ls/educator_interface/panels/course/content_preview.py`.

- **Course page** exists: the educator course page (`panels/course/instance_view.py`, `panels.py`, `config.py`) has two tabs. Overview holds Course details, Cohort registrations and Direct registrations. Content holds `CourseContentPanel` ("Course content", `content_preview.py:434`) then `CourseReferencePanel` ("Reference", `:488`). The course is previewable: the first outline row is "Course details" (`OutlineRow(kind="course")`, `:245`) and opens `PreviewCourseDetailsAction` (`:710`), which renders the learner-facing details page (`course_details_context`) in the modal without sign-up elements or the outline.
- **Outline**: `CourseOutlineTable` (`:367`), a `DataTable` with child rows, columns `#`, Title, Type, Actions (`partials/course_outline_actions.html` holds Preview). Rows are `OutlineRow` (`:74`), kinds `course`, `part`, `topic`, `form`, `page`.
- **Previews**: `PreviewContentAction` (`:603`, `action_name="preview_content"`, template `educator_interface/modal/content_preview.html`) opens one placement read-only in the app modal, with the stepping footer (`partials/preview_stepping_footer.html`; `preview_sequence`, `:264`). A `Topic` shows its rendered markdown. A `Form` shows its start page (title, intro, question and page counts) when multi-page, or its single page when one-page, and a quiz adds `_quiz_facts` (`:557`). A `FormPage` shows that page's text and questions via `_form_preview_context` (`:512`, `read_only`, `show_answer_key`, `show_retired`). A **`CoursePart` has no preview** (the row has an empty `preview_query`; `get_context_data` raises 404 for a part, `:636-637`). The idea says comment "from its Preview" for `CoursePart`, which today has none, so a part comment needs a different entry point (the outline row's Actions cell, or a new part preview).
- **Withheld quizzes**: for a viewer without the question bank viewer role a quiz Preview is disabled ("Needs permission", `:239-242`, `_QuestionDetailWithheld`), so a comment on a quiz is naturally unavailable to that viewer by the same rule.
- **Natural places**: a "Comment" entry point (new `PanelAction`, like `PreviewContentAction`) in the preview modal footer or header next to Previous and Next, and on the outline row's Actions cell; the Course details preview carries the course-wide comment. A comment list fits as a new panel on the Content tab (after "Reference", same `DataTablePanel` pattern) and/or per-preview inside the modal. The triage list (filter by course, kind, status, age; `file_path` column) fits as a top-level educator list or a site-level admin view; the panel framework patterns are in `Skill(fls-dev:panel-framework)`.
- Preview actions are gated by `preview_available` (`:342-347`, `:464-480`): `get_actions` returns `[]` when unavailable, so those URLs 404. A comment action should hang off the same gate.

## 5. Shared courses

- There is no share model: **course share** is a plain M2M `Course.shared_with` to `Organisation` (`courses.py:219-223`, related name `shared_courses`), beside `Course.organisations` (owners, `:213`) and `audience` (`:224`). Migration `0013_course_shared_with.py`.
- `available_to_organisation_expression` (`learner_management/queries.py:453-463`): a course with no owning organisation, one the organisation owns, or one shared with it is listed, previewed and registrable. `is_course_available_to_organisation` is its single-course form and the gate used by `_preview_available`.
- So an educator in a sharing organisation sees **the same outline and previews** as an owning organisation's educators (same `Course` row, same children). A course that appears only because the organisation holds a registration shows details but no content (`content_preview.py:342-347`). A course owned by another organisation is labelled "(<owning organisation>)" or "Shared by <owning organisation>" via one `Course` label helper (`educator-interface` skill, "Course names").
- Comments are keyed to content and course, not organisation, so cross-organisation visibility is a policy choice. Nothing in the data model separates them by organisation unless a comment stores the author's organisation (`OrganisationScopedRequest.organisation`).

## 6. Existing comment, feedback, report or flag models

- No `Comment`, `Feedback`, `Ticket`, `Issue` or `Note` model exists in any `freedom_ls/*/models*.py` (searched by name, case-insensitive).
- Do not confuse with: `MarkModeration` (`form_engine/models.py:1661`; a mark moderator's award or removal on a learner's answer); `GeneratedReport` (`reports/models.py:42`; a generated learner-progress report); `MessagingFlag(s)` (`messaging_policy/models.py:24,57`; messaging permission flags); learner at-risk **flags** (`reports/report_data.py`, `FlaggedLearnerLike`); `CourseApplication` states; the audit log (`audit_log`, includes `record_question_view`). `spec_dd/0. paused/in-app-feedback` is learner feedback and out of scope per the idea.
- `comms`, `mail` and `webhooks` are separate apps for messages; the notifications skill was not read here.

status: ok
