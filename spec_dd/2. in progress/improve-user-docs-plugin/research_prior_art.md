# Research: prior art for improve-user-docs-plugin

Scope: what the repo has already tried for the `user-docs` plugin and the user manual, and what others report about generated docs and snippet reuse. No `git log` was available (no Bash), so history is read from files only.

## 1. Here

### One earlier spec built all of this

- The only spec that built the plugin and manual is `spec_dd/3. done/2026-12-07_09:35_new-plugin-user-docs/` (`idea.md`, `1. spec.md`, `answers.md`, six `research_*.md`). `spec_dd/3. done/2026-06-10_12:07_product-documentation/` is the precedent for the Documentation hook, but it covers `docs/product/`, not the manual.
- Other `3. done` hits for "manual" (qa_reports, upgrade_notes "Manual steps") are unrelated.
- No feedback files exist under `claude_plugins/` (glob for `*feedback*` found none), and no `sdd:capture-feedback` output about the manual was found in `spec_dd/`.
- Since that spec, the plugin gained things its spec does not list: `commands/render_manual.md`, `resources/config_keys.md`, `resources/init_steps.md`, settings pages, concept pages with a lifecycle diagram, `upstream_flow` front matter, and "Explaining a choice". `claude_plugins/user-docs/resources/page_standard.md` is the current source of truth. No done spec records those later changes, so their reasons are not written down.
- The manual now has 40 pages across `learner/`, `educator/`, `admin/`, `author/` and `reference/`. The `author/` audience and the quiz pages were added after the original spec.

### Decisions taken before (relevant to this idea)

