# Known complaints: retire-content walkthrough seed

Scope: web search was shallow (one Moodle search); (a) and (b) rest on general practice plus this repo's own evidence.

## (a) Documentation screenshots
- Common complaints: screenshots show test data ("Test User 1", "Cohort 1", `@example.com` addresses), the wrong tenant or brand, and go stale. Nobody can regenerate them, so they drift from the product.
- In this repo, the idea itself is the evidence: "QA Retire Cohort", "Cohort 1/2", "Retire A/B", `qa-cohort-1@example.com`, and a DemoDev org switcher with a "D" tile in steps 5 and 5-phone.
- A search of `spec_dd/` for the user-manual specs found no other prior complaint files. The hits for "placeholder" are unrelated (UI placeholders, paused specs).
- `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` shows the underlying cause. The dev DB is almost entirely DemoDev, and shared fixtures such as `demodev_s1@email.com` are overwritten by four different commands.
- It also records that an empty DB fails with "FORCE_SITE_NAME DemoDev does not match any Site" until `create_demo_data --yes` has run.

## (b) Seed and fixture scripts
- Common complaints: the script only works on top of leftover state (the bug here: Retired badges existed only because earlier runs left retired content); re-running duplicates rows or errors; the seed drifts when models change; shared fixture emails collide between commands; and a seed depends on another seed's run order.
- Also common: a seed that needs a manual persona-map step afterwards, and a seed that writes to a hard-coded default tenant.
- Related prior bug in this repo: `spec_dd/1. next/qa-declaration-scenario-first-run-error/idea.md` (first-run error in a seed).

## (c) LMS users and retired or archived content
Moodle forum and tracker reports:
- Restoring a deleted quiz or assignment does not restore student attempts or grades: https://moodle.org/mod/forum/discuss.php?d=429007 and https://moodle.org/mod/forum/discuss.php?d=456859.
- The recycle bin keeps items only 7 days. Attempts can be lost even on a timely restore: https://warwick.ac.uk/services/digitallearning/support/guides/moodle-guides/recycle-bin/.
- Advice is to hide rather than delete: Warwick's Moodle guides (same URL).
- Deleting a question already used in taken quizzes causes panic and broken reports: https://moodle.org/mod/forum/discuss.php?d=87799.
- Deleted users' attempts still show in quiz reports: https://tracker-old.moodle.org/browse/MDL-20664 (listed in search results, not opened).
- Not checked: Canvas and Open edX forums.
- Recurring themes: learner history vanishes; retired items look identical to live ones in reports; counts and scores change silently after retirement.

## The seed should guard against
1. Depending on leftover DB state. It must build everything itself from a clean DB, including its Your Brand org, and retire content after the learner work exists.
2. Non-idempotent re-runs. A second run must leave the same retired course, topic and quiz question, with no duplicates and no un-retiring.
3. Placeholder names and emails. Use believable names, `@yourbrand.test` or another reserved domain, and a persona-map line for every account.
4. The wrong tenant. Put all data in Your Brand with its logo, never DemoDev. Do not reuse shared `demodev_s1@email.com` fixtures.
5. Merging the two seeds' leftovers. Do not leave "Retire A/B" members in the cohort. Build on the 12-13 branch's R9 rewrite instead of duplicating it.
6. Learner history missing. Learners must have real progress (completed topic, quiz attempt with an answer to the retired question) before retirement, so the report shows retained history and the Retired badge.
7. Drift. Create data through the product's own models and factories, and add a test that runs the seed on an empty DB.

status: ok
