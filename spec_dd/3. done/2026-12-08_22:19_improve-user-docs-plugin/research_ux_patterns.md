# Research: reader-facing UX patterns for the user manual

Spec: `improve-user-docs-plugin`. Topic: `ux_patterns`.

Method note: web search found no NN/g article specific to help documentation. The scanning findings below are NN/g's general web-reading research, which applies to manual pages. The other points come from style guides and Diataxis. Where a recommendation is my inference rather than a sourced finding, it is marked "(inference)".

## 1. How readers use help pages

Sources:
- https://www.nngroup.com/articles/how-people-read-online/
- https://nngroup.com/articles/website-reading
- https://nngroup.com/articles/text-scanning-patterns-eyetracking/
- https://www.nngroup.com/articles/F-shaped-pattern-reading-web-content/
- https://diataxis.fr/how-to-guides/

Findings:
- Users scan. The original NN/g test found 79% always scanned a new page and 16% read word by word. NN/g says the findings still hold after 20+ years.
- Reading depends on task, experience, layout and content type. The F-pattern is a failure mode (readers miss content because of how the text flows), not a target. The **layer-cake** pattern (eyes jump heading to heading, and dip into text under the relevant one) is the most effective way to scan.
- Diataxis separates a how-to guide (goal-oriented, directions to a result) from reference (facts to look up). This matches the page standard's task page vs concept page split.

Patterns to adopt:
- Make headings carry the content. A reader skimming headings should see: Who this is for, Before you start, What this page shows, Steps, Result. The current standard already orders the page this way.
- Front-load every heading and step with the keyword or action ("Give the role", not "Now we will look at roles").
- Put the yes/no answer (can I do this?) in the first screen, above the steps. This is where the role table goes (section 5).
- Keep each paragraph to one idea and each step to one action, as the standard already requires.
- Keep how-to pages free of explanation. Move long "why" content to a concept page and link it. This is already in the standard's "A long explanation gets a concept page".

Avoid:
- Explanatory paragraphs in the middle of steps. Readers scanning for the next action skip them.
- Headings such as "Overview" or "Introduction" that say nothing.

## 2. A linked "go to X first" step

Sources:
- https://developers.cloudflare.com/style-guide/documentation-content-strategy/component-attributes/prerequisites/index.md
- https://docs.databricks.com/aws/en/internal/docs-content-model/page-sections/prerequisites
- https://microsoft.github.io/edge-ai/project-planning/templates/prerequisites-content-guidelines

Findings:
- Cloudflare: prerequisites belong in how-to and tutorial pages, before the first step. Write them as a bulleted list. When there is only one, write a single sentence.
- Databricks and Microsoft both treat prerequisites as a named page section, not hidden content.

Options compared:

| Pattern | Good for | Weakness |
| --- | --- | --- |
| Inline link inside step 1 ("Open the Educator interface (see [Open the Educator interface](...))") | A short, always-needed hop of one or two clicks that most readers already know | The reader who needs it must find it mid-step. Easy to miss when scanning |
| **Before you start** section with links | Required state: a permission, a role, a prior task, data that must exist | Costs a section for pages with no prerequisites |
| Collapsible "How to get here" | Long optional detail | Hides content from scanners and from search. Markdown has no portable collapsible except raw `<details>`, which the manual renderer may not support (inference) |

Recommendation for the page standard:
- Use **Before you start** for anything the reader must have or be before step 1: a permission, a role, a finished task. One link each, as the standard already says. Keep the section to one line when there is one item.
- For "how do I reach this screen", use a **single inline link in step 1**, written as a navigation sentence: "Open the **Educator interface** ([how to](navigate-to-educator-interface.md)), then select **Courses**." The link is a shortcut for readers who do not know the route, and the step still names the control, so the instruction does not depend on the link.
- Avoid pasting the full navigation steps (sign in, open menu, select interface) into each page. That is the repetition the idea complains about. Put them once in `navigate-to-educator-interface.md` and link.
- Avoid collapsibles for required content. Use at most for optional detail (inference).
- Avoid a chain of three or more "first read this page, then that page" links. Readers lose the task. If a task needs more than two prerequisite pages, give a short ordered list in **Before you start** with the expected state ("You can see the **Courses** list").
- Say what state the reader should be in after the linked page ("You are on the **Courses** page"), so a reader who comes back from the link can resume.

