---
kind: concept
audience:
  - author
  - admin
source_files:
  - freedom_ls/content_engine/management/commands/content_save.py
  - freedom_ls/content_engine/models/content_repos.py
  - freedom_ls/content_engine/admin.py
  - freedom_ls/content_engine/tasks.py
  - freedom_ls/content_engine/repo_clone.py
  - freedom_ls/content_engine/management/commands/content_validate.py
  - freedom_ls/content_engine/ignore_list.py
  - freedom_ls/base/git_utils.py
  - freedom_ls/form_engine/models.py
  - claude_plugins/fls-content/commands/init.md
  - claude_plugins/fls-content/commands/validate-content.md
  - claude_plugins/fls-content/skills/content-types/resources/file-layout.md
captured: 66b3c1e3c
---

# About loading course content

Understand how course content gets from your files into the learning system: what the load
checks, what it changes and how to run it.

## Who this is for

- **Course author**, when you work with the content files yourself, or need to know why a
  publish was refused.
- **Administrator**, who runs the load for authors who don't, or saves a content repo from the
  Admin Panel.

Most course author pages leave all of this out. They describe each setting and what it does.
This page covers the mechanism behind them.

## How it works

Your courses are Markdown and YAML files in a git repository. Loading reads those files and
saves them into the learning system's database, where learners see them.

There are two ways to load:

