# Manual page standard

Every manual page, `index.md` and audience index follows this file. Every example uses placeholders: replace each with the project's own value.

The manual has two kinds of page. A **task page** walks the reader through a task, and a manual
flow produces it. A task page for an actor who works outside the browser is a **settings page**.
A **concept page** explains a subject that task pages rely on, and is written from the source. The reader should finish a page able to decide for themselves, wherever the
task leaves a decision to them.

A **shared page** is a task page that holds one **route**, the screens a reader passes through to
reach a screen, and that other task pages link from a linked step.

## File location

- A task page: `<Manual directory>/<audience folder>/<page-slug>.md`. The slug is kebab-case.
- A concept page: `<Manual directory>/reference/<page-slug>.md`, whichever audiences use it. Each
  concept page lives once, in `reference/`, never in an audience folder.
- Images: `<Manual directory>/images/<folder>-<page-slug>-NN.png`, where `<folder>` is the
  page's folder (`reference` for a concept page) and `NN` is the zero-padded step number. The compressor may have changed the extension, so link the file name
  that exists.
- Diagrams: `<Manual directory>/images/<folder>-<page-slug>-<name>.drawio.svg`, where `<name>` is
  a kebab-case word for what the diagram shows, such as `lifecycle`.

## Front matter

Every page opens with YAML front matter holding these keys, in this order:

| Key | Holds |
| --- | --- |
| `kind` | `concept`. Only on a concept page |
| `flow` | The flow id from the flow map. Task pages only |
| `audience` | The audience folder name. On a concept page, a list of every audience folder whose readers use the page, one `  - <audience folder>` line each |
| `part` | `N of M`. Only in a flow with more than one acting audience |
| `url_paths` | Each URL path the page visits, with ids written as `<id>`. Task pages only |
| `source_files` | The files the page's statements were checked against |
| `captured` | The short commit hash of the code the run saw |
| `upstream_flow` | The upstream flow id. Only on a page of an inherited flow, one the project's flow map layers on `Upstream flow map` |
| `ends_on` | The name of the screen a shared page's route ends on, written as the linked step names it, such as `ends_on: <screen name>`. Required on a shared page, absent on every other page |

On a task page, `source_files` comes from the file named by `Page sources guide`. Read it, then
list the files it points to for each path in `url_paths`, and add each file read to explain a
choice. On a concept page, list each file the explanation was read from.

## Task page shape, in order

1. The front matter.
2. `# How to <task>`, then one line on what the reader achieves.
3. **Who this is for**: names the audience by its `<reader-facing name>`. On a page that carries
   a roles table, the table says which roles can do the task. On any other page, when only some of
   the audience can do the task, a sentence after the audience names the role or permission it
   needs.
4. The roles table, on a page whose audience is in `Role table audiences`. See "The roles table".
5. **Before you start**: one link to each prerequisite page. Leave the section out when there
   are none.
6. The choice section, on a page where the reader chooses a value. See "Explaining a choice".
7. Numbered steps. Each has one action and one screenshot, except a linked step. A step where
   nothing changes on screen may skip the screenshot. The first step is a linked step when a
   shared page's route reaches the screen the task starts on. Otherwise it opens that screen from
   the screen the reader sees after signing in, through the navigation they would use. A later
   part's first step follows the same rule, and otherwise opens that screen from where the
   previous part left the reader, or from the navigation when the reader arrives later. Images
   keep their step numbers, so a page whose step 1 is a linked step has no `-01` image.
   An actor who works outside the browser gets a settings page instead: see "Settings page
   shape".
8. **Result**: what the reader sees when the task is done.
9. **Related pages**: three to five links.

A step's image sits on its own line. Its italic caption sits on its own line under a blank line,
and names the acting user. The blank line is what puts the caption below the image: without it
the two render side by side.

```markdown
1. On the **<page name>** page, select **<control>**.

   ![<what the image shows>](../images/<audience folder>-<page-slug>-01.png)

   *As <reader-facing name>: <what the reader sees>.*
```

### Linked steps

A linked step brings the reader to a screen by a route a shared page already walks. It has this
shape:

```markdown
1. <action naming <ends_on>> (see [<shared page title>](<slug>.md)).
```

The step contains the shared page's `ends_on`, in bold when it is an on-screen label. It has no
screenshot and no orientation sentence. It may sit anywhere in the steps. A shared page may open
with a linked step of its own, two levels deep at most.

### The roles table

A page whose audience is in `Role table audiences` carries a table of the roles that can do the
task, under the heading `## Who can do this`, placed after **Who this is for**. A shared page
carries one too.

