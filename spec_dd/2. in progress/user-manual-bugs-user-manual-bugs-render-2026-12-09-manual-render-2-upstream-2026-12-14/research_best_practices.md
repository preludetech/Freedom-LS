# Best practices: idempotent demo/QA seed commands for docs screenshots

Based on established Django practice (not freshly web-fetched; the URLs are canonical references). FLS-specific points are marked.

## 1. Idempotent seed commands
- Key every row on a stable natural key, never on a display field that may be renamed or on a pk. Use `update_or_create(natural_key, defaults={...})` when a re-run should converge on the intended state, and `get_or_create` only when existing edits should be preserved. For a screenshot seed, prefer `update_or_create`, because the aim is a known end state.
- Natural keys here: user email, cohort name plus site, course slug, topic slug, question text or id inside its quiz. Rename placeholders ("QA Retire Cohort", "Cohort 1", `qa-cohort-1@...`) by changing the key in the seed. Then clean up or migrate the old rows, or the re-run leaves both old and new on screen. This is exactly the leftover-"Retire A/B" problem in the idea.
- Wrap the whole command in `transaction.atomic()` so a failure part-way leaves nothing half-seeded.
- Make the end state deterministic: after seeding, set the state explicitly (for example `retired=True`) instead of relying on what earlier runs left behind. Prove it with a second run that creates zero new rows.
- Do not depend on leftovers from other commands. If `qa_create_retire_walkthrough_scenario` needs what `qa_create_retired_content_scenario` makes, call it with `call_command`, or share a helper function. Don't assume it ran earlier. Remove or re-key the leftover members so the cohort holds only what the manual shows.
- FLS: models are site-aware, so create or look up rows under the intended site and the Your Brand organisation. Check that the lookup goes through the site-aware manager, so a same-named row in DemoDev does not match.
- Reference: https://docs.djangoproject.com/en/stable/ref/models/querysets/#update-or-create

## 2. Realistic demo data
- Emails use reserved domains per RFC 2606 (`example.com`, `.org`, `.net`, and `.test`, `.example`, `.invalid`, `.localhost`). Follow the user-docs page standard in `.claude/user-docs/`. The branch of spec 12-13 already uses `@yourbrand.test`, so reuse that rather than inventing another domain. https://www.rfc-editor.org/rfc/rfc2606
- Use plausible, varied, human names (for example "Amara Okafor"), not "Learner 1". Use a fixed list in code, not Faker with a random seed. A hard-coded list keeps names stable across versions of Faker, and a reviewer can read it.
- Name the cohort, course and quiz after something a real organisation would run. Keep the names short enough not to wrap in the tables (FLS has a test for names kept whole in the learners table).
- Put the branded org's name and logo in one constant or shared helper, so every seed command uses the same org. Read the user-docs config's `Example organisation` line.
- Prefer mapping through the persona map (`qa_apply_persona_map`) only for accounts that already exist. If the seed itself creates the final names and emails, the persona map becomes a no-op for them and the order of the two commands stops mattering.

## 3. Backdating timestamps (auto_now / auto_now_add)
- `auto_now_add` and `auto_now` overwrite values in `save()`, so passing `created_at=...` to `create()` is silently ignored. Options, in order of preference:
  1. `Model.objects.filter(pk=obj.pk).update(created_at=ts, updated_at=ts)`. `update()` bypasses `pre_save`, so the value sticks. It also skips signals and `save()` overrides, which is what you want for backdating only.
  2. `bulk_create` also calls `pre_save`, so it does not help. Use `update()` after it.
  3. Last resort: `freezegun`/`time_machine` around creation. It affects every `timezone.now()` call in the block, which is fine for a self-contained seed but fragile to nest.
- Choose one anchor, `now = timezone.now()`, and derive everything from it with `timedelta`. The order has to be consistent: course and content created, then learner work (started, answered, completed), then the retirement timestamp, then the retired flag. Every learner timestamp must be earlier than the retirement time, and content creation earlier than the learner work. Name the offsets as constants (`WORK_DONE = now - 30d`, `RETIRED_AT = now - 7d`).
- Do the creating in this order: create content, create learner work, backdate the work with `update()`, then retire. If retiring goes through a model method or signal that stamps `retired_at`, call it and then `update()` the stamp. Check whether FLS has a `retired_at` or similar field, and whether it is auto-managed (open question for the spec author).
- Use timezone-aware datetimes only (`USE_TZ`). Naive values raise warnings and shift in screenshots.
- Reference: https://docs.djangoproject.com/en/stable/ref/models/fields/#django.db.models.DateField.auto_now_add

## 4. Testing seed commands with pytest-django
- Call with `call_command("qa_create_retire_walkthrough_scenario")` inside a `@pytest.mark.django_db` test. Capture output with `StringIO` only if the command prints something that matters.
- Core tests, each small:
  - Run on an empty database and assert the end state: a retired course, a retired topic and a retired quiz question exist, each with learner work attached.
  - Run twice and assert that row counts (users, cohort, memberships, progress or answers) are equal after the second run.
  - Assert backdating: every learner-work timestamp is earlier than the retirement time and later than the content's creation time.
  - Assert that the data is in the Your Brand organisation, that all learner emails end in the reserved domain, and that no placeholder names ("QA Retire", "Cohort 1", "Retire A") remain.
  - Assert the cohort contains only the intended learners (catches the leftover Retire A/B members).
- Do not freeze time in the test unless the command takes a clock parameter. Assert on relationships (earlier or later), not on exact dates.
- Reference: https://pytest-django.readthedocs.io/en/latest/helpers.html#pytest-mark-django-db and https://docs.djangoproject.com/en/stable/ref/django-admin/#django.core.management.call_command

## 5. Reproducible screenshots from a clean database
- The documented recipe is: fresh DB, `migrate`, seed command(s) in a fixed order, persona map, capture. The seed has to run alone. The reproduce steps in the idea are the acceptance test: on a fresh database, the Report page shows Retired badges, with no placeholder names.
- Verify in CI or by hand with a script: drop and recreate the dev DB, run the recipe, then compare. Keep the seed commands the only source of flow data. Do not hand-edit anything in the admin.
- Avoid anything that varies per run in the captured pages: random names, `now`-relative text ("3 minutes ago"), pks in URLs, and random ordering. Use fixed ordering (explicit `order_by`) and backdate by whole days, so relative dates ("7 days ago") stay stable within the run.
- Keep seeds scoped by flow, one command per walkthrough, each declaring the data it needs. Share helper code (org, users, backdating) in one module, not copied across commands (FLS: no repeated code).
- FLS: type hints on all functions, no `Any`, specific exceptions, no logging, use `select_related`/`prefetch_related`, never edit existing migrations. Put the command in the same app and follow the naming of the existing `qa_create_*` commands.

## Recommended for this spec
1. First read the 12-13 branch's version of the seed (Your Brand, `@yourbrand.test`), and build on it. Expect to rebase.
2. Add a shared helper for backdating through `update()`, and one anchor `now` with named offsets.
3. Re-key placeholder rows, and remove or reuse the leftover Retire A/B accounts.
4. Add the pytest-django tests listed in section 4.

status: ok
