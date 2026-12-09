# Research: known complaints for user-manual-cloud-parity

Topic: known_complaints. Question: what do users commonly complain about with this kind of work?
Evidence: two web searches (single pass each), plus local FLS files. Search results were snippet-level, not fetched pages. Items marked "(general experience)" have no fetched source. Vendor-written sources are opinion.

## 1. Docs whose screenshots show demo or placeholder data, or do not match the live product

- Readers get frustrated matching an old or different screenshot to the real interface. Once they meet one wrong screen they distrust the manual.
  - https://clickhelp.com/clickhelp-technical-writing-blog/problems-with-technical-documentation/
  - https://blog.screensteps.com/14-examples-of-bad-documentation
  - https://wordpress.org/support/topic/unintuitive-expensive-outdated/ (docs showed options not on the real page)
- (general experience) Demo names in screenshots ("Functionality Demo - Course Parts", "demodev_s1") make a customer ask "is this my product?" and read as unfinished. This is the idea's own complaint, in `idea.md` "Why".
- Google's style guide says no PII and use fictional people in screenshots, and GitHub Docs swaps in a standard username and avatar. A consistent, realistic fictional persona set is the accepted practice. https://developers.google.com/style/images and https://docs.github.com/en/contributing/writing-for-github-docs/creating-screenshots (cited in the earlier spec, `spec_dd/3. done/2026-12-07_09:35_new-plugin-user-docs/research_known_complaints.md`).
- Implication: a persona map plus after-seed rename that makes every screenshot match the cloud site answers this complaint directly. The map needs to cover every place a name shows (greeting, cohort lists, course cards, report headers), not only the login email.

## 2. Screenshot drift after UI or data changes

- One UI update can force edits to thousands of screenshots. https://www.capterra.com/p/130536/ScreenSteps/reviews/
- Screenshots are harder to update than text. See the clickhelp and screensteps links above.
- Maintainer complaint, from the earlier spec's research: churn from every UI change; fix by deterministic filenames, cropping, and regenerating from the run.
- Implication: with three config keys, data drift has a second source besides UI drift: the project's baseline, the after-seed and the map can each change without a UI change. A re-render should be the fix, and the docs should say which key changes require `render_manual`.

## 3. Flaky screenshot pipelines from non-idempotent seeds or leftover state

- GitLab's testing guide: shared records modified by one test leave out-of-sync data for later ones; tests that assume a dataset's state or order break; fixes are no hardcoded IDs, deterministic ordering, and cleaning data to a known state. https://docs.gitlab.com/development/testing_guide/flaky_tests/
- A DEV Community guide recommends a repeatable seed with a minimum of entities, written as idempotent inserts. https://dev.to/artur_benagraph_fb74d5fd9/why-stable-e2e-and-integration-tests-matter-and-how-to-achieve-it-with-docker-and-a-slim-database-88h
- Another DEV post: data left behind by tests plus parallel or random order caused random failures. https://dev.to/how-to-dev/what-causes-end-to-end-flakiness-and-how-to-address-it-48ob
- Telerik: end-to-end tests change application state, so data changes need managing. https://www.telerik.com/blogs/proven-strategies-minimize-end-test-flakiness
- Implication for this spec: the settled answer that the baseline command must be idempotent and runs at the start of every run (`answers.md`) matches the advice. The riskier piece is the after-seed command: it runs after every flow, including `none` seeds, so it runs many times on the same data. A rename that is not idempotent (for example "rename demodev_s1 to X" failing the second time because the old name is gone, or a rename applied twice) is the likeliest source of flakiness. Renames should be keyed on the persona map's upstream email and be safe to re-run. Seeds that create users on a flow's own data and an after-seed that renames them can collide if the rename happens after a unique-email check.

## 4. Seed scripts that break when site or tenant names differ between environments

