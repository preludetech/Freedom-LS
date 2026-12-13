# Prior art: user manual bugs, render run 2026-12-13

Question: what has already been tried for these bugs, here or elsewhere, and what happened?
Searched `spec_dd/` (all stages), `docs/`, `.claude/`, `claude_plugins/fls-dev/` and the code the
bugs name. Git history could not be run, so earlier work is read from the spec folders.

Short answer: none of the 8 groups has been fixed before. Several have a closely related earlier
decision that constrains the fix. The sibling specs fix different bugs from other render runs.

## Sibling and earlier user-manual-bugs specs (what they covered, so this spec does not repeat them)

| Spec | Stage | Covered |
|---|---|---|
| `user-manual-bugs-2026-12-09` | done | A 2026-12-09 render. Bug 9 was the `qa_create_fresh_course_learners` first-run error. It chose not to absorb `qa-declaration-scenario-first-run-error` and recorded the result on that idea. |
| `user-manual-bugs-message-a-learner` | done | Message-a-learner flow. |
| `user-manual-bugs-resume-a-form-2026-12-09` | done | "Leave and save" dropping answers on the current page; password message naming a "username". It did NOT add an **In progress** state to the course outline (bug 3 here is still open). |
| `user-manual-bugs-render-2026-12-08-upstream` | done | Admin export and guardian permissions page. |
| `user-manual-bugs-read-the-audit-log-and-history-2026-12-09` | done | Audit log and History tab fixes (toolbar chips). Audit log entries keep the labels they were written with (bug 8 last item) was not changed. |
| `user-manual-bugs-render-2026-12-09-manual-render-3-upstream` and `-4-upstream` | done | Extra attempts button rules (cohort admin gets 403 on POST), Course progress admin. |
| `user-manual-bugs-render-2026-12-09-upstream` | done | The Staff table overflowing its card at 1280px. |
| `user-manual-bugs-render-2026-12-09-manual-render-1-upstream` | in progress (idea only) | Learners table cuts names short; a learner who sat a quiz shows "Not started"; a cohort admin gets a 404 on a learner's History tab (decision on whether cohort admins read learner History still open). |
| `user-manual-bugs-render-2026-12-09-manual-render-2-upstream` | in progress (idea only) | Staff table at 1280px with a filter; no **Retired** badge on a learner's Courses tab; retired course report shows Not started. |
| `user-manual-bugs-open-a-cohort-report-2026-12-09-upstream` | in progress (idea only) | Organisation switcher shows initials where the organisation has a logo. Cousin of bug 5 here (initials instead of a logo) but it is the sidebar switcher, a panel framework partial, not course cards. |
| `user-manual-bugs-educator-messaging-settings-2026-12-12` | 1. next (idea only) | The Learners list truncates names at desktop width. |

Not duplicated by this spec: Staff table overflow, Learners name truncation, retired-course
badges, "Not started" status, switcher logo, History tab visibility. Bug 4 (404) is adjacent to
the manual-render-1 History-tab 404, but that one is a missing-permission tab URL for a cohort
admin, not a moderator whose staff record sits in another organisation. Consider whether one
decision (404 vs a 403 page with a reason) should cover both.

## Per-bug findings

### 1. Phone tab row hides later tabs

- No earlier spec addresses the tab strip. `mobile-responsiveness-audit` (done, 2026-03-10) fixed
  tables, progress grid and data-table scroll cues; its plan task 2.2 added a "mobile scroll
  indicator for `c-data-table`" and a shared scroll-detection Alpine component. That is the one
  existing scroll-cue precedent to reuse. Its research (`research_mobile_lms_best_practices.md`)
  says a horizontal tab row is acceptable on phones but wants a scroll cue; "horizontal scroll is a
  fallback, not a primary strategy".
- The tab bar was built in `educator_interface_basic_functions` (done 2026-03-18) as
  `tab_container.html` in the panel framework; it is now inside the extracted
  `django-panel-framework` package. A fix in the tab markup is a package change made in the paired
  package worktree (`Skill(xpkg:extracted-packages)`; `.claude/xpkg/config.md` lists the package).
  Rule: generic panel-framework look and behaviour rules live in the package's
  `visual_checklist.md`, not in the FLS skill.
