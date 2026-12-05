# Research: prior art for generating and maintaining end-user docs

## 1. In this repo

- **No earlier user-manual attempt.** Searching `spec_dd/3. done/`, `spec_dd/1. next/` and `docs/` found no spec for an end-user manual or a task-based how-to set. The only doc sets are `docs/product/` (evaluators, operators, integrators), `docs/sales/features.md` (marketing) and `docs/how tos/` (developer how-tos such as theming and landing pages).
- **Closest precedent: spec `3. done/2026-06-10_12:07_product-documentation`.** It built `docs/product/` and the `update_product_docs` command (now `claude_plugins/fls-dev/commands/update_product_docs.md`) as one pass. Its decision D3: "the mechanism is what keeps the docs from rotting, so shipping docs without it would leave them stale". The `todo.md` template got a `(cmd) Run /update_product_docs` item between QA and Pull request. The new plugin's Documentation-hook upkeep follows this model.
- **How it captures screenshots today** (Step 4 of the command):
  - It reuses `/sdd:do_qa` screenshots first and copies them into `docs/product/screenshots/` under role-prefixed names (`learner_*`, `educator_*`, `admin_*`). It starts a dev server only for gaps.
  - It accepts a QA shot only if the shot shows the feature working, is a desktop capture, and is newer than the last commit touching that UI. A shot of a since-redesigned UI counts as a gap.
  - About 60 PNGs exist there. Images are referenced with plain `![](screenshots/x.png)`.
- **Oversize images.** The pre-commit large-file hook limit is 1024 KB. The original plan compressed with `compress_screenshots.py`. The command now says that script only scans `spec_dd/`, so an oversize fresh capture must be re-captured at a smaller viewport or downscaled by hand (Step 4d). This is a known gap: nothing compresses images under `docs/`. The new plugin must handle size itself.
- **Duplication.** The product-docs spec set a "no duplication" rule: one canonical statement per fact, others link. The command repeats it ("No duplication"). The `docs/product/README.md` per-doc descriptions are long copies of doc content, which shows how an index drifts toward duplicating its pages.
- **Altitude drift.** `update_product_docs` carries a long litmus test with three worked before/after examples. They exist because workers kept writing too low-level prose: symbols, mechanics, upgrade instructions and layout. LLM doc workers need an explicit rubric, a "write nothing" exit and a last gate ("name the reader who acts differently"). For a user manual, the reverse rubric applies: UI labels and layout are wanted, internals are not.
- **Stale risk is already visible.** `docs/product/README.md` carries only a `_Last updated_` line. The hook updates it only on edited docs. Nothing detects screenshots that no longer match the UI.
- **QA screenshots are not doc assets.** `do_qa` writes evidence to `spec_dd/<spec>/screenshots/`, named `<viewport>_<id>_<desc>.png`, and compresses them. The Playwright MCP is configured with `--image-responses omit` and a fixed output dir, and `filename` must not be passed (see `research_existing_tooling.md`). Doc screenshots need their own naming and cropping.
- **Playwright screenshots in specs so far** are visual-regression evidence (before/after at desktop, tablet, mobile; `--screenshot=only-on-failure`). They are never committed as documentation. Spec `2026-03-12_07:10_upgrade-to-django-6` told the worker "don't save any junk files (screenshots, test scripts)", a hygiene lesson: the new command must name where images go and clean up the rest.

## 2. Elsewhere: automated screenshot docs

