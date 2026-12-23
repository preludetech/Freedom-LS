---
name: conventions
description: FLS course-authoring conventions — numbering, file naming, UUID rules, and HTML-escaping rules. Use when asking about uuid, numbering, ordering, file name, folder, or directory structure.
allowed-tools: Read, Grep, Glob
---

# FLS Course-Authoring Conventions

## Numbered items: `NN. name` prefix

All ordered content (topics, course-part directories, form-page files) uses a numeric prefix:

```
course.md
01. Getting Started/          ← course-part directory
    part.yaml                 ← identifies the directory as a COURSE_PART
    01. introduction/         ← topic directory
        content.md            ← identifies the directory as a TOPIC
    02. setup/
        content.md
02. Core Concepts/
    part.yaml
    01. welcome/              ← topic directory
        content.md            ← identifies the directory as a TOPIC
    02. what-to-expect/
        content.md
    03. knowledge-check/      ← form directory
        form.md               ← identifies the directory as a FORM
        1. page.yaml          ← form-page file (questions)
        2. more-questions.yaml ← another form-page file (more questions)
03. Something/                ← Topics can be top level items, they dont need to be inside Course Parts
    content.md
reference/                    ← optional: reference parts, listed under reference: in course.md (never a child)
    01. Glossary/
        part.yaml
        01. terms/
            content.md
```

Form-page files live **inside** the form directory alongside `form.md`. Each numbered
`.yaml` is one page of questions, named with a kebab-case slug like any other content. The
names above are illustrative.

A form's results/score page is **generated automatically by FLS** after the learner
submits. It is never an authored file, and there is no "results" content type.

Rules:
- Zero-pad every numeric prefix to the digit-width of the largest sibling in the same
  directory (largest is `10.` → pad all to two digits; largest is `100.` → three). Discovery
  order is strict alphabetical, so consistent padding is what keeps the order correct.
- Default to two digits for top-level course items (topics, parts) — those sets usually grow
  past nine.
- Form-page files inside a form directory follow the same rule: single digit until there are
  at least ten pages, then two.
- Slug portion is kebab-case derived from the content title; never invented.

## Role files (unnumbered)

These files are identified by **name alone** — they are never numbered:

| File | Role |
|---|---|
| `course.md` | Identifies the directory as a COURSE |
| `content.md` | Identifies a numbered directory as a TOPIC / ACTIVITY |
| `form.md` | Identifies the directory as a FORM |
| `part.yaml` | Identifies the directory as a COURSE_PART |

(An ACTIVITY uses `content.md` too — same as a TOPIC. There is no `activity.md`.)

An ARTICLE has no role file: it is identified by `content_type: ARTICLE` and named after its slug (`my-article.md`, or `my-article/content.md`), with no `NN.` prefix. Child auto-discovery never adopts it as a course child.

`part.yaml` has **no closing `---`** — the file ends after the last field:

```yaml
---
content_type: COURSE_PART
title: Getting Started
uuid: 66bb8510-ce90-426e-82fb-f02b7ca92fdc
```

## Scanner skip rules

The FLS scanner (`validate.py`) skips these files and directories; they are never content:

- Names starting with `_` (e.g. `_drafts/`)
- Names starting with `.` (e.g. `.fls-content.yaml`)
- Files named `README.md` or `CLAUDE.md`
- Files whose name ends with `~`

Note: when a `course.md`/`part.yaml` omits `children:`, `content_save`'s child
auto-discovery walk applies only the first two rules (the `_`/`.`-prefix rules); it does not
skip `README.md`, `CLAUDE.md`, or a trailing `~`. A course's auto-discovery also skips a
directory named `reference`. See the `fls-content:content-types`
skill's `resources/file-layout.md#child-auto-discovery` for the exact rule.

## UUID rules (load-bearing — read before creating any file)

