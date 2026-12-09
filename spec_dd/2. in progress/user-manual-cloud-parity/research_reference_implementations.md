# Research: how reference implementations solve it

Topic: `reference_implementations`. Scope: tools that seed data and drive a browser for documentation screenshots, plus fixture layering and placeholder-substituting hooks. Web findings below are cited. Items marked "(background)" come from general knowledge and were not re-fetched.

## Summary of what transfers

1. Seeds are code the project owns, run by a named command. The tool only invokes it (GitLab Data Seeder, Rails `db:seed`).
2. Layering is "shared first, specific second", with the specific layer chosen by a single selector (Rails env, seedbank). The after-seed hook is the specific layer, run after each flow's seed.
3. Seeds must be idempotent so a runner can call them every time (Rails `find_or_create_by!` guidance). This backs the answers.md decision that the baseline command is idempotent and run on every run.
4. Context goes to the seed through a small, fixed set of named values (GitLab `@owner`, `@group`, `@name`; GitHub Actions `${{ }}`), not by the tool knowing project details. This matches `<PERSONA_MAP>` and `<FLOW_ID>`.
5. Screenshot pipelines record run conditions (URL, viewport, auth state, seed data) as the determinants of identical output, so the data layer is part of the contract.

## 1. GitLab: docs screenshots and the Data Seeder

- Screenshots: the images style guide describes a Ruby script that runs a generator spec (`scripts/docs_screenshots.rb spec/docs_screenshots/<name>.rb`), compresses with pngquant, and requires no personally identifying information. Generators are specs, so data is built with the same FactoryBot factories as tests. https://docs.gitlab.com/development/documentation/styleguide/images_and_diagrams/
- Data Seeder: seed files in `ee/db/seeds/data_seeder` in Ruby, YAML or JSON, built from FactoryBot definitions. Each record may carry an `_id` so later records reference it. Context arrives as `@owner`, `@group`, `@name`, `@seed_file`, `@logger`. YAML/JSON use ERB tags such as `<%= @owner.id %>` for substitution. Run by a rake task taking a file name. https://docs.gitlab.com/development/data_seeder/
- Docs automation policy: reviewed case by case because of maintenance cost; whoever adds it documents files, pipeline changes and troubleshooting. https://docs.gitlab.com/development/documentation/site_architecture/automation
- Transfers: a seed command with a small named context is the same shape as the after-seed command receiving `<PERSONA_MAP>` and `<FLOW_ID>`. The seed's owner (a user) is handed in, not looked up by the tool. Does not transfer: GitLab has no persona remap layer; the generator specs are per screenshot, which is the per-flow override pattern the idea is trying to avoid. Open feature request for automatic generation: https://gitlab.com/gitlab-org/gitlab/-/issues/14146

## 2. TYPO3 documentation screenshots (Puppeteer)

- Mechanism: a DDEV project runs TYPO3 plus Puppeteer. Each manual's repo holds definitions in `scripts/GenerateScreenshots`. Puppeteer clicks, types, runs JS/CSS before capture (open selects, hide distractions). ImageMagick compares outputs to flag changes. Some screenshots depend on an "Introduction Package" or the Styleguide extension, which is a shared baseline dataset. The article does not describe seeding or login in detail. https://news.typo3.com/archive/documentation-screenshots-puppeteer-makes-life-easy
- Transfers: a shared baseline dataset that definitions assume (maps to the baseline seed key). Diff-based change detection is a possible later add, outside this spec.

## 3. Playwright documentation screenshot practice (community)

- Treat same URL, viewport, auth state and seed data as the conditions for identical pixels; pair each capture with a small JSON record (route, owner, ready signal, docs path, review status). Community sources, not official. https://dev.to/jakexkim/playwright-screenshots-for-documentation-what-to-automate-and-what-to-review-3h44 and https://dev.to/ericwoooo_kr/self-updating-screenshots-in-your-docs-how-to-stop-doing-it-by-hand-2bbd
- Transfers: auth state per persona is part of the data contract, so remapping persona email/password in one map keeps login steps consistent. Playwright's own `storageState` per role is the analogous per-persona auth artifact (background).

## 4. Discourse