- The columns are **Role** and **Can do this**.
- The rows come from the file named by `Permission sources guide`: every role it lists, in its
  order.
- A cell takes one of four forms, written in words and never as symbols: `Yes`, `No`,
  `Yes, <limit>` and `Yes, with another role that opens <screen>`.
- One line under the table links the concept page the guide names.
- `source_files` lists every file the table was read from.

```markdown
## Who can do this

| Role | Can do this |
| --- | --- |
| <role> | Yes |
| <role> | Yes, <limit> |
| <role> | No |

[About <subject>](../reference/<page-slug>.md) says what each role covers.
```

### A missing permission

Where the screen shows a disabled or hidden control to a reader without a permission, such as a
greyed-out **<control>**, the step that meets it says so, names the role that removes it, and
links the page the guide names for giving roles. The note stays on the task page.

### Several tasks on one page

One audience's closely related tasks on the same screens share a page, such as starting a thing
and answering one. The title names the broad task. Each task gets its own `##` heading, written
as the task, with its own numbered steps. Step images still number through the page.

A shared page is never merged into a page of grouped tasks. A grouped page links a shared page
like any other.

A task with several ways in lists each way, shortest first, and says when each one suits.

## Settings page shape, in order

An actor whose persona never signs in, such as a course author who sets a quiz's options, gets a
settings page. It says what each setting does, which values it takes and what people see. It
never says how the setting is entered: no file, file format, command, version control or load.
That mechanism lives once, in a technical concept page for the audience, linked under **Related
pages**.

1. The front matter, with `url_paths: []`.
2. `# How to <task>`, then one line on what the reader achieves.
3. **Who this is for**: the audience's `<reader-facing name>`.
4. `## Settings`: one table of every setting the page covers, with the columns **Name**,
   **Type**, **Description**, **Required** and **Examples**. Name is the setting as the reader
   writes it, in code formatting. Type names what the reader writes: a kind of value in plain
   words, such as whole number, list of whole numbers or text, or, for a setting with a fixed set
   of values, each exact value in code formatting, such as `true` or `false`, or `dashboard` or
   `logout`. A word that paraphrases a value, such as "yes or no" for `true` or `false`, is wrong:
   a reader who writes it gets an error. Description says what the setting does and what happens when it is left out.
5. One section per behaviour, such as how two settings combine. Each section opens with the rows
   of the settings table it discusses, repeated, so the reader never scrolls back up.
6. `## What is checked`: the values a setting must have to be accepted, in plain words, such as
   "a whole number from 1 to 525600". Never quote a tool's error output.
7. `## What learners see`, `## What educators see`, as the settings affect them: each change
   on screen, with a screenshot. Reuse the image a paired browser page in the same flow already
   shows when it fits; capture a new one when none does.
8. **Result** and **Related pages**.

## Writing for the audience

- **Plain words for the audience.** Write in the words the reader uses for the task. An audience
  that is not technical reads what a setting does, its limits and what people see, never the
  files, formats, commands or ids behind it.
- **One technical page per audience.** Mechanism the audience needs once in a while, such as how
  content is loaded or which files are skipped, goes in a single concept page for that audience.
  Every other page links it instead of repeating it.
- **Name a term in full.** A word with two readings, such as "cap" or "limit", is named in full
  or glossed in brackets where it first appears: "the attempt limit (the most attempts a learner
  can submit)". A short name that only the writer knows is replaced by its full name.
- **Show what the reader sees.** A sentence about something on screen has a screenshot beside it.

## Repeat or link

- A route becomes a shared page when three or more pages would open with it, or when it is three
  or more steps long and two or more pages use it.
- A task's own action steps are never moved to a shared page.
- A passage of more than two sentences that would appear on two pages lives on one, and the other
  links it.
- May repeat: a linked step's screen name, a first-use gloss of a term, and the missing-permission
  note.

## Diagrams

A process that runs over time, or a rule that branches, gets a diagram beside its explanation: a
timeline for a sequence of events, a flowchart for a decision. A concept page that explains a
lifecycle has one. Draw it through the skill named by `Diagram skill`; with that key blank, write
the steps as a numbered list instead.

- Save it as a `.drawio.svg` under the diagram file name above, and link it like a screenshot,
  with alt text and an italic caption under a blank line. The caption says what the diagram
  shows, such as `*How a quiz attempt runs, from start to marking.*`
- Label boxes in the page's own words. Keep to about eight boxes.
- The page's text still carries the whole explanation, so nothing depends on the diagram.

