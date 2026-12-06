---
flow: publish-course-content
audience: author
url_paths: []
source_files:
  - freedom_ls/content_engine/management/commands/content_save.py
  - freedom_ls/content_engine/management/commands/content_validate.py
  - freedom_ls/content_engine/ignore_list.py
  - freedom_ls/base/git_utils.py
  - freedom_ls/form_engine/models.py
  - docs/product/content-editing-workflow.md
  - claude_plugins/fls-content/commands/init.md
  - claude_plugins/fls-content/commands/validate-content.md
  - claude_plugins/fls-content/skills/content-types/resources/file-layout.md
captured: f8b44dfcd
---

# How to publish course content

Load your committed content files into the learning system, so learners see your changes.

## Who this is for

Course author. You need the content in a git repository, and a terminal on the machine that runs
the learning system. If someone else runs it, hand them the commands on this page.

## Before you start

- Your courses live as Markdown and YAML files in a git repository.
- You know your site's name, as the learning system knows it. Ask whoever runs your learning
  system if you don't.

## What the load checks, and what it changes

The load is the `content_save` command. It reads every file under the folders you give it and
saves them as one change. If any check fails, it saves nothing and tells you what to fix.

What you give the load:

| You give | What it means |
| --- | --- |
| One or more content folders | Every folder your site's content comes from. Several folders, even in different repositories, load together as one save |
| The site name | The site the content belongs to. It comes last, after the folders |
| `--generate-uuids` | Writes an id into each content file that has none. Use it once for new files, then commit the files it changed |
| `--allow-course-retire` | Lets the load retire a course whose files are gone. Without it, such a load is refused |

What the load refuses:

- **Uncommitted files.** Every file under a folder must be committed to git. A modified, staged,
  deleted or untracked file stops the load, and the refusal lists each one. That way the live
  content always matches a commit. A development copy of the learning system skips this check,
  so you can preview edits before committing them.
- **Files without an id.** Each course, topic, form and question keeps a uuid in its front
  matter. The id lets the learning system recognise the item after you edit, move or rename it.
  A new file has none, so the load refuses it until you run with `--generate-uuids`.
- **Overlapping folders.** No folder may be given twice or sit inside another.
- **Content that fails the check.** The load runs the same check as `content_validate` first.

What the load records:

- **The commit.** Each successful load is recorded with the commit of every folder it read. You
  can later tell which version of the content was live at any time. No screen shows this record
  yet.
- **Question versions.** Every change to a quiz question keeps the old wording and records a new
  version, a typo fix included. An attempt keeps the versions the learner was served, so an edit
  reaches only attempts started after it. Stored scores never change. This is how an attempt
  record can show the exact wording a learner saw. See
  [About quiz attempt records](../reference/about-quiz-attempt-records.md).

### Leaving files out

A `.fls-content.yaml` file at the root of the content repository can hold an `ignore:` list. Each
entry is a file or folder path, relative to the repository root. A folder covers everything in it.
There are no wildcards.

```yaml
ignore:
  - notes/planning.md
  - source-material
```

The load, `content_validate` and the offline validator in the `fls-content` plugin all leave these
paths out. Ignored files must still be committed, or the load refuses them.

A file or folder whose name starts with `_` or `.` is skipped too, so a `_drafts` folder never
loads.

### One load covers the whole site

A load treats the folders you give it as everything the site has. Content the site holds that
those folders lack is retired: learners stop seeing it. Nothing is deleted, and learners' records
stay. Give every folder your site loads from in each run. If you leave one out, its content is
retired.
See [How to retire course content](retire-course-content.md) to retire content on purpose, and to
bring it back.

## Steps

1. Edit your content files, then check the content folder. Replace `<content folder>` with the
   folder that holds your courses. The check takes one folder at a time.

   ```bash
   uv run python manage.py content_validate <content folder>
   ```

   The check prints nothing when the content is valid, apart from warnings. A warning, such as
   a scored question with no `explanation`, doesn't stop the load. An error names the file, the
   field and the problem.

2. Commit your changes.

   ```bash
   git add <the files you changed>
   git commit -m "Reword the module 2 quiz"
   ```

3. Load the content. Replace `<content folder>` and `<site name>` with your own values. Give
   every folder your site loads from, separated by spaces, before the site name.

   ```bash
   uv run python manage.py content_save <content folder> <site name>
   ```

   If you added files, the load stops and lists each one that lacks an id:

   ```text
   ❌ content_save found 2 missing uuids.

   ...

   Run again with --generate-uuids, then commit the changed files.
   ```

   If anything is uncommitted, the load stops and lists it:

   ```text
   ❌ content_save loads only committed content: 1 uncommitted file.

   Source path: <content folder>
     modified  <content folder>/my_course/1. intro/content.md

   Commit or remove these files, then run again.
   ```

   Fix what the message says, then run the load again.

4. If the load asked for ids, run it once with `--generate-uuids`, then commit the files it
   changed.

   ```bash
   uv run python manage.py content_save <content folder> <site name> --generate-uuids
   git add <content folder>
   git commit -m "Add content ids"
   ```

   Commit straight away. The next load refuses the files the flag changed until you do.

## Result

The load ends with a summary. This example shows one new question and one reworded one:

```text
Retired: 0. Un-retired: 0.
Question versions: 1 new, 1 revised, 24 unchanged
  <content folder>/my_course/3. quiz/1. basics.yaml: v1 → v2 (question)
✓ Successfully saved all content for site: <site name>
Images: 2 seen (2 optimised).
```

- **Retired** counts what the load took away from learners because its files are gone. Check it
  is 0 unless you meant to remove something. **Un-retired** counts what came back.
- **Question versions** counts the questions that are new, changed and unchanged. Each changed
  question gets its own line, with its old and new version numbers and what changed, such as
  `question`, `options` or `explanation`.

Learners see the new content straight away. A quiz attempt already under way keeps the questions
it started with.

## Related pages

- [How to retire course content](retire-course-content.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [How to set a quiz time limit](set-a-quiz-time-limit.md)
- [How to draw quiz questions from a pool](draw-quiz-questions-from-a-pool.md)
- [Course author pages](index.md)