## 3. Breadcrumb-style "where you are" lines

Sources:
- https://www.nngroup.com/articles/breadcrumbs/
- https://nngroup.com/articles/breadcrumb-navigation-useful
- https://www.w3.org/WAI/WCAG21/Understanding/location
- https://www.w3.org/WAI/WCAG22/Techniques/general/G65.html

Findings:
- NN/g: breadcrumbs should show location in the hierarchy, not the reader's history.
- WCAG 2.4.8 "Location" lists breadcrumbs as a technique to tell users where they are.

Two uses, which should not be confused:
1. The manual page's own location in the manual (breadcrumbs on the docs site). That is the site generator's job, not the page body.
2. The location in the **product** that the task starts from. This is the useful one for the page standard.

Pattern to adopt:
- A one-line **Where you are** orientation at the start of the steps or right after **Before you start**, written as a product path with bold labels and `>` separators: "**Educator interface** > **Organisation** > **Roles**". It is a location, not a history.
- Repeat it in a shorter form at the start of each major step group when the reader moves screens ("On the **Roles** page, ...") which the standard's "Say where before what" rule already covers.
- Keep the path in the words on screen, bold, with no URL paths (the standard keeps URL paths in front matter only).

Avoid:
- Path-based ("you came from") breadcrumbs.
- Breadcrumb lines longer than four levels. They stop being scannable (inference).
- A breadcrumb on every page that nothing else on the page uses. Use it only where the task starts on a screen deep in the product.

## 4. Describing the screen before the steps ("This page shows...")

Sources:
- https://diataxis.fr/how-to-guides/ (how-to guides stay on the task, reference describes the facts)
- https://experienceleague.adobe.com/en/docs/authoring-guide/using/style-guide/screenshots
- https://docs.newrelic.com/docs/style-guide/images/image-annotations/

Findings:
- Diataxis argues that a how-to guide should not stop to explain. A screen description is therefore best kept short, with long material sent to reference.
- Style guides advise that the surrounding text, not the image, carries the explanation.

Pattern to adopt:
- A short **What this page shows** paragraph (or a two-column table: Area / What it is for) before step 1, only on the first page where a screen appears, and in a single place afterwards. Limit it to one sentence for the screen and one line per region, in screen order (top to bottom, left to right).
- Use the verbs the idea gives: "This page shows ...", "Here you can ...". One screen = one such paragraph.
- Where a screen appears on many pages (such as the Educator interface home), describe it once in its own page (`viewing-course-content.md`-style) and link it from other pages. The paragraph on other pages shrinks to one sentence plus the link.
- Tell the reader what a locked or missing state looks like ("If you do not have the permission you see a **Needs permission** button instead"), since that is the most common way readers get lost. This answers the idea's point about quizzes.

Avoid:
- Describing every control on the screen. Describe only the regions the steps use.
- Putting the description after the steps. Readers will already have acted.
- Describing the screen in the caption only. The standard says nothing may depend on the image.

## 5. Annotated vs cropped screenshots

Sources:
- https://docs.newrelic.com/docs/style-guide/images/image-annotations/
- https://docs-style-guide.unity.com/media/images/captions-annotations/annotated-images
- https://www.docsie.io/blog/glossary/annotated-screenshots/
- https://experienceleague.adobe.com/en/docs/authoring-guide/using/style-guide/screenshots
- https://docs.medallia.com/medallia-documentation/medallia-product-documentation-style-guide/media/images/annotated-images

Findings:
- Style guides agree on: call out one element at a time, do not cover what the callout points to, avoid text inside the image where the surrounding text can carry it.
- Docsie suggests about 5 to 7 callouts per image, and splitting a complex process across images.
- Out-of-date callouts that point at changed UI erode trust.

