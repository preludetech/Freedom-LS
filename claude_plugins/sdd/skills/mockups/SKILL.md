---
name: mockups
description: Mockups of a page change as `.drawio.svg` files, drawn low-fidelity inside the app's real page shell. Use when an idea, spec or user asks for a mockup, wireframe or screen sketch, when you are about to draw a page in draw.io, and when feedback on a mockup arrives.
allowed-tools: Read, Write, Edit, Bash, Glob, Grep
---

# Mockups

A mockup answers one question for the person approving a spec: **what will I see, and where?**
It is low fidelity (flat boxes, grey bars for text the change does not touch), but it is always
drawn **in context**: the whole page, inside the app's own shell, with the changed area in full
and marked. Someone who has never read the spec opens the file and knows what screen it is, who
sees it, how they get there, and what is new.

## Inputs

- **The spec or idea**, and the directory it lives in. Mockups are written beside it.
- **The app shells file**: the `App shells` value under `## Mockup Hooks` in
  `.claude/sdd/config.md`. It describes each page shell the app has (top bar, sidebar or outline,
  content column), its components, its colours and the click paths to common pages. When the key
  is blank or absent, read the project's base templates for the same facts, and write what you
  learned at the top of your first build script.
- **The current templates** of every page the change touches.

## Rules

1. **In context.** Draw the full page at 1280px wide inside its real shell: top bar, sidebar or
   outline, back link, page header, tabs, with their real labels and the active item set. Parts of
   the page the change leaves alone are drawn at low fidelity: real headings and card titles,
   grey bars for body text. The changed area is drawn in full with real copy.
2. **Draw what exists.** Read the current template of each page before drawing it, and draw only
   components the shells file or the templates show. Use the page's real wording for headings,
   buttons and verdicts. When the spec assumes a page, column or component the templates do not
   have, draw what is really there, outline the spot in red, and write a **Spec mismatch** note
   naming both.
3. **Mark what is new.** Existing UI is drawn in the app's own neutral colours. Each new or
   changed element gets an orange outline and a number (`highlight`), and each number has a note
   in the notes column to the right of the page.
4. **Notes speak to the reader.** A note says what the element is, when it shows and when it
   does not, and its exact wording, in the words the user sees. Template names, CSS classes,
   flags and field names belong in the spec.
5. **A title block opens every file**: "Mockup N of M · <spec name>", the screen's name, then
   rows for *Who sees it*, *How to get there* (the click path from the sidebar or home page),
   *What changes* (one sentence) and *Spec section*. The legend follows it.
6. **States side by side.** When a screen has variants (before and after, pass and fail, an
   error), draw each in its own labelled `frame`, left to right, all at the same scale. A dialog
   or sheet is drawn over its page under a `scrim`, with an arrow from the control that opens it.
7. **One cast of sample data.** Pick one learner, one course, one quiz and one set of numbers,
   and use them in every file of the set so the screens tell one story.
8. **One file per screen or flow**, named `mockup_<n>_<audience>_<screen>.drawio.svg`, numbered
   in the order a reader should take them. A new set replaces the old one: remove superseded
   files.

## Steps

### Step 1: Inventory

List every screen the spec changes. For each, write down: its template path, who sees it, the
click path to it, the shell it sits in, where on the page the change lands, and each state the
spec describes. Group the screens into files (Rule 8).

Done when every requirement in the spec that a user can see is on the list, and each one has a
template you have read.

### Step 2: Build

Write one Python build script per file under `.sdd-work/mockups/` in the project (it is
gitignored; keep it under the home directory, see Step 3). Import the helper:

```python
import sys
sys.path.insert(0, "${CLAUDE_PLUGIN_ROOT}/scripts")
from drawio_mockup import Mockup
```

`drawio_mockup.py` holds the primitives (`rect`, `text`, `text_bars`, `button`, `badge`, `field`,
`circle`, `table`, `arrow`) and the mockup furniture (`title_block`, `legend`, `highlight`,
`marker`, `note`, `frame`, `scrim`); its docstrings give the arguments. Lay the file out as:
title block across the top, the page (or frames) below it on the left, the notes column to the
right of the page, notes ordered top to bottom by number. `note` returns its bottom edge: place
each note at `max(<its element's y>, <previous note's bottom> + 16)` so it sits level with its
element and never overlaps the note above. Text boxes clip what does not fit, so size a box from
`text_width` with room to spare. Write a function per shell region, in one module the set's
scripts share, so every file and frame draws the shell the same way.

Done when the script saves `<name>.drawio` without error.

### Step 3: Export and look

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/export_mockup.sh .sdd-work/mockups/<name>.drawio "<spec dir>/<name>.drawio.svg"
```

It writes the `.drawio.svg` (draw.io can open and edit it) and a PNG preview beside the source.
Read the PNG and check:

- every text fits its box: nothing clipped, wrapped mid-word or overlapping;
- each number sits on its element and its note sits level with it;
- the shell matches the shells file: sidebar items, active item, top bar, column widths;
- the page reads without the spec open.

Fix the script and export again until every check passes.

Done when the PNG passes every check above.

### Step 4: Self-check

Before reporting, answer each question for every file; a "no" sends you back to Step 2.

- Could a person who has never seen the spec say which screen this is and how to get to it?
- Is every element the spec adds or changes on this screen outlined and numbered?
- Is every unmarked element something the app shows today?
- Does every note use the user's words, with the exact copy?
- Do the sample data match across the set?

Report the files in order with one line each, and list every Spec mismatch note.
