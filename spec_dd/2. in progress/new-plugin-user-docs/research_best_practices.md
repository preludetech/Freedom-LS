# Research: best practices for task-based end-user manuals from screenshots

Verified = fetched this session (listed in References). Unverified = from general knowledge or the sibling file; re-check before quoting.

## 1. Check of claims in research_comparable_systems.md

- Confirmed: Diataxis how-to guides name exactly the task, hold actions only (no explanation or teaching), start and end at a reasonable point, and link out to explanation or reference instead of inlining it.
- Confirmed: Microsoft says number multi-step procedures, one instruction per step (short same-place steps may combine), start with an imperative verb, say where the action happens before the action ("On the **Design** tab, select **Header Row**"), and include the closing action (**OK**, **Apply**). Not confirmed on that page: "select, not click on" and "give the goal before the action". Do not attribute those to Microsoft.
- Correction on verbs: Google's guide (fetched) says click buttons and links, select checkboxes, radio buttons and menu commands, enter or type in fields. A single rule "always select" is not established. Pick one convention in config and apply it everywhere.
- Confirmed: plainlanguage.gov moved to digital.gov. Its fetched "writing" page confirms active voice, present tense, avoiding hidden verbs ("conduct an analysis" becomes "analyze"), shorter words and short sections. It does not state sentence length or "you" rules.
- Not confirmed: "GOV.UK sentences under about 25 words" and "reading age 9". The GOV.UK pages fetched only pointed to sub-pages. Treat a sentence cap as a house choice, not a quoted standard.
- Confirmed: Playwright `page.clock.setFixedTime()` freezes `Date.now()` and `new Date()` while timers run. `clock.install` plus `pauseAt` stops the clock fully. Install before other clock calls.
- Confirmed: separate `browser.newContext()` per user gives isolated cookies, storage and session in one scenario.
- Confirmed: `toHaveScreenshot` compares to a stored baseline, `threshold` (0 to 1, default 0.2) and `maxDiffPixels` tune tolerance, baselines are per browser and platform and should be generated in the same environment that checks them, `--update-snapshots` regenerates, and baselines should be committed and reviewed.
- Not verified (page too large to reach the section): the exact option list of `page.screenshot` (`mask`, `animations`, `caret`, `style`, `scale`, `clip`). Treat as from the sibling file only.
- Not verified: Canvas, Moodle, Intercom and GitBook page-shape claims.

## 2. Screenshot conventions

- Use screenshots only where words are hard; show only the UI that matters (Google, verified).
- Crop tightly: one button or one panel, not the whole window (Google). Prefer element or clip captures to full page. Use a full-page or full-viewport shot only for the first step of a page, so the reader can orient.
- Fix the viewport and keep it identical across a manual. Same OS, theme and visual style across similar shots (Google). Viewport value (for example 1280x800) is a house choice, not a quoted standard. Per Playwright's snapshot doc, rendering varies by OS, browser and headless mode, so capture on one pinned setup.
- Highlight the target control with an injected outline or a numbered marker applied just before capture and removed after (house technique, unverified in a source). Keep the highlight consistent in colour and thickness. Do not rely on colour alone; also name the control in bold in the step text.
- Do not use arrows or text baked into images: Google says not to use images of text. Put the label in the step.
- Hide personal data with a solid, fully opaque overlay, never a blur or mosaic (reversible) (Google). Better: use seeded fake users so nothing needs hiding.
- Make dynamic data stable: freeze the clock (`page.clock`), use fixed seed names, hide carets, disable animations, move the mouse off hover targets (Playwright docs).
- Alt text: always present; `alt=""` only for purely decorative images; under 155 characters; no "Image of"; full sentence or noun phrase with punctuation; same alt text for the same repeated image; describe meaning in context, not the pixels (Google, W3C WAI). If the surrounding step text already says the same thing, empty alt is acceptable (W3C WAI). Text that appears only in the image must go in the alt text or the page.
- Captions are optional (Google). Our multi-user rule is to name the acting user in the caption. Write complete sentences. Refer to figures by number or by step, never "the image above" (Google).
- Introduce an image with a sentence only when it is not directly under a procedural step. A screenshot straight after a step needs no lead-in (Google).
- File format and naming: descriptive file names; PNG for UI screenshots; no transparent backgrounds; no animated GIFs (use MP4 for motion) (Google). Suggested pattern: `images/<role>/<page-slug>/NN-short-action.png`, kebab-case, zero-padded step number (house convention).
- Size: do not exceed the content column width; resize full-resolution captures (Google). A 2x file must be a true 2x capture named `BASENAME_2x.EXT`, never an upscale. For us: capture at device scale factor 1, crop, and check each file against the 1024 KB pre-commit limit. If one is over, crop smaller or reduce palette before reducing resolution.
- Markdown cannot set sizes or `figure` easily. Keep images as plain `![alt](path)` under the step, with the caption as an italic line below.

## 3. Plain-language rules

