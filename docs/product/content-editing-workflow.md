# Content Editing Workflow

_Last updated: 2026-12-20_

## Summary

- All course content, and the articles of a site's public blog, is authored as plain Markdown and YAML under version control; git provides the full history — timestamps, diffs, and rollback.
- Content is loaded into the database by the `content_save` command, which loads only committed content (except with `DEBUG` on), validates first, and then idempotently upserts each item by UUID. Re-running it is safe, and each run is recorded against the git commit it loaded.
- Content removed from the source is **retired** on the next load rather than deleted: learners no longer see it, every learner record that points at it is kept, and it comes back if its file returns.
- Markdown renders through a four-stage pipeline: Markdown → sanitiser → content-widget compilation → template render.
- Course images are re-encoded to WebP at ingest, so authors can commit camera and screenshot output as-is; filenames and `c-picture` references keep working unchanged.
- A site's course categories are declared once per content repo, and each course names the categories it belongs to in its own frontmatter. See [learner experience](./learner-experience.md) for what the dashboard does with them.
- A course can list parts under `reference:` in `course.md` as reference material kept outside its learning path. Reference material never counts toward completion. Learners read it from the course player, and educators can see and preview it on the course's page in the [educator interface](./educator-interface.md#courses).
- Legal documents are versioned alongside content, and the exact version a user accepted is recorded on their consent record.
- Every change to a form question, typo fixes included, is kept as a new question version recorded with the commit it came from. An edit reaches only attempts started after it, and stored scores never change.
- There is **no browser-based content editor**. All authoring happens in files, and content is not in the admin at all: it cannot be viewed, edited or deleted there.

## Authoring Model

Content lives as files on disk — Markdown for text-heavy items, YAML for structured data — committed to git alongside application code.

**UUIDs in frontmatter.** Every content item carries a UUID in its frontmatter. It is the stable identifier for the item and survives edits, renames, and re-saves. A new file has none: run `content_save` once with `--generate-uuids` to write them in, then commit the result. A run without the flag refuses content that lacks a UUID.

**No GUI editor.** There is no admin-side or browser-based authoring interface. This is by design: the file system is the source of truth and git is the audit trail. Content is not in the admin at all, so it cannot be viewed, edited or deleted there.

**AI authoring.** Authors may use AI tools to draft or revise Markdown. This is a workflow affordance only — there is no AI integration in the application code.

**Draft content.** Any file or directory whose name begins with `_` or `.` is skipped by the content scanner and never loaded, at any nesting level — a whole `_drafts/` directory or a single `_topic.md`. The scanner also skips `README.md`, `CLAUDE.md`, and any file whose name ends with `~`. To publish a draft, rename it to remove the leading underscore, commit, and re-run `content_save`.

**Ignoring files.** A `.fls-content.yaml` at the content repository root can carry an `ignore:` list of exact file or folder paths, relative to the repo root, that `content_save` and `content_validate` leave out. It suits material that lives in the repo but is not course content. Ignored files must still be committed.

Because draft content is never loaded, it cannot be previewed in the running application. To load a course but keep it away from learners — to review it in the app before launch — set its visibility to `hidden` instead.

## Content Types

Ten content types are available:

| Type | Description |
|---|---|
| `COURSE_CATEGORIES` | The site's course categories — slug, title, optional description, and whether the category gets a dashboard section of its own — declared in display order |
| `COURSE` | Top-level course container; metadata and a list of items |
| `COURSE_PART` | Optional chapter/section grouping within a course |
| `TOPIC` | A page of Markdown content |
| `ARTICLE` | A standalone public Markdown page that belongs to no course |
| `ACTIVITY` | A structured activity item |
| `FORM` | A multi-page form or quiz |
| `FORM_PAGE` | A single page within a form |
| `FORM_QUESTION` | A question within a form page |
| `FORM_CONTENT` | A non-question content block within a form page |

Categories are declared in a single `course_categories.yaml` at the content repository root, one entry per category in the order they should appear; a second declaration anywhere in the repo is rejected at validation time, so a site has exactly one ordered list. A category's description takes inline Markdown (bold, italic, code and links), and anything else is left out of what the learner sees. Each entry carries a UUID, like every other content type.