- Standing visual rule (`.claude/skills/brand-guidelines/visual.md`): "a table wider than the
  screen scrolls sideways inside its container and the page itself does not scroll sideways";
  "every button label sits on one line at 375px, 768px and 1280px". Tab labels should follow the
  same one-line rule. Settings tabs on the cohort and learner pages hold Name/Staff/Status and
  Name/Account panels (educator-interface skill), so Settings and History must stay reachable.
- Earlier QA noted the same class of problem: the progress grid "scrolled sideways, with a note
  that users may not realise more content is to the right" (`cohort-course-progress` QA, line 113,
  rated medium).

### 2. Quiz declaration errors stay after the fix

- Built in `sacaa-complianc-deletion-and-declaration-2-quiz-declaration` (done 2026-11-25). The
  spec chose a dedicated page with a plain server-validated POST: 422 re-render with errors beside
  each field ("Tick the box to make the declaration.", "Type your full name to sign."),
  `aria-invalid`, focus to first error, `required` as first line of defence. Errors clear only on
  the next submit by design. No client-side clearing was specified or tried.
- Its UX research says the server check is the authority and a button stays enabled. Any fix is
  therefore client-side only (clear each message when its field becomes valid), keeping the 422
  server path and the `aria-describedby`/`aria-invalid` pairing, and not disabling the button.
- Open sister idea: `spec_dd/1. next/qa-declaration-scenario-first-run-error/` (seed first-run
  traceback, already fixed in shared `_register`). Unrelated to the UI bug.

### 3. Course outline does not show a started form

- The learner outline partial `course_minimal_toc.html` already carries an `IN_PROGRESS` status
  with the sr-only text "In progress", set from `child.status`. The course card shows In progress
  too (`course_status_label.html`, `about-learner-progress-and-at-risk-flags.md`: 1% to 99%). So
  the product already has the word; the question is why a saved-but-unfinished form does not
  reach that status, and whether it should.
- `user-manual-bugs-resume-a-form-2026-12-09` (done) touched resume behaviour and its research
  recommended "Show progress state on the landing page: In progress: N of M questions answered"
  (NN/g progress indicators: https://www.nngroup.com/articles/progress-indicators/). Nobody built
  it on the outline. The manual sentence was removed, so docs do not currently promise it.
- Related: a failed quiz does not complete its item, so a learner with only failed attempts stays
  at 0% and reads "Not started" (manual-render-1 bug 2, open, product decision pending). The
  decision about which learner states count as "started" should be shared with that one.

### 4. Mark moderator in another organisation gets a bare 404

- Cause is the scoping design: `resolve_scope`/`resolve_organisation` 404 "on a missing slug or no
  access" (`fls-dev:panel-framework` skill, Scoping). 404 for no access is deliberate (does not
  reveal existence), in line with the score-moderation spec where a hand-built POST on a sitting
  the viewer cannot open "is a 404 and writes nothing".
- `better-error-messages` (done 2026-12-12) is the closest precedent for giving a refusal a reason:
  it added a branded `403_csrf.html`, `403_client_ip.html`, a `handler403` in `config/urls.py` and
  `ClientIPUnavailable(PermissionDenied)` so the handler can tell refusals apart. It explicitly
  left "the generic `403.html` permission-denied copy" out of scope. A staff-with-no-reach page
  could reuse that pattern (a `PermissionDenied` subclass, a page that says why and what to do).
  Its tests live in `freedom_ls/base/tests/invariants/test_error_pages.py`, which covers noindex,
  no-leak and distinct-title invariants for each error page.
- Role seed: `qa_create_mark_moderation_scenario` and the role registry
  (`freedom_ls/role_based_permissions/roles.py`) define Mark moderator. Moderator role is
  object-scoped; "staff record in another organisation" is a state the seed built by hand during
  the render.
- Constraint: 404 vs 403 trades enumeration safety for clarity. Revealing "you have a role here
  but your staff record is elsewhere" leaks only to someone who already holds a role in that
  organisation, but that is a decision for the spec.