- Second person ("you"), not "we" (Google). Active voice, present tense (digital.gov). Put conditions before the instruction: "If you want to X, select Y" (Google).
- One action per step. Start with an imperative verb. State where before what (Microsoft).
- Do not teach inside a how-to. Link to a "Words we use" or explanation page instead (Diataxis).
- Everyday words, no hidden verbs, short sections (digital.gov). House choice for length: aim for sentences of about 20 words or fewer and one idea per sentence. Check with a readability tool but do not treat a grade score as a standard.
- UI labels in bold, exactly as they appear, matching on-screen capitalisation (Google, Microsoft). Do not use a label as a verb or noun. Refer to a button by its label without the word "button". Avoid "above", "below", "right-hand side" (Google). Say "On the **X** page" and "In the **Y** field" (Google prepositions). Menu paths may use `**A** > **B**`, but Microsoft warns screen readers may skip the brackets.
- Avoid "simply" and "just" (house rule, unverified source).
- Use product-facing terms from config, not model or code names. Never name a URL path or HTTP status in the manual.
- Say what the reader should see after the step. Ask the reader to compare their screen with the screenshot only if it is a result check.

## 4. Cross-linking

- Link out instead of inlining prerequisites (Diataxis: link to explanation and reference). **Before you start** lists each prerequisite as a link, and says what state the reader must be in (logged in, has a course) so a missing seed or permission is obvious.
- Related pages sit at the foot: next task, the other role's page in a multi-user flow, and a reference or glossary page. Keep the list short (three to five).
- One index page per role plus a top index. Order by what a new user needs first, then group by task area. Every page must appear in exactly one role index (check by script).
- Use relative links with the `.md` extension. Use descriptive link text that names the destination task ("How to reply to a message"), never "click here" (GOV.UK points to a "write effective links" rule; content not fetched).
- Keep page names stable. If a page is renamed or merged, fix inbound links in the same change. A link checker in CI prevents rot.
- Put machine-readable metadata (role, prerequisites, related, flow id, spec or source files that touch it) in front matter so scripts can walk the graph.

## 5. Multi-user flows

- One page per role in the order events happen. Top of each page: "Part N of M" with links to the previous and next part. Each ends with a link to the other role's next step.
- Capture each user in a separate isolated context so sessions never mix (Playwright browser-contexts doc, verified). The idea notes the Playwright MCP shares one profile, so within the MCP use log-out and log-in or a second origin. Script the whole flow in order, since the educator's page needs the learner's message to exist.
- Name the acting user in the caption and in the alt text ("Educator view: ..."). Use fixed, named seed users (for example "the learner" and "the educator") so every page tells one story.
- Show each side's result of the same event (what the learner sees after sending, what the educator sees on arrival) so the reader trusts the link between pages.
- Use a "What happens next" line to bridge to the other role, without explaining the other role's steps.

## 6. Docs-as-code upkeep and staleness

- Treat docs like code: plain-text markup, Git, review, automated checks, and writers and developers sharing ownership. A merge can be blocked if a feature ships without docs, which gets docs written while the feature is fresh (Write the Docs, verified). This matches the planned post-spec Documentation hook.
- Store the capture recipe beside each page (a flow script or a list of steps) so one command re-captures all its images. Regenerate on UI change and commit the images; the Git diff shows what changed visually.
- Detect stale pages by comparing a fresh capture to the committed one. Playwright `toHaveScreenshot` gives a pixel threshold and `--update-snapshots` for intentional change, and recommends running where baselines were made (verified). Use it as a report, not an auto-overwrite: a changed image means "review this page's text", since words can be stale while the image is similar.
- Cheap staleness signals beyond pixels: (a) each bold UI label in the text must still exist on the captured page; (b) record the commit hash or date of last capture in front matter and list pages whose touched source files changed after it; (c) check that every link and image path resolves and no image is orphaned.
- Pin the capture environment (browser version, viewport, fonts, locale, timezone, seed data, frozen clock) so a diff means a real UI change. Otherwise noise hides real change (Playwright docs).
- Re-run only the flows a spec touched. Map flows to code areas in config or front matter so the hook can pick them.
- When a run visits a page another manual page already shows, compare it to the committed images and update the other page in the same commit.
- Keep the page-level "last verified" date out of the visible text if it would create a diff on every run; keep it in front matter.

## References

Fetched and used:
- https://diataxis.fr/how-to-guides/
- https://developers.google.com/style/highlights
- https://developers.google.com/style/images
- https://developers.google.com/style/ui-elements
- https://learn.microsoft.com/en-us/style-guide/procedures-instructions/writing-step-by-step-instructions
- https://www.w3.org/WAI/tutorials/images/decision-tree/
- https://digital.gov/guides/plain-language (moved from plainlanguage.gov/guidelines)
- https://digital.gov/guides/plain-language/writing
- https://playwright.dev/docs/test-snapshots
- https://playwright.dev/docs/clock
- https://playwright.dev/docs/browser-contexts
- https://www.writethedocs.org/guide/docs-as-code/

Fetched but did not give the needed detail:
- https://playwright.dev/docs/api/class-page#page-screenshot (too long to reach the option list)
- https://www.gov.uk/guidance/content-design/writing-for-gov-uk (now https://guidance.publishing.service.gov.uk/writing-to-gov-uk-standards/tone-of-voice/ and .../writing-guidelines/; only pointers)

status: ok