- Discourse's screenshot skill captures the local site across two core themes and light/dark modes using rspec commands, so the app's own test harness builds the state. https://skillsmp.com/skills/discourse-discourse-skills-discourse-screenshots-skill-md . The developer-docs repo keeps screenshots in an assets folder and mirrors markdown via API. https://www.github.com/discourse/discourse-developer-docs
- No fabricator-specific doc-screenshot mechanism was found. Transfers: variant axes (theme, mode) are an environment selector over one flow set, which is the same idea as inherited flows plus a project overlay.

## 5. Hosted tools (Fern/Ferndesk)

- Ferndesk offers automated screenshots that are re-captured from the product. https://ferndesk.com/help/automate-screenshots-in-your-docs-3wboh . Mechanism details were not fetched. Limited transfer; they are SaaS and do not model downstream inheritance.

## 6. Fixture layering

- Rails per-environment seeds: `db/seeds.rb` dispatches to `db/seeds/#{Rails.env}.rb`; the environment selects the file. https://engineered.at/articles/split-your-database-seeds-rb-by-rails-environment
- seedbank: shared seeds under `db/seeds` run first, then the environment subdirectory; production skips dev-only data. https://github.com/jobtitude/seedbank
- Idempotency and guards: `find_or_create_by!` so re-runs are safe, environment guards on non-production data (community skill guides, e.g. https://claudskills.com/skills/rails-database-seeding/SKILL.md).
- FactoryBot as seed data: https://thoughtbot.com/blog/factory_bot-for-seed-data.md ; traits via the factory_seeder gem, e.g. `traits: [:admin]` https://www.ruby-toolbox.com/projects/factory_seeder . Oaken (fixture-like named seeds) https://www.rubydoc.info/gems/oaken
- factory_boy (Python/Django): traits and `Params` express variants; subclass factories override fields of a parent factory (background). A persona map is the same as subclass override of a few fields (email, password, display name) while inheriting the rest.
- Django fixtures: later-listed fixture files override earlier ones with the same pk, and `FIXTURE_DIRS` order decides which file wins (background). Overlay semantics: "only list what changes", the same as the persona map listing only changed personas.
- Transfers: (a) run order baseline, then flow seed, then after-seed; (b) idempotent baseline; (c) overlay lists only changes; (d) the project owns data code, the tool owns ordering. Caveat from Rails: layering by a global environment name is coarse; here the after-seed hook gets `<FLOW_ID>` so it can vary per flow when needed.

## 7. White-label and multi-tenant docs

- Common practice (background, not fetched): docs built once per brand from a shared source with a per-brand variables file (e.g. MkDocs macros, Sphinx `rst_epilog`/substitutions, Docusaurus per-site config), plus per-brand theme assets. The content stays shared; only variables and assets differ.
- Transfers: persona map is the "variables file" for data. Brand name and logos are variables, which fits the "Your Brand" partner organisation being created by seeds and read by flows, not hardcoded in flow text. Risk: prose that names a user or course literally will not follow the map, so flow text should reference personas by role or use placeholders.

## 8. Hooks with placeholder substitution

- GitHub Actions expressions `${{ ctx.prop }}` are interpolated before the job reaches the runner and an unset `vars` value becomes an empty string; shell `$NAME` is resolved later on the runner. https://docs.github.com/en/actions/learn-github-actions/variables
- Transfers: (a) substitute literal angle-bracket tokens in the command string before running it, as `Dev server start` already does with `<PORT>`; (b) define behaviour for a blank value, which here is skip the step, matching "blank keys change nothing"; (c) document the closed set of tokens (`<PERSONA_MAP>`, `<FLOW_ID>`) so unknown tokens are an error rather than passed through. Quote substituted values for shell safety; flow ids and file paths should be validated or shell-quoted (a GitHub Actions lesson: interpolating untrusted text into a script is an injection risk, background).

## Design implications for this spec

- Keep the plugin to ordering and substitution; leave data to project commands (GitLab, Rails).
- Order per flow: baseline (once per run, idempotent) then flow Seed then after-seed (always, including Seed `none`).
- Persona map as overlay of changed personas only; validate that every key is an upstream persona and fail loudly on unknown keys (typos otherwise silently leave "demodev_s1" in screenshots).
- Fail loudly when a placeholder token is unknown or the map file is missing.
- Consider a post-render check that greps captured page text or flow output for upstream persona emails when a map is set (a cheap analogue of TYPO3's diffing); optional, out of scope unless asked.

status: ok