An article can sit anywhere in the content repository, inside or outside a course folder. It is either published or `hidden`, and its public URL comes from a `slug` that defaults to its file name. It can name an `author`, and `show_date` and `show_author` override the site-wide defaults for its byline. An article can carry one optional `image`, a path relative to the article file, with `image_alt` text required alongside it; the image appears on the article page, its cards and its social-sharing preview. Articles have no category, and there is no scheduled publishing. See [learner experience](./learner-experience.md#blog) for the public blog pages.

Loading never deletes an article, and no screen deletes one; marking it `hidden` takes it off the public blog. Removing an article for good means deleting its file, which retires it on the next load (see [retiring removed content](#retiring-removed-content)).

## Course Frontmatter Options

These are set in a course's YAML frontmatter and take effect when content is loaded. There is no admin or educator toggle for any of them — changing one means editing the file and re-running `content_save`.

**Course URL.** A course's URL comes from its `slug`. An author can set it; where a course file has none, `content_save` takes it from the title and writes it into the file. From then on it stays the same when the title changes. Two courses on a site cannot share a slug.

**Access type.** A course is free unless it declares otherwise:

```yaml
access_config:
  access_type: application_gated
  application_form: ../mentorship_application/form.md
```

An application-gated course can optionally name an **application form** for applicants to fill in as part of applying; a gated course that names none keeps the plain apply-then-status-page flow. The form is an ordinary unscored FORM file kept outside any course's contents. A form question can ask for a date, a time, an email address, a URL or a phone number, or offer a dropdown, alongside the short text, long text, number, multiple-choice, checkbox and file-upload questions that came before; there is no combined date-and-time type, so a question needing both is authored as two. Date, time and number questions can carry a minimum and a maximum, and an answer that is malformed or out of range is refused at submission rather than stored. A phone question needs no extra authoring options: the learner picks a country and the number is checked against it and kept in international form (see [learner experience](./learner-experience.md)). The new text types carry no correct answer, so they score zero in a quiz; a dropdown scores exactly as a multiple-choice question does. A form page, question or content block can be shown only when an earlier answer matches. The author gives the earlier question a `slug` and adds a `when` option to the gated item naming that slug, with `equals` for a multiple-choice or dropdown answer or `includes` for a checkboxes answer. A learner whose answer doesn't match never sees the item and is never held up by it, even if it is required. A condition takes one earlier question and one value: conditions cannot be combined with AND or OR, and they cannot be used in a quiz. A form can name the topics and parts its questions test with a `sections` list, and a question can name its own sections in place of the form's. Questions that name sections feed learner revision, as do questions on a form placed in no course (a bank form). A question can also carry an optional `explanation` in Markdown, shown to a learner after they answer it in revision; it should say why the correct answer is correct and must not refer to options by letter or position, because options can be shuffled. A question removed from its file stops coming up in revision on the next load. See [learner experience](./learner-experience.md#revision) for the revision feature itself. A topic or part that a question names cannot be deleted while the question names it. What learners and administrators see is in [learner experience](./learner-experience.md) and [admin interface](./admin-interface.md). Authoring detail, including the worked example, lives in the `fls-content` authoring plugin described below. Which access types a deployment supports is determined by its access backend — see [configuration and extension](./configuration-and-extension.md). The learner-facing flow is in [learner experience](./learner-experience.md).

**Visibility.** `published` (the default when absent), `coming_soon`, or `hidden`:

```yaml
visibility: coming_soon
```

Visibility is a separate top-level field from `access_config`; the two are validated independently and compose freely, so an application-gated course can also be coming soon. See [learner experience](./learner-experience.md) for what each state means to a learner.

**In-development table of contents.** While a course is still being written, its detail page would otherwise show empty table-of-contents elements — a lesson count of zero, a heading with nothing under it. Setting `table_of_contents_in_development: true` suppresses those elements on that course's detail page, so the course can stay listed and demoable without looking broken. It changes nothing about listing, enrolment, or access.

Like `access_config`, it is validated independently of `visibility` and composes with all three states. A `published` course can carry it — which is what an application-gated course needs, since applications open before the contents are finished.

**Categories.** A course names the categories it belongs to, and — when it belongs to more than one — which single category places it on the learner dashboard:

```yaml
categories:
  - technical
  - python
dashboard_category: technical
```

`dashboard_category` can be omitted when a course names exactly one category, and both keys can be left off entirely. Belonging to more than one category is recorded, but only the dashboard category is read anywhere today: there is no catalogue filtering by category yet, so a course's other categories have no visible effect. See [learner experience](./learner-experience.md) for what the dashboard does with them.

**Due dates and time limits.** A topic or form can carry a due date in its own frontmatter, either a fixed `due_date` (such as `2026-03-14`) or `due_days_after_registration`, a number of days after the learner registered on the course. Either can take an optional `due_time`, a quoted 24-hour time such as `"17:00"`; without one, the item falls due at the end of that day in the site's time zone. A course can carry a `time_limit_days`, a whole number of days (at least 1) after registration. Staff can override these for a cohort or a single learner in the [educator interface](./educator-interface.md#deadlines-and-pauses). What learners see is described in [learner experience](./learner-experience.md#deadlines). What happens once a date passes is set by the [deadline policy](./admin-interface.md#deadline-policy).

**Due dates that depend on where content sits.** A topic, form or part placed in more than one course does not have to share one date. A `children:` entry in `course.md` or `part.yaml` can carry the same due keys for that placement alone, or `no_due_date: true` to drop a date the file sets. A `course.md` entry that places a part can list the part's topics and forms by path and give each its own value for that course. The most specific value wins: the course's entry, then the part's, then the file's own.

**Reference material.** A course can list parts under `reference:` in `course.md` to offer them as reference material, such as regulations or a glossary, instead of as steps on the learning path. Reference parts are never counted toward completion. They hold topics only, and none of them can carry a deadline. A part can sit on the learning path of one course and be reference material in another, but not in both lists of the same course. A part shared between courses must sit inside the directory `content_save` loads, not in a second source path, and not under a folder whose name starts with `_` or `.`. A malformed reference list is rejected by `content_save` and `content_validate`. Learners read it from the course player and see it listed on the course detail page. Educators can see and preview it on the course's page in the [educator interface](./educator-interface.md#courses).

**Organisations.** A course can name the organisations it belongs to, by slug, and who may see it:

```yaml
organisations:
  - acme-training
audience: organisation_learners
shared_with:
  - harbour-college
```

`audience` is `organisation_learners` (the default) or `public`, and has no effect on a course that names no organisations. `shared_with` lists other organisations whose educators may use the course as its owners' educators do; a course that names no organisations cannot be shared, and removing an entry removes that share on the next load. Slugs are looked up among the organisations of the site being loaded, so an unknown slug fails the load. With `DEBUG` on, an unknown slug creates the organisation instead, so a development site loads without setup. What belonging to an organisation means for who sees the course is covered in [multi-tenancy and isolation](./multi-tenancy-and-isolation.md#organisations).

**Shuffled quizzes.** A QUIZ form can serve its pages, its questions and its answer options in a random order for each sitting, through three independent form options, `shuffle_pages`, `shuffle_questions` and `shuffle_options`, all off by default. On an option, `locked: true` pins it in place while the others move, which suits "All of the above". On a content block or question, a shared `group` value keeps a stimulus and its questions together as one block on one page. Validation rejects these options on any other form type, and a `locked` option or a `group` that could not work as written. What learners see is in [learner experience](./learner-experience.md#quiz-feedback); guidance on wording a quiz that shuffles safely lives in the `fls-content` authoring plugin described below.

**Question pools.** A page of a QUIZ form can set `draw: N` to serve each sitting N of that page's questions or groups, preferring those the learner has been served least and picking at random among equals, so a quiz can be built from a larger question bank. A `group` counts as one item to draw. Validation rejects `draw` on any other form type, a `draw` larger than the page can supply, and a drawing page whose questions or groups differ in size. A page without `draw` serves everything. What learners see is in [learner experience](./learner-experience.md#quiz-feedback).

**Quiz declarations.** A QUIZ form can set `requires_declaration: true` to make the learner sign a declaration before every attempt. The author can give the wording in `declaration_text`; a quiz that leaves it empty shows the site's default text, which an operator can change with the `FORM_DECLARATION_DEFAULT_TEXT` setting. Validation rejects both keys on any other form type, rejects `declaration_text` without `requires_declaration`, and rejects `requires_declaration` on a form a course names as its `application_form`. What learners see is in [learner experience](./learner-experience.md#quiz-declaration).

**Quiz time limit.** A QUIZ form can set `time_limit_minutes` to limit how long one sitting may run, in minutes; without it the quiz has no limit. It is separate from a course's `time_limit_days`, which counts days from registration. Removing the option and re-running `content_save` removes the limit, and a change applies to sittings already open, not only to new ones. What learners see is in [learner experience](./learner-experience.md#quiz-time-limit).

**Presence rule.** A topic, a form or a course part can require the learner to keep interacting with the page, as some regulators require (SACAA asks for interaction every 2 minutes 30 seconds). `presence_timeout_seconds` sets how long a learner may go without interacting, `presence_warning_seconds` how long before that they are warned (60 seconds by default), and `presence_exit` whether they are then sent to their dashboard (the default) or signed out. A rule on a course part covers every item in it unless an item sets its own, and an item can set `presence_timeout_seconds: 0` to turn its part's rule off. Validation rejects a warning shorter than 20 seconds or not shorter than the timeout. Watching a video or reading an embedded PDF does not count as interacting, so long media under a short rule will meet the warning. What learners see is in [learner experience](./learner-experience.md#presence-rule).

**Quiz disturbance.** A QUIZ form can set `disturbance` to decide what happens to a sitting the learner leaves without submitting while a presence rule applies to it: `none` (the default) leaves the sitting open, `auto_fail` completes it as a fail, and `auto_mark` scores the answers given. Validation rejects the option on a quiz with no presence rule over it, and on any other form type; `auto_fail` also needs a `quiz_pass_percentage` above 0. A quiz that sets `submit_on_exit` under a presence rule behaves as `auto_mark`. What learners see is in [learner experience](./learner-experience.md#presence-rule).

**Minimum learning time.** A topic or a course part can require a minimum of learning time, as some regulators require. On either, `minimum_learning_minutes` sets the minimum in minutes, or `minimum_learning_estimated: true` takes it from the content itself: on a topic, the topic's own estimate, and on a part, the sum of the estimates of its topics. The estimate is approximate and counts text and audio, not video. A QUIZ form can set `minimum_course_learning_minutes` to require that much learning time across the whole course before a learner can start the quiz; a quiz takes minutes only, with no estimate option. Only active time on topics counts, so idle time, paused time and time on quizzes do not. Without these keys there is no minimum. Validation rejects setting both `minimum_learning_minutes` and `minimum_learning_estimated` on one item, and rejects `minimum_course_learning_minutes` on any other form type. What learners see is in [learner experience](./learner-experience.md#minimum-learning-time), and what educators see is in the [educator interface](./educator-interface.md#the-learner-page).

**Quiz attempt limits.** A QUIZ form can set `max_attempts` to cap how many attempts a learner may complete at one placement of the quiz, and `retry_wait_minutes` to make the learner wait after a failed attempt before starting the next. `retry_wait_minutes` is a list of minutes, one per failed attempt, and its last entry repeats for every later failure. Without either key there is no cap and no wait. Validation rejects both keys on any other form type. What learners see is in [learner experience](./learner-experience.md#quiz-attempt-limits).

Other course metadata — learning outcomes, difficulty (`beginner`, `intermediate`, `advanced`, `all_levels`), estimated duration, description, `price` — is authored the same way. A price is set only in the course file. See [course prices](./learner-experience.md#course-prices) for what a price can be and where it shows.

## Validation and Loading

```
uv run python manage.py content_validate <path>
uv run python manage.py content_save <path> [<path> ...] <site_name>
```

Validation parses every YAML and Markdown file against strict schemas before any database write. Schemas are strict-mode: any field not defined causes a clear, file-located error rather than being silently ignored, which prevents data corruption from typos or schema drift. Invalid access configuration, an unrecognised visibility value, an invalid price, a malformed due date or time limit (for example, both `due_date` and `due_days_after_registration`, or a `due_time` with neither), and the invalid frontmatter combinations above are all caught here. Category references are checked across files too — a course naming a category no file declares, or naming a dashboard category it doesn't itself belong to, fails before anything is written — and the same check runs in the offline validator bundled with the `fls-content` plugin. A `when` condition is checked the same way, in both `content_save` and the offline validator: one that names an unknown question, a question on the same or a later page, a question that isn't a choice question, or a value the question doesn't offer fails before anything is written. A scored choice question that names sections but has no `explanation` produces a warning, not a failure. The offline validator checks that `organisations`, `audience` and `shared_with` are well-formed but cannot check that a slug exists, since organisations belong to a site; `content_save` does that.

`content_save` loads only committed content: if any file under a source path is not committed to git, it refuses, lists the files, and changes nothing, so what is loaded always matches a commit. With `DEBUG` on, as in local development, it skips this check and loads uncommitted files as they are on disk. It runs validation internally on every run and writes only if it passes. It accepts several source paths and saves them as one, so content kept in more than one directory or repository loads together. It upserts every item in a single atomic transaction, keyed on the frontmatter UUID — so re-running against unchanged files has no visible effect. A `children:` entry, an `application_form` path or a `sections` path that does not resolve to loaded content fails the whole load rather than being silently dropped. So does a due key on an entry for an activity, article or part, or a part's entry naming something the part does not contain; every such error is reported at once, and the offline validator catches the same ones. Each run reports how many question versions are new, revised and unchanged, and names each revised question with the fields that changed.

Moving a part from `children:` to `reference:` removes that course's placement of the part on the next `content_save`. Any deadlines set for that course on the part or on the topics inside it go with it. `content_save` reports each removal, so the loss is visible in the run's output. Learners' stored progress for that course is recalculated in the same run, so nobody stays stuck below 100% because of a part that no longer counts. Other courses that place the same part keep their placements and deadlines.

### Retiring removed content

A `content_save` run without further options covers a site's whole source, so every source path the site loads from must be passed in the same run. Any course, part, topic, activity, article, form, form question or option, category or file the run does not find is **retired**. Nothing is deleted. Learners are not served retired content: a link to it behaves like a missing page, it drops out of course outlines and completion, and a retired course is closed to every learner, registered or not. A quiz attempt already under way finishes on the questions it started with. All stored progress, answers and attempts stay intact for audit, and educators still see retired content, marked as retired. If the file comes back with the same UUID, the next run makes it live again. Because retiring a course closes it to all its learners, a run that would retire one is refused unless `--allow-course-retire` is passed.

**Several content repos on one site.** A site can load content from more than one content repo, each registered by staff in the [admin](./admin-interface.md#content-and-forms-are-not-in-the-admin). Running `content_save` with `--content-repo` saves a checkout as that repo: only content the repo last saved and no longer has is retired, and the site's other content is left alone. A run that would overwrite live content another repo owns is refused. Content moves to another repo once the repo that held it has retired it. The checkout is still supplied to the command by hand; nothing fetches from git yet.

Validation also checks the `path` of every `c-article-link`, `c-article-card` and `c-course-card`: it must point at a validated file of the right type, so a broken link or card fails before anything is written. Two articles with the same slug are rejected too, as is an article `image` that does not point at an image file in the repository.

A companion command, `danger_content_delete`, removes content. It is deliberately named to require considered invocation, and is the only route by which loaded content is deleted.

## Markdown Rendering Pipeline

Stored Markdown is rendered through four stages when a learner views a topic:

1. **Markdown → HTML**, with fenced code blocks, tables, task lists, and heading-level offsetting enabled. Indented code blocks are deliberately disabled.
2. **Sanitisation** against a strict allowlist, using a Rust-based, memory-safe sanitiser. Only permitted content-widget tags and their declared attributes survive.
3. **Content-widget compilation** — widget tags in the HTML are compiled to template syntax.
4. **Template render** in the request context.

## Content Widgets

These widgets are available inside Markdown content:

| Tag | Purpose |
|---|---|
| `c-youtube` | Embed a YouTube video by ID |
| `c-picture` | Responsive image with an Expand button that opens a lightbox |
| `c-admonition` | Typed callout box (`type`, optional `title`) |
| `c-flashcard` | Two-sided flip card; front and back are supplied as named slots, optional `size` |
| `c-accordion` | Collapsible disclosure widget (`title`, optional `open`) |
| `c-card` | Content panel with optional header image, `title`, and `size` |
| `c-content-link` | Internal link to another content item |
| `c-pdf-embed` | Inline PDF viewer |
| `c-file-download` | Downloadable file link |
| `c-audio` | Card that plays a recorded audio file on demand, showing the word (`label`), an optional `respelling` and an optional `symbol` tile; one plays at a time |
| `c-audio-reveal` | Recall prompt: shows a `symbol` tile and hides the answer; the learner says the answer aloud, then reveals the word (`label`) and optional `respelling` and hears its audio file, after which it hides again |
| `c-audio-clip` | Player for a longer recording, such as a listening exercise, with play/pause and seeking; shows a `title` and an optional `kind`, and text in the tag body becomes an expandable transcript; shares the one-at-a-time rule with `c-audio` and `c-audio-reveal` |
| `c-pull-quote` | Pull quote with optional attribution |
| `c-equation` | Rendered equation block |
| `c-image-grid` | Multi-column image grid; a `c-grid` specialised for images |
| `c-grid` | Column layout (2, 3 or 4 columns; one on phones) for any widgets, such as cards or pictures |
| `c-article-link` | Inline link to a published article, by file path; shows the article's title unless link text is given, and falls back to plain text if the article is hidden or missing |
| `c-article-card` | Card for a published article, by file path, showing its image when it has one, in a row or `compact` variant; renders nothing if the article is hidden or missing |
| `c-course-card` | Card for a course, by file path, showing its access badge and price, in a row or `compact` variant; renders nothing if the course is hidden or missing |
| `c-table` | Accessible table wrapper |
| `c-code-block` | Syntax-highlighted code block |
| `c-slot` | Fills a named slot inside a widget that declares one (`name`) — this is how `c-flashcard`'s front and back are supplied |

![](screenshots/article_content_widgets.png)

Any widget can be nested inside a widget whose body is Markdown — `c-accordion`, `c-admonition`, a `c-audio-clip` transcript, `c-card`, a `c-flashcard` face, `c-pull-quote` or `c-table` — and renders as it would on its own. A `c-audio` on a flashcard face plays without flipping the card.

Admonition types default to note, tip, important, warning, danger, key takeaways, and checklist, and are configurable per deployment — as is the widget list itself. See [configuration and extension](./configuration-and-extension.md).

## File Assets

Binary assets — images, PDFs, audio, video — are uploaded and stored by `content_save` alongside text content, and tracked against the content items that reference them.

**Obsidian image syntax.** `content_save` translates `![[image.jpg]]` and `![[image.jpg | title]]` into image widgets at save time, so authors can use standard Obsidian-compatible notation.

**Image optimisation.** Raster images — photographs, screenshots — are re-encoded to WebP when `content_save` loads them, and scaled down to 1600 px on the longest edge if they exceed it. Authors can commit camera and screenshot output as-is rather than pre-optimising or resizing it first. The file an author references keeps working unchanged, name and all, including any `<c-picture src="...">` in content; only the stored bytes and format change. SVGs and already-small images pass through untouched, and a corrupt or undecodable image is stored as-is with a warning naming it rather than failing the run.

## `fls-content` Authoring Plugin

`fls-content` is a Claude Code plugin for course authors working in a content repository without access to the FLS source. It provides:

- **Offline reference** — the content types and their frontmatter, the available widgets (the built-ins plus any custom widgets the content repo declares) and their permitted attributes, file layout and numbering conventions, and UUID and escaping rules.
- **Markdown conversion** (`/fls-content:format-content`) — reformats messy Markdown into valid FLS structure in place. Conservative by design: lossless transforms are applied automatically, while anything semantic is collected for author review rather than applied silently. Conversion accepts the custom widgets the content repo declares. Git is the safety net; there is no separate backup or dry-run mode.
- **Offline validation** (`/fls-content:validate-content`) — runs a bundled Django-free copy of the schema validator, reporting the same errors as `content_validate` without needing a running FLS host. This is a structural pre-flight only; `content_save` on a host remains authoritative, since the committed-content check, UUID generation, icon resolution, cross-reference resolution, and asset upload happen there.
- **Repo scaffolding** (`/fls-content:init`) — creates a configuration file declaring the deployment's valid admonition types, so the plugin knows which are valid for that project. It never overwrites an existing config.

The plugin is kept in sync with FLS automatically whenever authoring-relevant FLS code changes.

## Compliance: Version Control and Legal Documents

**Audit trail.** Because all content lives in git, every change carries a commit timestamp, author, and diff, and rolling back is a standard git operation. Each successful `content_save` run is recorded with the git commit of every source path it loaded, so the content version behind what is live can be established; no screen shows this record yet. Apart from question versions below, there is no other application-level versioning layer beyond what git provides.

**Question versions.** When `content_save` loads a form question that differs in any way from its last saved state, a typo fix included, it keeps the old state and records a new version with the source commit. An attempt keeps the versions it was served, so an edit reaches only attempts started after it, and stored scores are never recalculated. Only questions are versioned: other form content is not. See [learner tracking](./learner-tracking.md) for what an attempt records.

**Legal documents.** Terms of service and privacy policy files are read from the git repository at HEAD, and their git blob hash identifies the exact version. For containerised deployments where a `.git` directory may not be present, a manifest recording each document's blob hash is generated at image-build time by the `build_legal_docs_manifest` command; where a deployment configures a manifest, that manifest — not git — is the source of truth.

When a user consents, the accepted document's hash is stored on their consent record, creating a durable, tamper-evident link between the version and the consent event. See [authentication](./authentication.md) for the full audit trail.
