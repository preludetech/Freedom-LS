# Prior art: user manual bugs, render run 2026-12-16

Question: what has already been tried, here or elsewhere, and what happened? Searched `spec_dd/`
(all stages) by Grep/Glob; git could not be run. Code was not read.

Short answer: none of the A bugs (1-6, 7) has an earlier spec, idea or QA report. Part B and
the FLS side of part C overlap heavily with the done spec `user-manual-bugs-render-2026-12-13`,
which already set the seed-naming rules this spec must follow or extend.

## A. Product: no prior work found

- **Quiz attempt end time / timezone (A1), results table collapse (A2), bulk selection on resize (A3),
  History actor names (A4), question id on Paper (A5), Learners-list progress for Ben Carter (A7):**
  no earlier idea, spec or QA report names any of them. A5 is settled in `answers.md`: remove it.
- **Email footer port (A6):** the footer showing the site domain was a deliberate feature of
  `spec_dd/3. done/2026-06-15_00:19_email-styling/` (`qa_report.md:61,75` pins
  "`FirstClass | 127.0.0.1`"; `idea.md:19`: footer uses `current_site.name` / `current_site.domain`).
  So the footer reads `Site.domain`, which holds `:8000`. Closest fix:
  `spec_dd/3. done/2026-12-17_06:20_forced-site-name-for-host-based-site-lookup/` made
  `FORCE_SITE_NAME` reach Django's `get_current_site` (host with/without port lookup) for
  requests; it left the `request=None` path (allauth emails) on `SITE_ID` only (spec lines 29-31).
  Read that spec before touching the footer: the email path is the one it explicitly did not cover.
- **Organisation logos (A7, chip/switcher):** `spec_dd/3. done/2026-12-17_13:53_organisation-switcher-initials-match-mark/`
  (landed 2026-12-17, just before this branch) made the switcher's initials match the mark; it
  keeps the initials fallback for an organisation with no logo (spec line 7, 148). So an "N" tile
  for a logo-less organisation is by design. The fix for A7 is seed data, not the switcher.
  `user-manual-bugs-render-2026-12-13` R5 already gave Harbour College and Northwind Logistics
  logos in `freedom_ls/dev_tools/demo_organisations.py` (sets fields only when empty, shared
  loop with `qa_helpers/your_brand.py`). This render still saw "N" for Northwind and "DemoDev":
  check whether R5 landed and whether the demo-org logos are applied to the organisations the
  seeds use. DemoDev has no logo seed anywhere.
- **Audit log "Role removed" icon (A7):** `user-manual-bugs-read-the-audit-log-and-history-2026-12-09`
  (done) fixed toolbar chips only. `user-manual-bugs-render-2026-12-13` out-of-scope note:
  `AuditLogEntry` rows are append-only and keep the labels they were written with. Any actor-name
  fix (A4) must respect that: do not rewrite stored entries; resolve names at render time.

## B. Seeds and demo content: decisions from the 2026-12-13 spec

`spec_dd/3. done/2026-12-17_10:29_user-manual-bugs-render-2026-12-13/` (`1. spec.md`, `research_prior_art.md`)
is the direct precedent. It already:

- Decided: "Seeds create people under their final names, in Your Brand. The persona map then has
  nothing to rename, so a re-run finds the same person instead of making a second copy." A second
  organisation uses Northwind Logistics from `ensure_demo_organisations`.
- R9: seeds keep their command names; no "QA" in names, no `@qa.test`/`qa_*`/`qa-*` emails,
  `@yourbrand.test` people; lookups by keys a rename cannot change (email, slug, uuid, cohort name in
  organisation); run twice, no duplicates. Listed 15 seeds (direct messaging, learner administration,
  course restart, mark moderation, extra attempts, attempt review, force delete users, disturbance
  quizzes, multiselect scoring, deadlines, retire walkthrough, audit log history, course content
  preview, question access, course structure variants).
- R10: remove persona-map lines whose old email no seed creates; keep a self-line only to set the
  persona's shared password. Map is `.claude/user-docs/personas.md`; shape pinned by
  `test_user_docs_fls_wiring.py`.
- R7/R8: demo course `slug` in front matter; Functionality Demo titles, "blah" text,
  `CORRECT` options and the Welcome due date replaced with believable text.

Its `todo.md` shows the seed documentation item (`qa_data_helper.md`) ticked, so it landed. The
2026-12-16 idea shows seeds still produce test-looking names (extra attempts, disturbance, mark
moderation, attempt review, multiselect, content preview, declaration, retired content, course
restart), plus seeds the 12-13 list did not name (`qa_create_form_question_types`,
`qa_create_quiz_declaration_scenario`, `qa_create_retired_content_scenario`,
`qa_create_report_cohort`, access-report/clean seeds, `qa_create_fresh_course_learners`, the
"QA Markdown/Hostile/Outline" category and course seeds). Either 12-13 R9 did not reach these
seeds' output, or the render ran seeds that were not rewritten. Re-read the seeds before assuming
what is still wrong.