### 5. Northwind Logistics shows "NL" initials

- `freedom_ls/dev_tools/demo_organisations.py` creates Harbour College and Northwind Logistics
  with `(name, slug, bio)` only; it sets no logo. So it is missing seed artwork, not a code fault
  (the idea's hunch holds). Harbour College would show initials too unless the render's
  `ensure_your_brand_organisation` / hand work gave logos to some organisations.
- Precedent for seeding logos: `freedom_ls/qa_helpers/your_brand.py` (`ensure_your_brand_organisation`)
  fills `logo`, `logo_on_dark` and `profile_logo` from `freedom_ls/qa_helpers/fixtures/*.png`,
  "each field set only when empty, so a logo someone replaced by hand survives a re-run". Fixtures
  `northside-*.png` already exist and the user-docs config says the Data helper uses them. Copy
  that pattern for the demo organisations rather than inventing another.
- Cousin idea (in progress): organisation switcher initials (see sibling table).

### 6. Learner import example email

- `freedom_ls/educator_interface/learner_import.py` has `TEMPLATE_EXAMPLE_ROWS` with
  `ada@example.com` and `grace@example.com`; `FULL_EXAMPLE_ROW = TEMPLATE_EXAMPLE_ROWS[1]` feeds
  the on-screen example and the downloaded `learner-import-template.csv`.
- The screen was designed in `educator-interface-design-learner-csv-upload-design-fix` (done
  2026-11-08); its frontend QA step pins the visible examples (`grace@example.com`, `Grace`,
  `Hopper`, `Cohort name`). Tests also pin it: `educator_interface/tests/playwright/
  test_learner_import_flow.py`. Changing it means updating that QA text and test.
- `example.com` is the reserved example domain (RFC 2606), so the value is safe on its own; the
  idea wants it taken from the site. The site's domain is available to the view; no earlier spec
  tried that.

### 7. Demo content placeholder text

- `demo_content/` holds the files named in the idea (`functionality_demo_end_with_quiz` pages
  with "blah" text, `functionality_demo_presence_rule/01. start-here`, etc.). The Welcome topic in
  `functionality_demo_course_parts/01. Getting Started/01. welcome/content.md` has
  `due_date: 2024-01-31`, confirming the "Missed deadline" cause.
- Earlier specs built these courses for functional demonstration: `create_demo_course_with_parts`
  (done 2026-03-01), factory-boy and the sacaa-compliance specs (each added a `functionality_demo_*`
  course). They were never meant to be learner-facing prose, and several specs and QA scripts
  refer to them by title ("Functionality Demo - shuffled quiz", "... timed quiz",
  "... minimum learning time"). Tests also match the text (`content_engine/tests/management/
  commands/test_content_save.py`). Renaming the content means updating those QA references and
  tests. The `cohort-course-progress` QA already flagged "Functionality Demo - show" as making
  similar courses hard to tell apart.
- The manual's workaround was a renaming after-seed (`qa_apply_persona_map`, which renames users
  only, see below). The `user-manual-cloud-parity` spec (done) says the project's "After seed" may
  also retitle demo courses, and that First Class loads courses from the live `ls_content`
  checkout. Fixing the demo content in this repo removes the need for that retitling.
- Seed commands also look content up by these titles (bug 8), so a content rename and a seed
  change should land together.

### 8. QA seeds build test-looking data

- Persona handling today: `.claude/user-docs/config.md` sets `After seed: uv run python manage.py
  qa_apply_persona_map <PERSONA_MAP>` and `Persona map: .claude/user-docs/personas.md`. The
  command (`freedom_ls/qa_helpers/management/commands/qa_apply_persona_map.py`) renames users by
  their original email; it deletes a copy an earlier run renamed, or deactivates and moves it to a
  `.invalid` address. It does not touch content, cohorts, organisations or audit log labels. It
  is "safe to re-run", but a seed run after it and not recognising the renamed email makes the
  second copy the idea describes (per the idea, bug 8 related faults).