- **From the Admin Panel.** Staff save one branch of a content repo.
  [How to save a content repo](../admin/save-a-content-repo.md) gives the steps, and
  [Saving from the Admin Panel](#saving-from-the-admin-panel) below says how it differs.
- **On the server.** Someone runs the `content_save` command, which most of this page describes.

Either way, these rules hold:

- **Everything loads at once.** A load reads every content folder of the site and saves them as
  one change. If any check fails, nothing is saved, so learners never see half a change.
- **The files are the whole site.** Content the site holds that the folders lack is retired, so
  a folder left out of a load retires everything in it. See
  [How to retire course content](../author/retire-course-content.md). A load saved as one content
  repo is the exception: it covers only that repo's content. See
  [Several content repos on one site](#several-content-repos-on-one-site).
- **Only committed content loads.** The live content always matches a commit, so you can tell
  which version of a course a learner saw.
- **Every item keeps an id.** The load uses it to recognise content after you edit, move or
  rename it. See [About content ids](about-content-ids.md).

## What the load checks, and what it changes

Both ways run the same checks. On the server, the load is the `content_save` command. It reads
every file under the folders you give it and saves them as one change. If any check fails, it
saves nothing and tells you what to fix.

What you give the load:

| You give | What it means |
| --- | --- |
| One or more content folders | Every folder your site's content comes from. Several folders, even in different repositories, load together as one save |
| The site name | The site the content belongs to. It comes last, after the folders |
| `--generate-uuids` | Writes an id into each content file that has none. Use it once for new files, then commit the files it changed |
| `--allow-course-retire` | Lets the load retire a course whose files are gone. Without it, such a load is refused |
| `--content-repo <repo name>` | Saves the folders as one of the site's content repos. The load covers only that repo's content |

What the load refuses:

- **Uncommitted files.** Every file under a folder must be committed to git. A modified, staged,
  deleted or untracked file stops the load, and the refusal lists each one. That way the live
  content always matches a commit. A development copy of the learning system skips this check,
  so you can preview edits before committing them.
- **Files without an id.** Each course, topic, form and question keeps a uuid in its front
  matter. The id lets the learning system recognise the item after you edit, move or rename it.
  A new file has none, so the load refuses it until you run with `--generate-uuids`.
- **Overlapping folders.** No folder may be given twice or sit inside another.
- **A course address already in use.** A course file can set its `slug`, the last part of the
  course's web address. The load refuses a slug that another course on the site holds, a retired
  course included.
- **Content that fails the check.** The load runs the same check as `content_validate` first.

What the load writes into your files:

- **Ids and a course's `slug`**, only when you give `--generate-uuids`. Commit the files afterwards.

A course file with no `slug` gets one on its first load, made from the course title. From then on
the course keeps its web address when you change its title, whether or not the file holds the
`slug`. To change the address, write the new `slug` in the file.

What the load records:

- **The commit.** Each successful load is recorded with the commit of every folder it read. You
  can later tell which version of the content was live at any time. A save from the Admin Panel
  shows its commit in the repo's **Saves** list. No screen shows the commits of the command's loads
  yet.
- **Question versions.** Every change to a quiz question keeps the old wording and records a new
  version, a typo fix included. An attempt keeps the versions the learner was served, so an edit
  reaches only attempts started after it. Stored scores never change. This is how an attempt
  record can show the exact wording a learner saw. See
  [About quiz attempt records](about-quiz-attempt-records.md).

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
retired. [How to retire course content](../author/retire-course-content.md) says what retiring
does for learners and educators.

### Several content repos on one site

A site can take its content from more than one git repository, each with its own team. Staff add
each one in the admin, under **Content repos**, with a name. Adding a repo there loads nothing:
you still save its content, from the Admin Panel or with `content_save`.

A save from the Admin Panel, or a load given `--content-repo` and a repo name, saves the content as
that repo:

- **The repo owns what it loads.** Each item the load writes belongs to that repo from then on.
- **Only that repo's content is retired.** Content the repo loaded before and no longer has is
  retired. The site's other content is left alone, so you don't give the other repos' folders.
- **Another repo's content is refused.** A load that would overwrite live content another repo
  owns stops before it changes anything, and lists each item with the repo that owns it. To move
  content to another repo, first retire it from the repo that holds it.

```bash
uv run python manage.py content_save <content folder> <site name> --content-repo <repo name>
```

A repo name the site lacks stops the load, and the message lists the site's content repos.

### Saving from the Admin Panel

**Save content** on a content repo downloads the latest commit of one branch from the git host and
loads the repo's content folder. It differs from the command in these ways:

- **The ids must be in the files already.** It never writes an id. A file without one stops the save.
  Run `content_save --generate-uuids` on your own copy, commit and push first.
- **Only pushed content loads.** The save reads the git host, so a commit you haven't pushed isn't in
  it.
- **Git LFS files are not supported.** The download holds only the small pointer file git keeps in
  their place. Commit images, audio and PDFs to the repository itself.
- **A link that leads outside the repository stops the save**, and the reason lists each one. So does
  a git submodule.
- **Optimised images are worth committing.** A load writes smaller copies of your images into
  `_optimised` folders. When those are not in the repository, every save makes them again and takes
  longer.
- **Allow retiring courses** does what `--allow-course-retire` does.

The save shows four counts in place of the command's summary:

- **Created** counts items the site didn't have.
- **Updated** counts every item that was already live and is still on the branch, changed or not.
- **Retired** counts items the branch no longer has.
- **Un-retired** counts items that were retired and are back.

Each item counts once. An item is anything a load can retire: a course, part, topic, activity,
article, quiz or form, page, text block, question, option, course category or file.

## Load content, step by step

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

### The load's summary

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

## Retire and restore content in the files

To retire content, remove its file, folder or YAML section, commit, and load. To retire a
question, delete its section from the page file, from its `---` line to the line before the next
`---`. To retire an option, delete its entry from the question's `options:` list.

```bash
git rm -r "<content folder>/my_course/01. Getting Started/02. what-to-expect"
git commit -m "Retire the What to expect topic"
uv run python manage.py content_save <content folder> <site name>
```

A load that would retire a whole course stops before it changes anything and names the course:

```text
❌ content_save would retire 1 course, which closes it to every learner.

Courses no source path names:
  <course title> (<course uuid>)

Restore the course files, or run again with --allow-course-retire.
```

If you meant it, run the load again with `--allow-course-retire`. If not, check you gave every
folder the site loads from.

To bring content back, restore its files with their original `uuid`, from the commit before you
removed them, then load:

```bash
git checkout <commit before the removal> -- "<content folder>/my_course/01. Getting Started/02. what-to-expect"
git commit -m "Bring back the What to expect topic"
uv run python manage.py content_save <content folder> <site name>
```

A file retyped and given a new id with `--generate-uuids` loads as new content, and the old copy
stays retired.

The summary's first line counts what was retired and brought back, by kind:

```text
Retired: 2 (Topic 1, FormQuestion 1). Un-retired: 0.
```

A course shows as `Course`, a course part as `CoursePart`, a quiz or form as `Form`, a page as
`FormPage`, a question as `FormQuestion` and an option as `QuestionOption`. A load that fails or
is refused prints no count and retires nothing.

## Related pages

- [How to save a content repo](../admin/save-a-content-repo.md)
- [How to retire course content](../author/retire-course-content.md)
- [About content ids](about-content-ids.md)
- [About quiz attempt records](about-quiz-attempt-records.md)
- [How to set a quiz time limit](../author/set-a-quiz-time-limit.md)
- [How to draw quiz questions from a pool](../author/draw-quiz-questions-from-a-pool.md)