- **Tallyfy** (https://tallyfy.com/engineering-docs-screenshot-maintenance/):
  - Screenshots do not show when they are stale. One renamed button can leave 7 images across 5 articles wrong, and there is rarely a map of where each image is used.
  - Four 2024 audits of 264 to 328 screenshots each found 23 to 69 that no longer matched the product.
  - Their answer is a reproducible capture "recipe" per screenshot (log in to a demo org, navigate, remove clutter, capture), scheduled visual comparison, auto-approval only for dynamic values (dates, emails, currency) and human side-by-side review for everything else. Updates arrive as PRs.
  - Caveats: the article describes a setup in progress, so its benefits are expectations, not measured results. Recipes cover only the main image per page.
  - Takeaway for us: record, per page, which flow and which steps produced each image, so the hook can find the pages a spec touched and re-run them. Seed fixed demo data to cut noise.
- **Debbie O'Brien, Playwright MCP** (https://debbie.codes/blog/automate-your-screenshot-documentation-with-playwright-mcp): one prompt drove the MCP to search a site, inject a red 3px border on each element it used, and save a screenshot per step. Gaps: one short demo flow, no login-gated or long flows tested, unclear whether highlights are removed, and the prompt must name elements precisely. Review every image before publishing.
- **Pydantic Logfire** (https://pydantic.dev/articles/automating-logfire-docs.md): Claude Code drove a headless browser against a local instance, took a screenshot per step, inserted the images and rewrote the step text, then became a reusable `docs-updater` skill. Lessons: natural-language flow driving worked better than scripted commands; the model can check its own screenshots; use synthetic data on a local instance to avoid PII; plan redaction before using staging data. This is the nearest match to the planned command and reports success, but only for a short single-user flow. It says nothing on flakiness or multi-user flows.
- **Reshot, "capture and review are separate"** (https://dev.to/jakexkim/playwright-screenshots-for-documentation-what-to-automate-and-what-to-review-3h44, https://dev.to/jakexkim/ci-can-take-screenshots-it-should-not-publish-them-blindly-51bb): vendor posts, so opinion. They say to keep capture automatic but publish only reviewed images. Regenerate-and-overwrite with no comparison step is the risky pattern. This fits a design where the run commits a diff the owner reviews in the PR.
- **shot-scraper** (https://simonwillison.net/2022/Mar/10/shot-scraper/): a YAML-driven CLI on Playwright built to keep doc screenshots current by re-running one command. This is the "recipe file beside the page" pattern. We could keep a machine-readable steps file next to each page, though the idea says the LLM drives the flow, and the hook has to know which page maps to which flow.

## 3. Elsewhere: LLM-written user guides

- No post-mortem specific to LLM-written end-user manuals was found. The evidence is practitioner posts and one study, so treat it as indicative.
- **GitBook** (https://www.gitbook.com/blog/fix-ai-generated-documentation) lists failure modes of AI docs:
  - generic filler and repetition;
  - unsupported absolute claims;
  - missing specifics such as interface labels, prerequisites, limits and expected results;
  - inconsistent terminology;
  - invalid commands or defaults.

  Their fixes: ground the prompt in current source, name the audience, task and approved terms, tell the model to flag missing information instead of inventing it, enforce a style guide, have a human check each claim against the product, and gate publication behind review. Mistakes spread further because search and agents retrieve published docs as authoritative.
- **Why driving the real flow helps.** The idea's design (the run executes the flow in the browser and takes the labels from the live UI) removes the largest hallucination source named above: invented screens and labels. The remaining risks are the ones above: terminology drift across pages (so use one shared "words we use" list from config), filler, and wrong claims about what a feature does beyond the steps taken.
- A Dev.to piece on bad versus useful AI docs (found in search; page not fetched, so not cited as evidence) reports the same finding: polished text that omitted a required step looks complete and fails the reader. Verification means running the steps.
- A 2024 IUI study of LLM software guidance (seen only in a search summary, not fetched) found end users over-trust LLM-suggested steps. For a non-technical audience the page must be accurate before it is friendly.

## 4. Implications for the spec

- Reuse, do not rebuild: do_qa server lifecycle, config hooks, `qa-data-helper`, and the Step 4 rules for a current, working-state, desktop screenshot.
- Handle image size inside the plugin: capture at a fixed viewport, crop to the relevant region, and check size against the 1024 KB limit, because no existing script covers `docs/`.
- Keep a per-page record of the flow and steps behind each image, so the Documentation hook can pick the pages a spec touched and so staleness can be detected (the Tallyfy lesson).
- Make the doc reviewable: image diffs and page diffs go through the spec's review and the PR, not auto-published.
- Seed fixed demo data and frozen/known values so repeat runs differ only when the UI changed.
- Give the writing step a rubric and a "no change needed" exit, as `update_product_docs` does, so hook runs after non-visible specs write nothing. The rubric is the reverse of the product-docs one: plain-language steps and exact UI labels are wanted, internals are not.
- Duplication: one canonical page per task, and other pages link. The role index pages should list titles with one-line summaries only, so they do not drift like the long `docs/product/README.md` descriptions.

## References

Fetched this session:
- https://tallyfy.com/engineering-docs-screenshot-maintenance/
- https://debbie.codes/blog/automate-your-screenshot-documentation-with-playwright-mcp
- https://pydantic.dev/articles/automating-logfire-docs.md
- https://www.gitbook.com/blog/fix-ai-generated-documentation

Seen in search results only (not fetched; vendor or summary-level):
- https://dev.to/jakexkim/playwright-screenshots-for-documentation-what-to-automate-and-what-to-review-3h44
- https://dev.to/jakexkim/ci-can-take-screenshots-it-should-not-publish-them-blindly-51bb
- https://simonwillison.net/2022/Mar/10/shot-scraper/
- https://dev.to/anoop_kumar_paul/the-difference-between-bad-ai-docs-and-useful-ai-docs-914

Repo files read:
- `spec_dd/3. done/2026-06-10_12:07_product-documentation/` (`1. spec.md`, `2. plan.md`, `idea.md`)
- `claude_plugins/fls-dev/commands/update_product_docs.md`
- `docs/product/README.md`, `docs/sales/features.md`
- `spec_dd/2. in progress/new-plugin-user-docs/research_existing_tooling.md`
- `spec_dd/2. in progress/new-plugin-user-docs/research_comparable_systems.md`

Not checked: `git log` (no Bash).

status: ok
