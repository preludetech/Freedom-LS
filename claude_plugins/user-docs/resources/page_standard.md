# Manual page standard

Every manual page, `index.md` and audience index follows this file. `document_flow` reads it
before it writes. Every example uses placeholders: replace each with the project's own value.

## File location

- A page: `<Manual directory>/<audience folder>/<page-slug>.md`. The slug is kebab-case.
- Images: `<Manual directory>/images/<audience folder>-<page-slug>-NN.png`, where `NN` is the
  zero-padded step number. The compressor may have changed the extension, so link the file name
  that exists.

## Front matter

Every page opens with YAML front matter holding these keys, in this order:

| Key | Holds |
| --- | --- |
| `flow` | The flow id from the flow map |
| `audience` | The audience folder name |
| `part` | `N of M`. Only in a flow with more than one acting audience |
| `url_paths` | Each URL path the page visits, with ids written as `<id>` |
| `source_files` | The templates and view modules that render those paths |
| `captured` | The short commit hash of the code the run saw |

`source_files` comes from the file named by `Page sources guide`. Read it, then list the files it
points to for each path in `url_paths`. A blank `Page sources guide` ends the run
`status: blocked · needs: Page sources guide`.

## Page shape, in order

1. The front matter.
2. `# How to <task>`, then one line on what the reader achieves.
3. **Who this is for**: names the audience by its `<reader-facing name>`.
4. **Before you start**: one link to each prerequisite page. Leave the section out when there
   are none.
5. Numbered steps. Each has one action and one screenshot.
6. **Result**: what the reader sees when the task is done.
7. **Related pages**: three to five links.

A step's image sits on its own line, followed directly by an italic caption line:

```markdown
1. On the **<page name>** page, select **<control>**.

   ![<what the image shows>](../images/<audience folder>-<page-slug>-01.png)
   *As <reader-facing name>: <what the reader sees>.*
```

## Writing rules

- Write in the second person, active voice, with imperative steps.
- Say where before what: "On the **<page name>** page, select **<control>**."
- Put UI labels in bold, exactly as the screen shows them. Name icons in words.
- Keep sentences to about 20 words or fewer. Never use "simply" or "just".
- Keep URL paths, HTTP codes and model or code names out of the body. They belong in the front
  matter only.
- Use the terms in the files named by `Vocabulary`. Where two terms compete, the vocabulary wins.
- Let the step text carry the whole instruction. Nothing may depend on the image.
- Write alt text under 155 characters that says what the image shows. Never begin with
  "Image of".
- Put an italic caption directly under each image. It names the acting user, for example
  `*As <reader-facing name>: ...*`.
- A step where nothing changes on screen may skip its screenshot.

## Flows with more than one acting audience

A flow gives each acting audience its own page, in the order things happen.

- Each page opens, straight after the intro line, with "Part N of M" and links the previous and
  next parts.
- Each page ends with a "What happens next" line that links the other audience's page.
- The `part` front-matter key holds `N of M` on each of them.

## Index rules

- `index.md` holds a heading, a short intro and one link per audience index, using the
  reader-facing name.
- Each audience index holds a heading, a short intro and one line per page: the page title as a
  link, then a one-line summary. Order the lines the way a new user needs them: first tasks
  first.
- When `index.md` or an audience index is missing, create it with the heading and intro only,
  then add the page.
- Every page must be listed in its audience index, and every audience index in `index.md`.

## Refresh rule

When the page already exists, rewrite it from the new run. Keep each existing sentence that still
matches the screen, word for word. Replace a sentence only when the screen no longer matches it.
Update the images, and delete an image the page no longer links. The git diff shows the change.
Leave no marker comments.