## Explaining a choice

A step that asks the reader to pick a value is a choice. The page explains every choice before
its steps, in a section headed for what is chosen, such as `## What the settings mean`.

- **Each option.** Say what it allows or prevents, for whom, and when a reader would pick it. A
  table suits a list of options.
- **Each term on the screen.** Explain a term where it first appears. A value that stands for
  another value, such as an inherited or default one, says where the value comes from, level by
  level in order, and what it is when nobody has set anything.
- **What the choice leaves alone.** Say what stays possible or impossible whichever option the
  reader picks.
- **The meaning comes from the source.** Read the files that decide what each option does. The
  screen shows the label, and seldom the effect.
- **Steps say "choose".** The step names the control and tells the reader to choose. The value
  the run picked appears as an example, marked as one: "This example chooses **<value>**, which
  <effect>."
- **A long explanation gets a concept page.** When a subject needs more than a short table, or
  several pages need it, link its concept page instead of repeating it.

## Concept page shape, in order

1. The front matter, with `kind: concept`.
2. `# About <subject>`, then one line on what the reader will understand.
3. **Who this is for**: names each audience in `audience` by its `<reader-facing name>`, and
   what each uses the page for.
4. The explanation, under headings that name what they explain. Use a table for a set of
   options, roles or levels: one row each, with what it allows.
5. **Related pages**: the task pages that rely on this page.

A concept page has no steps. A screenshot is optional, and follows the image and caption layout
above.

## Writing rules

- Write in the second person, active voice, with imperative steps.
- The step that first brings the reader to a screen ends with an orientation sentence, such as
  "The **<screen name>** page lists every <thing> you can open." Write it once per screen per
  page. It never restates the click.
- Say where before what: "On the **<page name>** page, select **<control>**."
- Put UI labels in bold, exactly as the screen shows them. Name icons in words.
- Name the whole area that responds. When a card or row is the link, the step says to select the
  card or row. It also names any control inside that goes somewhere else, and where.
- Keep sentences to about 20 words or fewer. Never use "simply" or "just".
- Keep URL paths, HTTP codes and model or code names out of the body. They belong in the front
  matter only. A key, flag or command the reader types outside the browser is their on-screen
  label: put it in code formatting in the body.
- Use the terms in the files named by `Vocabulary`. Where two terms compete, the vocabulary wins.
- Let the step text carry the whole instruction. Nothing may depend on the image.
- Write alt text under 155 characters that says what the image shows. Never begin with
  "Image of".
- Link only pages and images inside the manual directory. A project manual built on an upstream
  manual stands alone.
- Link the page written for the reader's own audience. A page for one audience links another
  audience's page only for what that other audience does. Any page may link a concept page in
  `reference/`.

## Flows with more than one acting audience

A flow gives each acting audience its own page, in the order things happen.

- Each page opens, straight after the intro line, with "Part N of M" and links the previous and
  next parts.
- Each page ends with a "What happens next" line that links the other audience's page.
- The `part` front-matter key holds `N of M` on each of them.

## Index rules

- `index.md` holds a heading, a short intro, then one `##` section per topic, as the flow map's
  `Topic` fields name them, in the order a new user needs them. A topic section lists:
  - each page of a one-actor flow, and each concept page on the topic, as a bullet: the page
    title as a link, then a one-line summary;
  - then each flow with more than one actor, as a `####` heading named for the flow's
    task, then a numbered list of its pages in part order, each the page title as a link, then
    the acting audience's reader-facing name in brackets.

  A last section, `## By role`, links each audience index by its reader-facing name, then
  **Reference**, linking `reference/index.md`.
- A shared page is listed like any task page, under its flow's `Topic`.
- Each audience index holds a heading, a short intro and one line per task page: the page title
  as a link, then a one-line summary. Order the lines the way a new user needs them, first tasks
  first. Below them, a `## Reference` section lists, in the same shape, each concept page whose
  `audience` names that audience.
- `reference/index.md` holds a heading, a short intro and one line per concept page, in the same
  shape.
- A new `index.md`, audience index or `reference/index.md` starts with the heading and intro only.
- Every task page must be listed in its audience index and in `index.md`, every concept page in
  `reference/index.md`, in `index.md` and in the index of each audience it names, and every index
  in `index.md`.

## Refresh rule

When the page already exists, rewrite it from the new run. Keep each existing sentence that still
matches the screen and this standard, word for word. Replace a sentence only when it no longer
matches. Update the images, and delete an image the page no longer links. The git diff is the
only record of what changed.