- **First step starts from sign-in.** Original spec, "page_standard": numbered steps, "the first opening the task's starting screen through the navigation the reader would use after signing in". Current `page_standard.md` keeps it, and adds that a later part opens "from where the previous part left the reader". The reason was that a page must stand alone and the reader should never have to guess how to reach the screen. This rule is the direct cause of the repeated "open the user menu, choose Educator Interface, choose Courses" steps in `docs/user_manual/educator/give-access-to-quiz-questions.md` (steps 1 to 5, images `-01` to `-05`). The spec never considered a shared navigation page. Its only reuse mechanism was links under "Before you start" and "Related pages".
- **Why concept pages exist.** Spec text: a concept page "explains a subject that task pages rely on, such as a set of roles", has no steps, is written from source, and lives once in `reference/`. It was added so a long subject (the pilot's example was the educator roles) is explained once and linked. `reference/about-educator-roles.md` and `reference/about-custom-roles.md` exist today. So the "all permissions on an organisation" page this idea asks for is partly covered: `about-educator-roles` already lists roles. The gap the idea names is a task page ("How to give a staff role"), as answers.md decided.
- **"Several tasks on one page".** `page_standard.md` rule: one audience's closely related tasks on the same screens share a page, each under its own `##` heading with its own steps. The spec only said "closely related tasks on the same screens share a page". It was a grouping rule to avoid near-duplicate pages. It pulls the other way from this idea: it merges pages, while this idea splits shared flows out. The rule says "same screens", so a shared flow on other screens (navigate to the educator interface) is not in conflict. A rewrite should state which wins when a shared flow sits inside a grouped page.
- **One screenshot per step.** Spec: "numbered steps, each with one action and one screenshot"; later softened to "a step where nothing changes may skip its screenshot". `research_known_complaints.md` flagged that GitHub Docs advise screenshots only for hard-to-find elements, so "one screenshot per step" may overshoot. This bears directly on the answers.md decision "no repeated screenshots" in a linked shared step.
- **Pages are self-contained and written from a live run.** Every page comes from `document_flow` driving the real UI, so a shared-flow page needs its own flow-map entry and run, and a task page that links it must still be re-run when the shared screens change. The `source_files` and `url_paths` front matter drive the Documentation hook's page selection (`git diff` meets `source_files`). A step that only links a shared page would drop those URL paths and source files from the task page, so the hook may stop selecting it. The idea has not addressed this.
- **Duplication stance.** Both the product-docs spec and the user-docs spec had a "one canonical statement per fact, others link" rule (`research_prior_art.md` of the original spec, section 1 "Duplication" and section 4). Index pages were limited to titles plus one-line summaries for the same reason. The rule was applied to concepts and indexes, not to navigation steps.
- **Refresh keeps human wording.** Spec decision: a refresh rewrites from the new run but keeps each sentence that still matches the screen, with no marker comments. Rewriting every page to new rules (answers.md "whole manual") must follow this, or it will churn the diff.
- **A manual page describes a working flow.** A bug that stops a flow leaves the page unwritten or unchanged. Re-running the whole manual may therefore surface bugs. One already did: `spec_dd/1. next/user-manual-bugs-render-2026-12-08-upstream/idea.md` (the unfold admin sidebar button does nothing at 1280px, found while rendering `force-delete-a-user`). It is a third-party bug and not related to this idea, but it shows a full re-run produces bug ideas and screenshot work-arounds.
- **Roles table, "where you are" text.** Neither was in the original spec. The spec's writing rules say "say where before what" and the italic captions describe the screen, and the task page has a **Who this is for** line naming the needed role. A roles table is new, and "Role | Can do this" is read from "the permission source for that page" (answers.md). The only existing table of this kind is the role table in `reference/about-educator-roles.md` and the "What the role does" table in the quiz-access page.
- **Concrete-project constraint.** The spec says a concrete project's manual "stands alone" and links nothing in the FLS manual. Shared flow pages must therefore be created in each project's manual too, or be inherited through `Upstream flow map` (`upstream_flow` front matter). That mechanism exists in `page_standard.md` and `config_keys.md`, so a shared page can use it. A plugin change here is a generic-plugin change, not FLS-only (CLAUDE.md: `user-docs` is generic; FLS values go in config). Per CLAUDE.md, the `user-docs` plugin lives in this repo (`claude_plugins/user-docs`).

### Tried and rejected

- Nothing in this idea was tried and rejected. No spec mentions shared navigation pages, transclusion or a roles table. Closest rejection: the original spec declined marker comments for hand edits, and declined a second MCP server for multi-user flows (not relevant here). The original spec's idea chose "one flow per page" with `Related pages` links as the reuse mechanism, which is the baseline this idea changes.

## 2. Elsewhere

Evidence is practitioner and vendor posts, so it is indicative only.

### Snippet reuse and transclusion

Source: web search summary, plus the URLs below (only the search summaries were read; the pages were not fetched).

- **Over-reuse hurts readability.** JetBrains Writerside's blog calls this the "abuse of reuse" trap. Its example is one sentence with about ten lines hidden behind variables and nested snippets, which makes the source rigid and hard to maintain. https://blog.jetbrains.com/writerside/2022/08/content-reuse-a-productivity-booster-or-a-vicious-circle/
- **Hard to find means rewritten.** SuperOffice's contribution guide says people rewrite content when they cannot find the reusable topics. It also says a reusable topic should cover one subject, because the more it holds the more it is tied to one context. https://docs.superoffice.com/contribute/reuse
- **Size trade-off.** Docsie: snippets that are too large become rigid, too small creates hundreds of fragments to manage. https://www.docsie.io/blog/glossary/content-reuse-snippets/
- **Technical failures of transclusion.** DocBook's transclusion requirements: reusing one unit more than once gives duplicate IDs, and cross-references can break. https://docbook.org/docs/transclusion-requirements/transclusion-requirements
- **Writerside syntax.** Reuse in Writerside is by snippets and variables, so the reader of the source sees an include, not text. https://www.jetbrains.com/help/writerside/reuse-pieces-of-content.html.md

Relevance: answers.md chose linking ("one linked step ... see How to view course content") and not transclusion, so the reader-facing page never shows an include. That avoids the JetBrains and DocBook problems. The risks that remain are the SuperOffice one (a shared page must be findable, so index and name it well) and the one-subject rule (keep each shared flow to one task).

### Agent- or tool-generated docs

From the original spec's research (fetched then; not re-fetched):

- Tallyfy: a renamed button can leave several images across several articles wrong, and there is rarely a map of where each image is used. Four audits found 23 to 69 stale screenshots out of 264 to 328. Their fix is a capture recipe per screenshot. https://tallyfy.com/engineering-docs-screenshot-maintenance/ This supports the point above: a shared flow page cuts the count of images that go stale, because the navigation screenshots are captured once.
- Pydantic Logfire: Claude Code drove a browser, took a screenshot per step and rewrote step text, then became a `docs-updater` skill. It was tried only on a short single-user flow. https://pydantic.dev/articles/automating-logfire-docs.md
- Debbie O'Brien (Playwright MCP): one prompt, a red 3px border per element, a screenshot per step. Only a short demo flow. https://debbie.codes/blog/automate-your-screenshot-documentation-with-playwright-mcp
- GitBook, "fix AI-generated documentation": failure modes are generic filler and repetition, missing specifics, inconsistent terminology; fixes are grounding in source, naming audience and terms, and human review. https://www.gitbook.com/blog/fix-ai-generated-documentation The "repetition" point supports this idea.
- Nielsen Norman Group on help docs: readers complain of missing prerequisites and jargon. Their advice is an overview at the top of each page. https://www.nngroup.com/articles/help-and-documentation/ This supports a "where you are" paragraph, and a prerequisite link from each task page.
- No report was found of agent-generated docs that split repeated flows into shared pages, or of regenerating a whole manual to a new standard. Both are untested elsewhere as far as these searches show.

## 3. What this means for the spec

- The "first step from sign-in" rule in `page_standard.md` (Task page shape item 6) must change or gain an exception, as it is what produces the repetition.
- The "Several tasks on one page" section needs a sentence on how it relates to shared flow pages.
- `source_files` and `url_paths` on a task page that links a shared flow: decide whether they still list the shared screens, or the Documentation hook will stop re-running the page when those screens change.
- The check script (`check_manual.py`) already checks links, indexes and captions; a shared flow page will need to be a task page under an audience (for example `educator/navigate-to-the-educator-interface.md`) or a concept page, and new flow-map entries.
- A whole-manual rewrite is bound by the refresh rule (keep sentences that still match) and may surface new bug ideas.
- Link, not transclude, as answers.md decided. Keep each shared page to one task and list it in the audience index so it can be found.

## References

- https://blog.jetbrains.com/writerside/2022/08/content-reuse-a-productivity-booster-or-a-vicious-circle/
- https://docs.superoffice.com/contribute/reuse
- https://www.docsie.io/blog/glossary/content-reuse-snippets/
- https://docbook.org/docs/transclusion-requirements/transclusion-requirements
- https://www.jetbrains.com/help/writerside/reuse-pieces-of-content.html.md
- https://tallyfy.com/engineering-docs-screenshot-maintenance/
- https://pydantic.dev/articles/automating-logfire-docs.md
- https://debbie.codes/blog/automate-your-screenshot-documentation-with-playwright-mcp
- https://www.gitbook.com/blog/fix-ai-generated-documentation
- https://www.nngroup.com/articles/help-and-documentation/

Repo files read: `spec_dd/2. in progress/improve-user-docs-plugin/{idea,answers}.md`; `spec_dd/3. done/2026-12-07_09:35_new-plugin-user-docs/{1. spec,answers,research_prior_art,research_known_complaints}.md`; `spec_dd/1. next/user-manual-bugs-render-2026-12-08-upstream/idea.md`; `claude_plugins/user-docs/resources/page_standard.md`; `docs/user_manual/educator/give-access-to-quiz-questions.md`.

Not checked: `git log` history, the later plugin changes (`render_manual`, `author` audience) beyond their existence, and `docs/user_manual` pages other than the one named.

status: ok
