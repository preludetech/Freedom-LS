# Research: known complaints about user manuals and help docs

Scope: what readers and maintainers complain about, and the mitigation the `user-docs` plugin could build in.
Evidence note: only four URLs were fetched (see References). Items marked "(general experience)" are not backed by a fetched source; verify before quoting. A fifth URL (idratherbewriting.com screenshots page) returned 404.

## Reader complaints

- **Outdated screenshots / docs drift from the product.** Docs kept apart from the product drift; Write the Docs says docs-as-code (docs in version control, reviewed with the feature, even blocking merges without docs) is the answer.
  - Mitigation: the Documentation hook re-runs the flows a spec touched and regenerates their screenshots; every page records the flow and the commit it was captured at; a "stale check" lists pages whose flow files changed since capture.
- **Jargon and shallow reference content.** NN/g: docs mention concepts without defining them or saying how to do them.
  - Mitigation: page template forces task titles ("How to ..."), one line on the outcome, UI labels copied exactly from the screen; a lint step flags undefined terms and developer words (config-supplied glossary of banned/preferred words).
- **Missing prerequisites.** Readers hit a step that needs earlier setup. NN/g recommends a high-level overview at the top of each page.
  - Mitigation: mandatory **Before you start** section linking prerequisite pages; the run records which seed data/persona it needed and writes that as the prerequisite.
- **Steps don't match the screen.** Cause: text written from memory, not from the run (general experience). GitHub Docs advises complete instructions in the step text, so nothing is conveyed only visually.
  - Mitigation: generate each step from the actual Playwright action and the label read from the page's accessibility snapshot, not from the model's guess; one action per step with one screenshot.
- **Too long / hard to scan.** NN/g: paragraphs instead of numbered steps or chunks slow hurried users.
  - Mitigation: one flow per page, numbered steps, a step cap (e.g. warn above ~10) that suggests splitting into linked pages. GitHub Docs: screenshots add length and load time, so only use them for hard-to-find elements; consider skipping screenshots for trivial steps (this conflicts with the settled "one screenshot per step"; flag for the spec).
- **Can't find the right page.** NN/g: poor organisation, no highlighted popular content, weak or missing search, long uncategorised lists.
  - Mitigation: per-role index pages, a top-level `index.md`, "Related pages" on each page, and an index generator that rebuilds role indexes from page front matter so no page is orphaned.
- **Role confusion.** Reader doesn't know whether the page is for them (and multi-user flows make it worse).
  - Mitigation: "Who this is for" line on every page; one folder per role; captions naming the acting user in multi-user flows; cross-links between the role pages of one flow.
- **Video-only or image-only instructions** exclude some users (NN/g; Google style guide on accessibility).
  - Mitigation: text always carries the full instruction; alt text required (short, under about 155 characters, no "Image of"; Google guide), empty alt when the image only repeats the text.

## Maintainer complaints

- **Screenshot churn.** Every UI change invalidates images; screenshots add content to maintain (GitHub Docs). Google guide: crop to the relevant area so unrelated UI changes don't break the image.
  - Mitigation: crop to the element or region where possible; capture only for flows a spec touched; deterministic filenames per flow and step so a refresh replaces in place (GitHub Docs: keep filename when replacing); skip rewriting an image when the new capture is pixel-similar, to avoid noisy diffs.
- **Binary bloat in git.** GitHub Docs caps images at 250 KB, PNG, 750-1000 px wide, static only. The project's limit is 1024 KB.
  - Mitigation: fixed viewport and width, PNG optimisation step, fail the run on an image over the limit, no GIFs, delete orphaned images, avoid re-committing unchanged bytes. Consider a lower soft target (about 250 KB) under the hard 1024 KB limit.
- **Flaky captures.** (general experience) Animations, loading spinners, HTMX swaps, focus rings, cursors and time-dependent content change between runs.
  - Mitigation: wait for a stable selector or network idle before capture; disable animations; hide the cursor (GitHub Docs says leave it out); fixed viewport and locale; freeze or mask clock values; retry once, then flag the step rather than saving a bad image.
- **Test data leaking personal-looking info.** Google guide: no PII, and use a solid 100% opaque overlay, not blur or mosaic, which can be reversed. GitHub Docs swaps in a standard username and avatar.
  - Mitigation: seed data uses only fictional, obviously fake personas from config (example.com addresses); a pre-write check scans the captured page text for email-like or real-looking strings outside the allow-list; masking uses solid boxes; the run never captures browser chrome, the admin's real session, or `.env`-derived values.
- **Broken links.** Write the Docs page does not cover link checking (it says so); docs-as-code implies automated tests.
  - Mitigation: a link check on relative links and image references after every run (and in a test); fail on dangling images and on pages not linked from an index; rename updates all references (GitHub Docs advises this).
- **Auto-generated docs are hard to trust.** (general experience) Reviewers can't tell what was verified.
  - Mitigation: record per page the flow, date, commit and whether the run completed without bugs; keep generated pages as plain markdown so humans can edit, and mark hand-edited regions so a re-run doesn't silently overwrite them (decision for the spec).
- **Inconsistent look across pages.** Google guide: one OS, consistent appearance, consistent alt text for repeated controls.
  - Mitigation: one browser, viewport and theme per project config; same capture settings for every run.

## Points that bear on the settled idea

- Settled "one screenshot per step" may overshoot guidance (GitHub Docs: screenshots only for hard-to-find elements). Consider a rule, not a blanket requirement.
- Hard limit 1024 KB is generous next to the 250 KB GitHub Docs target.
- Alt text and text-complete steps should be template requirements.
- Fixed fake personas and a PII scan address the leak risk directly.

## References

- https://www.nngroup.com/articles/help-and-documentation/ (fetched)
- https://developers.google.com/style/images (fetched)
- https://docs.github.com/en/contributing/writing-for-github-docs/creating-screenshots (fetched)
- https://www.writethedocs.org/guide/docs-as-code/ (fetched)
- https://idratherbewriting.com/learnapidoc/docs-screenshots.html (404, not used)

status: ok
