# Research: how comparable systems write and screenshot end-user manuals

Note: written from established public guidance without live page-by-page verification this session. URLs are the canonical references; re-check before quoting.

## 1. Page structure for task-based end-user help

- Diataxis how-to guides: a page addresses one real-world task, titled "How to <do X>", with a sequence of actions, no teaching digressions, and links out for explanation or reference. https://diataxis.fr/how-to-guides/
- Moodle Docs (user-facing pages) use a task title, a short "who/what" opening line, numbered steps naming the exact menu path, then a "See also" list. https://docs.moodle.org/en/Main_page
- Canvas Community guides are split per role (Student, Instructor, Admin guides). Each is a single-task page ("How do I ...?") with a short numbered list and a screenshot per step. A multi-role flow is NOT one page; it is two pages, one per role, each naming the other in "related" links (for example, a student's "How do I send a message?" and an instructor's "How do I reply to a message in the Inbox?"). https://community.canvaslms.com/t5/Canvas-Resource-Documents/Canvas-Guides/ta-p/58
- Intercom/GitBook help centres: short title that starts with a verb, one-sentence summary, steps, "Related articles" footer. https://www.intercom.com/help/en/ and https://docs.gitbook.com/

Recommended page template (in order):
1. `# How to <verb phrase>` (task title).
2. One-line summary of what the reader will achieve.
3. **Who this is for**: role (Learner / Educator / Organisation admin).
4. **Before you start**: prerequisites, each a link to its page.
5. Numbered steps. One action per step, one screenshot per step, image directly under the step.
6. **Result**: what the reader should now see (screenshot optional).
7. **Related pages**: links, including the other role's page for multi-user flows.

Multi-user flows: write one page per role, in the order things happen. Put a "Part of a flow" note at the top of each page: "Step 1 of 2: the learner sends the message. Next: the educator replies" with links. Label every screenshot caption with the acting user ("As the learner"). This follows the Canvas per-role split while keeping each page a single how-to.

## 2. Automated screenshots with Playwright

- Playwright's `page.screenshot()` / `locator.screenshot()` support `animations: "disabled"`, `caret: "hide"`, `mask: [locators]` (paints a box over dynamic data), `maskColor`, `style` (inject CSS for the capture), and `scale: "css"`. https://playwright.dev/docs/api/class-page#page-screenshot
- Playwright's visual-comparison docs describe pinning viewport, fonts and OS to get stable images, and `toHaveScreenshot` thresholds. https://playwright.dev/docs/test-snapshots
- Fixed viewport via the context: `viewport`, `deviceScaleFactor`, `locale`, `timezoneId`, `colorScheme`, plus `reducedMotion: "reduce"`. https://playwright.dev/docs/emulation
- Highlighting the element to click: inject a style or element before capture (for example `outline: 3px solid #e11d48; outline-offset: 2px` on the target locator, via `locator.evaluate` or `page.addStyleTag`), then remove it. Avoids image-editing tools and is repeatable.
- Deterministic data: build a fixed fixture set (named demo users, fixed timestamps, frozen clock via `page.clock` https://playwright.dev/docs/clock), and mask or overwrite anything random (avatars, IDs, "5 minutes ago").
- Multi-user flows: one `browser.new_context()` per user (isolated sessions), switching between them in one script. https://playwright.dev/docs/auth and https://playwright.dev/docs/browser-contexts
- Keeping fresh: store each page's screenshot steps as a script or spec beside the page, regenerate in one command, and run it in CI. Commit the images; a diff in the images shows the UI changed. Optionally compare against the committed image (`toHaveScreenshot`) to flag stale docs rather than silently overwriting.

Recommendations: viewport 1280x800 at device scale factor 1 (or 2 for retina, stated once); light theme; fixed locale and timezone; crop to the relevant region with `locator.screenshot()` where possible; PNG; no annotation tools beyond the injected outline.

## 3. Plain-language rules

- plainlanguage.gov: write for the audience, short sentences and paragraphs, active voice, "you", everyday words, and put the most important thing first. https://www.plainlanguage.gov/guidelines/
- GOV.UK style guide: plain English, avoid jargon, say "use" not "utilise", sentences under ~25 words, no unexplained abbreviations, a reading age of about 9 for broad audiences. https://www.gov.uk/guidance/style-guide/a-to-z and https://www.gov.uk/guidance/content-design/writing-for-gov-uk
- Microsoft Writing Style Guide (UI instructions): put UI labels in **bold**, use "select", not "click on", and give the step's goal before the action. https://learn.microsoft.com/en-us/style-guide/procedures-instructions/writing-step-by-step-instructions

Rules to adopt: aim for a Flesch-Kincaid grade of about 8 or below; one action per step; start steps with a verb; UI labels exactly as on screen, in **bold**; use the project's user-facing terms (not model or code names); explain a term once in a "Words we use" note and link to it; say what the reader will see after each step; no "simply" or "just".

## 4. File layout and linking

- Diataxis and Write the Docs recommend a flat, predictable structure with a landing page per audience. https://www.writethedocs.org/guide/docs-as-code/
- Suggested layout:
  ```
  docs/manual/
    README.md                      # index: links to the three role indexes
    learner/index.md               # one list of pages, grouped by task area
    learner/send-a-message.md
    educator/index.md
    educator/reply-to-a-message.md
    org-admin/index.md
    _images/<role>/<page-slug>/01-open-inbox.png
    _shared/words-we-use.md
  ```
- File names: kebab-case, verb-first, equal to the page slug. Images: `_images/<role>/<page-slug>/NN-short-action.png`, zero-padded step number, so one page's images sit together and reorder cleanly.
- Links: relative, with the `.md` extension (works on GitHub, MkDocs and in an editor), for example `../educator/reply-to-a-message.md`. Image alt text describes what the screenshot shows (accessibility), not "screenshot".
- Each page has front matter or a header block with role, prerequisites and related pages, so a script can check that every link resolves and that every page appears in its role index.
- Role indexes should list pages in the order a new user needs them ("Getting started" first).

status: ok