- Existing target-organisation pattern: `ensure_your_brand_organisation` (`qa_helpers/your_brand.py`)
  and `qa_create_your_brand_world`; the 12-09 renders ran `qa_create_your_brand_world` plus
  `qa_manual_*` commands (`qa_manual_staff_roles`, `qa_manual_retire_content`,
  `qa_manual_quiz_attempts`, `qa_manual_audit_log_and_history`) that already seed in Your Brand. The
  `qa_create_*` seeds named in the idea predate that and use `@qa.test`, `qa_*` and `qa-*` emails.
  The persona map lists emails such as `edu@qa.test`, `qa-mark-moderator@example.com`,
  `qa-restart-c@example.com` and `qa_fd_super@email.com`; those are the seed identities a rewrite
  must keep stable or update in step with the map.
- Seed idempotency precedent: `_register` in `qa_create_dashboard_paging_fixtures.py` was changed
  by `user-manual-bugs-2026-12-09` (no longer `get_or_create`; the traceback came from on-commit
  hooks firing inside an `except`). That fix is shared by seeds that use `_register`.
  `qa-declaration-scenario-first-run-error` records the result.
- Data helper guide for QA data: `claude_plugins/fls-dev/resources/qa_data_helper.md` (not read in
  detail). `.claude/agent-memory/sdd-qa-data-helper/` holds per-seed notes (for instance
  `reference_deadlines_seed_command.md`, `reference_rich_dashboard_learner_command.md`) a change
  to a seed should keep in step.
- `demo-cohorts-seed-command` (1. next) and `dev-site-bootstrap-command` (1. next) are open ideas
  to give a project's dev site believable cohorts; the first keeps names/emails deterministic from
  the index so re-runs add nothing. A reusable shape for "believable, idempotent" seed data.
- "Version not recorded" and audit log labels: no earlier spec addressed missing question versions
  from `qa_create_attempt_review_scenario` / `qa_create_disturbance_quizzes`. Content snapshots and
  versioning came from the sacaa-compliance versions specs (done 2026-12-08, e.g. `...content-
  versions-and-access-5-answered-version-review`) and `spec_dd/0. paused/content_snapshots`. The
  audit log keeps its labels by design (append-only, "labels they were written with").

## Feedback and rule files that constrain these fixes

Rule files per `.claude/sdd/config.md`:
`.claude/skills/brand-guidelines/visual.md`, `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`,
`.claude/skills/brand-guidelines/voice.md`, `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`,
the user-docs `page_standard.md`, and the sdd mockups skill. Relevant rules:

- Tabs, tables, labels at 375px, 768px, 1280px (visual.md). A page must not scroll sideways.
- Settings tab is the last resort for actions; the cohort Settings tab is Name, Staff, Status.
- Error and empty-state copy follows voice.md: name the problem, suggest the fix, no blame; no
  words like "invalid" or "required" alone (from the declaration spec's UX research).
- Generic panel-framework rules live in the package's `visual_checklist.md`; a rule captured there
  is a package change, not an FLS skill change.
- `update_product_docs.md`: user manual screenshots show the feature "working as intended", never
  a 403/404 or error state. This is why bug 4's evidence matters only for the fix, not the manual.
- CLAUDE.md conventions: HTTP 422 for HTMX validation errors; Don't add logging; type hints; no
  `# type: ignore`; never edit existing migrations.
- Tests that pin current behaviour (change in step): learner import Playwright test, error-page
  invariants, `content_save` tests, `test_user_docs_fls_wiring.py` (persona map shape and flow
  actor/persona consistency, "Example organisation", "Persona map" keys).

## Outside prior art (not fetched, general knowledge, unverified)

- Horizontal tab overflow: Material Design "scrollable tabs" and NN/g guidance both advise a
  visible cue (clipped last tab, fade, chevrons) or collapsing to a menu. Pages:
  https://m3.material.io/components/tabs/guidelines and
  https://www.nngroup.com/articles/mobile-tabs/ . These were not opened in this run; confirm
  before citing in the spec.
- Inline validation clearing on correction (GOV.UK "error summary", WCAG 3.3.1 / 3.3.3) is covered
  by the declaration spec's own UX research already in this repo.

status: ok