- No fetched source covers this specifically. (general experience) Hard-coded tenant names in fixtures are a standard multi-tenant test complaint: the script silently creates data on a site the running app never shows, so pages come up empty, or it fails with "site not found".
- Local evidence: FLS `qa_create_*` seeds default to the site `DemoDev`. 133 files under `freedom_ls/` mention `DemoDev` or `FORCE_SITE_NAME` (356 hits). An example is `freedom_ls/qa_helpers/management/commands/qa_create_browsable_course.py` line 204: `@click.argument("site_name", default="DemoDev")`. `idea.md` "Also in FLS" notes First Class uses `FORCE_SITE_NAME = "First Class"`.
- Implication: a seed that defaults to `DemoDev` on a site named "First Class" either errors or creates data the site filter hides. The failure the user sees is an empty manual page, not an error. If the seeds resolve their default from `FORCE_SITE_NAME`, they need a clear failure when neither the argument nor the setting names an existing site.

## 5. White-label docs that leak the upstream brand

- Generic white-label guidance is vendor marketing. https://www.docsie.io/blog/glossary/white-label-white-label-branding/
- Leaks come from places a filter does not cover. A WordPress white-label plugin doc describes "option leaks": stored values that mention the vendor name bypass a filter that only handles a fixed list of keys. https://raw.githubusercontent.com/MantraBrain/yatra-docs/main/docs/modules/white-label.md
- A GoHighLevel user reported branding still visible in subaccounts after white-labelling. https://ideas.gohighlevel.com/dashboard/p/whitelabel-issue-lead-connect-links-ghl-branding-still-visible-in-subaccounts
- Another white-label guide warns against logos taken from screenshots (low resolution, wrong versions). Same docsie link as above.
- I found nothing specific on docs leaking an upstream brand; this section is by analogy.
- Implication: the leak is rarely the main logo. It sits in demo course titles, user names, email addresses in screenshots, the browser tab title, alt text and page prose carrying "FLS" or "Freedom Learning System", and inherited upstream page text copied into the concrete manual. A manual check would be to grep the rendered pages and image alt text for upstream names (`demodev`, `Functionality Demo`, `DemoDev`, `Freedom`), and to note that text in screenshots cannot be grepped.

## 6. Hooks and placeholder configs that fail silently

- (general experience, no fetched source) Complaints: a hook command that is blank, misspelled or exits 0 without doing anything gives a manual that renders without error but shows demo data; a template placeholder left unreplaced (`<PORT>`, `<PERSONA_MAP>`) is passed to the shell literally.
- Local evidence: `claude_plugins/user-docs/README.md` says every key is optional and blank means "behaves as today", so a typo in a key name or a blank value cannot be told apart from "not used". The README also records that the hook ends with `status: failed` or `status: needs-approval`, so there is a place to report errors.
- Implication: the three keys are optional by design (`idea.md` "Settled"), so silent no-op is a built-in risk. Mitigations to consider: fail the run if a configured command exits non-zero, if a placeholder remains after substitution, or if the persona map names an email the baseline did not create; report which keys were active at the top of each render; check that the map file exists and parses before the first flow.

## 7. Local evidence

- `claude_plugins/user-docs/README.md`: the "A project built on an upstream project" section says "On a screen the project customises, a difference from the upstream page is the project's design, not a bug." After this work, a data difference from upstream (names, course titles) is also expected and must not be filed as a bug by `document_flow`.
- `spec_dd/3. done/2026-12-08_22:19_improve-user-docs-plugin/research_known_complaints.md`: complaints about outdated steps, repeated boilerplate and AI-written docs. Its advice (write only what the run saw, one term per concept) applies when names change: page prose must use the persona's display name from the map, not a name from the upstream page.
- `spec_dd/3. done/2026-12-07_09:35_new-plugin-user-docs/research_known_complaints.md`: flaky capture advice (wait for stable selectors, fixed viewport and locale, freeze clock values) and the test-data-as-PII advice (fake personas, example.com addresses, a pre-write scan). A "Your Brand" partner logo adds one more thing to keep fixed between runs.
- No done or in-progress spec other than the two user-docs specs above has "user-manual" in a filename; other matches of the text are in the body of unrelated specs, which I did not read.
- No `user-docs` bug-idea files were found by name.

## 8. Gaps

- No fetched evidence for the seed-site-name and silent-hook sections; those rest on general experience and local files.
- No survey data on how often each complaint occurs.

status: ok