Pattern to adopt:
- Full-page capture for the **screen orientation** (one per screen, at the first step on that screen), with at most five numbered callouts that match the region list in section 4. The region list is the key, so the image text stays empty.
- Cropped capture for **action steps**: the control or row the step acts on, with enough surrounding context (a heading or the row label) to be recognised. One highlight box per image.
- Keep the highlight in a single colour that contrasts with the UI, and let the step text name the highlighted thing ("the highlighted **Roles** tab" is acceptable, but the step must still say **Roles**).
- Keep the standard's alt text rule and caption rule. Alt text for annotated images should name the callouts in order (inference).

Avoid:
- Whole-page screenshots for every step. The control is small and the reader cannot find it.
- Crops so tight that the reader cannot tell which screen they are on.
- Text baked into the image, which cannot be searched or translated and goes stale.
- Callout numbers that do not match the text.

Cost note (inference): an annotated image must be regenerated when the UI changes. Since the manual is produced by driving the browser, annotation should be scripted rather than hand-drawn, or the manual will drift.

## 6. Role and permission tables

Sources:
- https://help.splunk.com/en/splunk-style-guide/accessibility/using-tables-with-accessibility
- https://www.mass.gov/info-details/creating-html-tables-for-websites-and-applications
- https://www.umassd.edu/accessibility/training/tables/
- https://it.rutgers.edu/digital-accessibility/accessible-web-content/accessible-tables
- https://www.webaim.org/discussion/mail_message?id=49107 (practitioner view: JAWS and NVDA read Unicode ticks fairly reliably, wording varies)

Findings:
- The most consistent guidance: write **Yes** and **No** in cells, not tick and cross characters. Screen readers read the words reliably.
- If symbols stay, explain them in a legend above the table and provide screen-reader text.
- A short text introduction before the table helps non-visual readers.
- Colour or symbol alone must not carry the meaning.

Pattern to adopt:
- Put the table near the top: after **Who this is for**, before **Before you start** or the steps. Name it in a sentence first: "This table shows which roles can <do the task>."
- One row per role, using the reader-facing role names. First column is the role name (a row header), then one column per capability. For a task page with one function, use two columns: **Role** and **Can <task>?**
- Cell values are words: **Yes**, **No**, and for a partial case **Only for <scope>** or **Yes, if <condition>**. Never an empty cell. Never a bare "Partial".
- If you want visual scanning, put the word first and the symbol after it ("Yes ✓"), so the word still carries the meaning. A bare ✓ or ✗ is the thing to avoid.
- Say where the role comes from: "The organisation owner gives roles on the **Roles** page." One sentence under the table.
- For a many-capability role matrix, keep one concept page in `reference/` (the idea asks for one place that lists all organisation permissions). Task pages then show a short table with only their row(s) and link the concept page for the full set. This keeps it DRY while keeping the answer visible on the page.
- Keep rows few. A role table with more than about eight rows or eight columns stops being scannable. Split by audience (inference).

Avoid:
- Icon-only cells, colour-only cells, empty cells meaning "no".
- A table at the bottom of the page. The reader finds out they cannot do the task after doing the steps.
- Role tables repeated word for word across pages. Generate or link them.
- Merged cells and nested tables (poor screen reader support, per the accessibility guides above).

## 7. Summary of changes the page standard can adopt

1. Task page shape: add, after **Who this is for**, a **Who can do this** role table (task pages for the educator interface), then **Before you start**.
2. Add an optional one-line **Where you are** path ahead of step 1 when the task starts deep in the product.
3. Add a **What this page shows** paragraph (one sentence per region, only regions the steps use) before the steps on a page that first meets a screen. Elsewhere, link the page that describes the screen.
4. Add the rule: repeated flows (open the Educator interface, view course content) live once in their own task page and are linked from step 1 or **Before you start**, never pasted.
5. Screenshots: one full-page capture per new screen with at most five numbered callouts keyed to the region list. Cropped captures for action steps. No text in images.
6. Role and permission cells use **Yes** / **No** / **Only for ...**, never a bare symbol. Intro sentence before each table.
7. Add a concept page of all organisation permissions in `reference/`, linked from role tables.
8. Say what a missing permission looks like on screen, at the step where it would show.

## Gaps

- No NN/g study of help-documentation pages was found, so section 1 uses general web-reading research.
- No source was found on collapsible "how to get here" sections in help docs. My view that they hide content from scanners is inference.

status: ok
