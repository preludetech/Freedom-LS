# Research: best practices (user-manual-cloud-parity)

Web evidence is thin and mostly secondary (blogs, package docs). Items marked (judgement) are my reasoning, not sourced.

## 1. Reproducible screenshot fixture data
- Treat screenshots as build output from declarative config, not hand-captured: https://dev.to/jakexkim/screenshots-as-code-for-docs-4hfl
- Reproducibility levers: seeded demo workspace, fixed dates and time zones, explicit feature flags, known test users, mocked network. Goal is reproducible screenshot state, not a deterministic product: https://dev.to/jakexkim/ci-can-take-screenshots-it-should-not-publish-them-blindly-51bb
- Output varies with live data, animation and fonts; capture stable targets (data attributes): https://dev.to/ericwoooo_kr/self-updating-screenshots-in-your-docs-how-to-stop-doing-it-by-hand-2bbd
- Fixture data is preferred over real data for privacy and reruns: https://www.patreon.com/a9william
- Implication: the "after seed" step should also pin anything time-dependent (dates, "Welcome back" names) (judgement).

## 2. Idempotent Django seed commands
- Use get_or_create / update_or_create keyed on a natural unique key, so reruns are safe and drifted fields are refreshed: https://pypi.org/project/django-seedkit/ , https://starscribers.github.io/django-synced-seeders/getting-started/best-practices.html
- update_or_create has a known race (Django ticket #29499), so keep runs serialised and back the lookup keys with unique constraints: https://groups.google.com/g/django-updates/c/ss0NhaakNbE
- Marker/version rows to skip work, and a fixed `random` seed for identical generated data: https://waggertron.github.io/tech-learning/posts/2026-04-24-idempotent-seed-and-compose-boot-order/
- Commit seed code to version control: https://sean-njela.github.io/drf_template/0.2.3/database_seeding
- Implication: the answers.md decision (baseline must be idempotent, plugin runs it every time) matches this. Document the contract in `config_keys.md`: re-runnable, keyed on stable identifiers, no random data without a fixed seed. The after-seed command runs after every flow, so it must be idempotent too, since it will run repeatedly on already-renamed data (judgement).
- Lookups should key on identifiers that the persona map does not change (for example a stable internal key), or else a rename makes the next run create a duplicate. Key on the upstream email, and apply the map as an update (judgement, important pitfall).

## 3. Layering downstream over upstream without forking
- Sourced material is weak here. The usual pattern (judgement): upstream owns the base fixtures, downstream supplies a small delta (a map of overrides) applied after the upstream seed, like settings overlays or Django's `AppConfig`/template override order. Lists only what changes; unlisted entries inherit. This matches the planned "map lists only the personas it changes".
- Prefer a post-seed transform (rename/retitle) over replacing upstream seeds, since upstream seed changes keep flowing through.
- Make the map validate: warn on keys that match no upstream persona, so upstream renames do not silently orphan overrides (judgement).
- Pass the map path and flow id by placeholder (`<PERSONA_MAP>`, `<FLOW_ID>`) rather than env or global state, so the command is stateless and testable.

## 4. Storing test credentials and persona maps
- (judgement, standard practice) Persona passwords for a dev/docs site are non-secret and may be committed, but must be clearly dev-only and never reused on a real environment. CLAUDE.md allows hardcoded credentials only for development use. Keep the map in the project repo, not the plugin, and use a plain-data format (YAML/JSON/markdown table). Refuse or warn when the map is applied against a non-dev site (check DEBUG or site name).
- Use reserved example domains (example.com/.test per RFC 2606) for fake emails unless the project needs its real domain for login (judgement).

## 5. Fictional brand data in docs
- Search surfaced no authoritative guidance (confirmed gap). Practice (judgement): use an obviously fictional name ("Your Brand") that cannot be mistaken for a real customer, so screenshots read as a template; supply logos as repo assets with licensing clear; provide light, dark and profile variants so both themes render; keep assets in a stable path the seeds read from (matches answers.md Q9). Make the seed idempotent by attaching the logo only when absent or changed (compare name/hash) to avoid duplicate media files on every flow.

## 6. Keeping screenshots in sync with production branding
- Regenerate on a schedule or in CI and diff against published images: https://tallyfy.com/engineering-docs-screenshot-maintenance/
- Do not publish CI captures blindly; review the diff first: https://dev.to/jakexkim/ci-can-take-screenshots-it-should-not-publish-them-blindly-51bb
- Docs-to-screenshot placeholders plus a drift warning: https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/9811512 (patent, background only)
- Implication: branding should come from the real theme/site config at render time (as today), data should come from the project baseline, and a persona map keeps names consistent with the live cloud site.

## Recommendations for the spec
1. Document the idempotency contract for both commands.
2. Run the after-seed command even for `Seed: none` (already decided), and make it safe to repeat.
3. Validate the persona map (unknown keys, duplicate target emails) before running.
4. Fail the run visibly when a command exits non-zero; do not swallow errors.
5. Keep "Your Brand" logo attach idempotent and the assets in one stable path.

status: ok