Constraint changed by `answers.md` against 12-13: the 12-13 spec (R8) rewrote placeholder demo
course content and titles. This spec leaves demo-course content alone (B1): do not repeat R8.
QA naming no longer matters, so old QA text and tests need not be kept in step (12-13 R9/Testing
tied renames to QA references and tests).

Other seed-related decisions to honour:

- `user-manual-bugs-2026-12-09` bug 9 and sibling idea `spec_dd/1. next/qa-declaration-scenario-first-run-error/`:
  `_register` in `qa_create_dashboard_paging_fixtures.py` was changed away from `get_or_create`
  (on-commit hooks in an `except`). Idempotent seeds share that fix.
- `qa_create_fresh_course_learners`: 12-13 R9 sets the password only on create or with `--password`.
  The idea's "`--email-a` resets the password of a persona already renamed" is the same family.
- `spec_dd/2. in progress/user-manual-bugs-user-manual-bugs-render-2026-12-09-manual-render-2-upstream-2026-12-14/idea.md`
  (idea only, no spec): `qa_create_retire_walkthrough_scenario` retires nothing, placeholder
  names "QA Retire Cohort", "Cohort 1/2", learners `qa-cohort-1@example.com`, data not in Your
  Brand. It overlaps B2/B3/B4 here. Decide whether this spec absorbs it and say so.
- `spec_dd/1. next/demo-cohorts-seed-command/idea.md`: deterministic names/emails from an index so
  re-runs add nothing. A reusable shape for believable, idempotent data.
- Per-seed Data-helper notes live in `.claude/agent-memory/sdd-qa-data-helper/` and
  `claude_plugins/fls-dev/resources/qa_data_helper.md`; keep in step with renamed seeds.
- 12-13's "version not recorded" fix: seeds call `save_question_version(...)` per question
  (attempt review, disturbance, and the shared `_create_form`). B2's "questions record no commit" /
  "versions saved a day after the attempt started" likely means that call is missing or mistimed.

## C. The render (FLS side)

- **Dev password validators (C1):** `config/settings_base.py` `AUTH_PASSWORD_VALIDATORS` was set by
  `3. done/2026-03-13_21:21_security-audit` (`1. spec.md:177`, `2. plan.md:67-91`; four validators,
  min_length 12). `3. done/2026-06-26_14:55_concrete-implementation-helpers/` (`1. spec.md:116`,
  `2. plan.md:130`) put a "relaxed `AUTH_PASSWORD_VALIDATORS`" in the dev settings
  deliberately (with dev `SECRET_KEY`, `INTERNAL_IPS`, debug toolbar). The empty dev list is
  therefore intended for ease of development; the fix must not weaken production defaults and
  should let the render turn the rules on. `3. done/2026-12-12_10:01_passwords-show-hide` and
  `user-manual-bugs-resume-a-form-2026-12-09` (password message naming a "username") touched the
  password screens, but not validators. Also `learner-create-an-account-03.png` showing the debug
  toolbar ties to `INTERNAL_IPS`/toolbar in the same dev settings.
- **Flow map entries (C2/C3):** no earlier spec on `Start:` paths. The 404 is the `/educator/`
  scope root: scoped paths carry the organisation slug (`resolve_scope`/`scope_root_view` in the
  panel framework; `fls-dev:panel-framework` skill, Scoping). The flow map lives under
  `.claude/user-docs/` (config and `personas.md`). Persona-name entries ("QA qa-open-course") and
  old seed emails are the same cause as B: the map and seeds must move together. The earlier
  `test_user_docs_fls_wiring.py` pins persona map shape and flow actor/persona consistency; update
  with the map. `user-docs` plugin changes and the re-render are out of scope per `answers.md`.
  Established in `3. done/2026-12-07_09:35_new-plugin-user-docs/` (spec, research_codebase) and
  `3. done/2026-12-09_11:08_user-manual-cloud-parity/`.

## Constraints to carry into the spec

1. Do not rewrite append-only `AuditLogEntry` rows (A4 and the audit-log icon).
2. Seeds: final names, Your Brand (Northwind Logistics for a second organisation), `@yourbrand.test`
   emails, no "QA" names, lookups by stable keys, safe to run twice (12-13 R9).
3. Demo-course content stays as is (`answers.md`); QA naming and old QA references need not be
   preserved (`answers.md`).
4. Dev validators are relaxed on purpose; production defaults stay.
5. Initials fallback for logo-less organisations is by design; fix logos in seeds.
6. Footer/domain: the allauth `request=None` path was left out of the 12-17 FORCE_SITE_NAME spec.
7. xpkg: a panel-framework fix (results table layout, bulk selection) goes through
   `Skill(xpkg:extracted-packages)`, not `site-packages`.

status: ok