1. **Omit `uuid` on new content.** Do not write a `uuid:` field. The author runs `content_save --generate-uuids <path> <site>`, which writes a UUID into each file that lacks one, then commits the changed files. A plain `content_save` refuses content that is missing a uuid, and refuses unless every file it reads is committed to git.
2. **Never edit an existing `uuid:`.** The UUID is the stable identity for the DB row; editing it creates a new row and retires the old one, splitting learners' progress and answers across the two.
3. **Never duplicate a UUID across files.** Two files with the same UUID cause one to silently overwrite the other on `content_save`.
4. **Never hand-create a UUID.** Not even with a UUID4 generator: omit the field, run `content_save --generate-uuids`, let it write the UUID back, then commit the changed files.
5. **This applies to `course_categories.yaml` too.** Each entry in its `categories:` list gets its own `uuid` written back by `content_save --generate-uuids`, exactly like any other file's `uuid:` field. Omit it on a new entry; never hand-edit an existing one.

Example of a **correct** new topic (no uuid field):

```yaml
---
content_type: TOPIC
title: Introduction to Variables
description: Learn what variables are and how to use them.
---

Body content here...
```

After `content_save --generate-uuids`, the file gains a `uuid:` field; commit it.

## Saving from the admin

Staff can also save content from the Django admin, with **Save content** on a content repo. It downloads one branch of the repo and saves the repo's content folder, so before saving:

- **Run `content_save --generate-uuids` yourself, then commit and push.** The admin never writes a uuid: it refuses the save and lists the files that lack one.
- **Keep everything the content uses inside the content folder** (the repo root when none is set). A symlink that points outside the repo refuses the save, and so does a git submodule. Git LFS files are not supported.
- **Commit the `_optimised/` folders** that `content_save` writes, or every admin save encodes those images again.

## Removing content (retire, never delete)

Without `--content-repo`, `content_save` treats the paths it is given as the site's whole source. Any content row it does not find there (a course, part, topic, activity, article, form, page, question, option, category or file) is **retired**: learners no longer see it, but learners' progress and answers on it are kept and educators still see it, marked as retired. With `--content-repo NAME` the paths are that content repo's whole source instead: the save owns every row it writes and retires only the missing rows that repo owns.

- **To remove content, delete it from the source and commit.** Do not leave it in place with a note.
- **Pass every source path in one run.** Without `--content-repo`, running `content_save` on one course folder retires every other course of the site. With `--content-repo NAME`, it retires only the other courses that content repo owns. Either way, a run that would retire a course is refused unless the author adds `--allow-course-retire` (in the admin, ticks **Allow retiring courses**), so do that only when retiring a course is intended. A save from the admin works as `--content-repo` does.
- **A content repo's rows belong to it.** With `--content-repo NAME`, `content_save` refuses to write a live row that another content repo owns, and lists those rows with their owners. Remove the rows from one of the two repos, then run again. The name must be a content repo of the site, or `content_save` refuses and lists the site's repos.
- **To bring content back, restore it with its original `uuid:`** (for example with `git revert`). The next run makes it live again. An image or other asset comes back by its path. A copy with a new UUID is a different item and learners' earlier work does not carry over.

## Quoting price amounts (load-bearing)

Always write a course `price`'s amount fields (`amount`, `sale_amount`, `low_amount`,
`high_amount`) as **quoted strings**, never bare numbers:

```yaml
price:
  kind: fixed
  amount: "1499.00"    # correct — quoted
```

An unquoted `amount: 1499.00` is read through YAML's float parser before validation sees it
(a float can't round-trip a currency amount exactly) and is refused outright. Full field
reference: see the `fls-content:content-types` skill's `resources/course-files.md#course-pricing`.

## HTML-escaping rules

`c-code-block` and `c-equation` bodies are **not** markdown-processed — they pass as raw text through the nh3 sanitiser. Authors must escape these characters:

| Character | Escape as |
|---|---|
| `<` | `&lt;` |
| `>` | `&gt;` |
| `&` | `&amp;` |
| `"` | `&quot;` (code-block only) |

All other widget bodies use standard markdown; escaping is handled automatically.

Full widget syntax details: see the `fls-content:widget-reference` skill.
