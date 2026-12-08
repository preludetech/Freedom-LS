# Research: codebase (improve-user-docs-plugin)

All paths are from the worktree root. Counts are from the manual as it stands on this branch
(`captured` hashes 2946e9cb7 and 7b686b608).

## 1. The manual today

- 29 task pages: learner 10, educator 8, author 8, admin 3. Plus 3 concept pages in
  `docs/user_manual/reference/` (`about-educator-roles.md`, `about-custom-roles.md`,
  `about-quiz-attempt-records.md`; also `about-content-ids.md` and `about-loading-course-content.md`,
  so 5 in total), the top `index.md` and 6 index files.
- 16 flows in `.claude/user-docs/flows.md`, in 5 topics: Courses and content, Messaging,
  Quizzes, Presence and inactivity, Users and roles.
- The project has no upstream: `.claude/user-docs/config.md` leaves `Upstream name`,
  `Upstream path`, `Bug classification`, `Upstream flow map` and `Upstream manual` blank.
  `Commit command: git commit`, `Todo helper` and `Hotfix command` point into control_plane_plugins.

## 2. Repeated navigation: counts and sequences

Pages whose first numbered steps repeat a navigation sequence (grep of `^1\.`-`^3\.` in the
audience folders). Each repeats the same screenshots too, one image per step.

| Repeated sequence | Pages (steps) | Count |
| --- | --- | --- |
| **Open the educator interface**: "On any page, select your initials at the top right" then "In the user menu, select **Educator Interface**. The educator **Dashboard** opens." Then a sidebar step | `educator/give-access-to-quiz-questions.md` (1-2, sidebar **Courses** 3), `educator/message-a-learner.md` (1-2, **Learners** 3), `educator/moderate-a-quiz-mark.md` (1-2, **Learners**), `educator/read-a-learners-conversations.md` (1-2, **Learners**), `educator/review-a-quiz-attempt.md` (1-2, **Learners**), `educator/spot-retired-content.md` (1-2, **Cohorts**), `educator/view-quiz-questions.md` (1-2, **Courses**) | 7 of 8 educator task pages (all but `review-a-disturbed-quiz-attempt.md`, which already cross-links "steps 1 to 6 of" `review-a-quiz-attempt.md`) |
| **Open the Admin Panel**: "On any page, select your initials ... In the user menu, select **Admin Panel**. The **Site administration** page opens." Then "In the admin sidebar, under <group>, select <model>" | `admin/choose-who-learners-can-message.md`, `admin/force-delete-a-user.md`, `admin/review-automatic-exits.md` (each steps 1-3) | 3 of 3 admin pages |
| **Open your course from the learner dashboard**: "On the **Dashboard** page, under **In progress**, select your course card. Selecting anywhere on the card opens the course where you left off." | `learner/continue-a-course.md`, `leave-a-timed-quiz.md`, `retake-a-quiz.md`, `sign-a-quiz-declaration.md`, `stay-active-on-a-timed-page.md` (2 steps), `take-a-quiz-with-a-question-pool.md`, `take-a-shuffled-quiz.md`, `take-a-timed-quiz.md` (2 steps) | 8 of 10 learner pages; most then repeat "On the quiz page ... select **Start Form**" |
| **Open Messages** (speech bubble icon at top right, then the **Messages** panel) | `learner/reply-to-a-message.md`, `learner/start-a-conversation.md` | 2 |
| **Find a learner**: sidebar **Learners**, then the learner's name | `message-a-learner`, `read-a-learners-conversations` (name), `moderate-a-quiz-mark`, `review-a-quiz-attempt` (Learners list) | 4 pages; the next steps (learner -> **Courses** tab -> course -> quiz row -> attempt) are repeated in `moderate-a-quiz-mark` and `review-a-quiz-attempt`, and referenced by number from `review-a-disturbed-quiz-attempt` |
| **Open a course's Content tab** (sidebar **Courses** -> course name -> **Content** tab) | `give-access-to-quiz-questions.md` steps 3-5 and `view-quiz-questions.md` steps 3-5 (same shape) | 2 |
| **View course content / see Needs permission** | `give-access-to-quiz-questions.md` section "Check what you can see now" (steps 1-6); `view-quiz-questions.md` repeats the same Courses -> course -> Content path | 2 |

Totals: 18 of 29 task pages open with a repeated navigation block (7 + 3 + 8; the Messages and
Find-a-learner and Content-tab sequences overlap with these pages, except the 2 Messages pages
make it 20). Author pages (8) are settings pages with `url_paths: []`, no steps, so they are not
affected. Seven educator, three admin and eight-to-ten learner pages each carry two to three
repeated screenshots for the opening steps (roughly 45-55 duplicate images under
`docs/user_manual/images/`: `<audience>-<slug>-01.png` to `-03.png` for these pages).

Shared page candidates the idea names: `navigate-to-educator-interface.md` (7 pages),
`viewing-course-content.md` (2 pages). The scan suggests more: open the Admin Panel (3), open your
course from the dashboard (8), open Messages (2), find a learner and open their course (4-5).

Wording shows the pattern is mechanical: "On any page, select your initials at the top right. The
user menu opens." appears 10 times verbatim (7 educator + 3 admin).

## 3. Plugin: what must change

Plugin root `claude_plugins/user-docs/`.

### 3.1 `resources/page_standard.md` (the rules)

- Line 49-53, "Task page shape" item 6 (Numbered steps): "The first step opens the screen the
  task starts on, from the screen the reader sees after signing in, through the navigation they
  would use. In a part after the first, the first step opens that screen from where the previous
  part left the reader, or from the navigation when the reader arrives later." This is the rule
  that produces the repeated steps. It must change to: the first step is one linked step into a
  shared flow page (answer: "Open the course's Content tab (see How to view course content)",
  no repeated screenshots, the reader stays in the page's step sequence).
- Line 40-57 task page shape needs new slots: a "Where you are / what this page shows"
  explanation, and (educator pages only) the "Role | Can do this" table "near the top", most
  naturally directly after **Who this is for**. Item 3 "Who this is for" currently names the
  audience and "the role or permission the task needs": the roles table replaces the free-text role
  prose (`moderate-a-quiz-mark.md`, `read-a-learners-conversations.md`, `view-quiz-questions.md`,
  `give-access-to-quiz-questions.md` all carry such prose, which duplicates `about-educator-roles.md`).
- Item 6 also says "Each has one action and one screenshot." A linked-step has no screenshot, so
  this rule needs an exception.
- "File location" (line 10-19): defines only task pages in `<audience folder>/` and concept pages
  in `reference/`. A shared flow page is a third kind: it is a task page without its own flow in
  the usual sense. Decide where it lives (an audience folder per the audience that uses it, e.g.
  `educator/navigate-to-the-educator-interface.md`; or a new folder), its image naming
  (`images/<folder>-<slug>-NN.png` works unchanged) and whether it needs `flow:`.
- "Front matter" (line 21-38): `flow` is "The flow id from the flow map. Task pages only" and
  `url_paths` "Task pages only". A shared page has no flow-map flow unless the flow map gains one;
  the front matter needs either a new key (e.g. `kind: shared`/`shared_by`/`uses`) or the shared
  page gets its own tiny flows.md entry. A dependency key (pages listing which shared pages they
  use, or shared pages listing dependents) is needed for refresh (see 3.4).
- "Writing for the audience" (line 106-117): add the DRY/cohesion rule here (idea item 5:
  repeating obvious content is bad; repeating for clarity is acceptable; link instead). The nearest
  existing rule is "One technical page per audience" (line 111). Also add the "this page shows ..."
  explanation rule (idea General item 1).
- "Link only pages and images inside the manual directory ... Link the page written for the
  reader's own audience. A page for one audience links another audience's page only for what that
  other audience does" (line 180-184). A shared page used by several audiences (e.g.
  "open your course from the dashboard" is learner-only, but a "how to find course content" could be
  used by educator and author) conflicts with this. Educator pages link `reference/` pages freely;
  a shared page in `reference/` would break the rule that `reference/` is concept pages with
  `kind: concept`, no steps (line 162 "A concept page has no steps"). Cleanest: shared pages live
  in the audience folder of the actor who follows them. Educator pages then link only educator
  shared pages.
- "Several tasks on one page" (line 71-77) and "Flows with more than one acting audience"
  (line 186-193): "Part N of M" / "What happens next". A shared page is not a part of a flow; say so.
- "Index rules" (line 195-216): every task page must be listed in its audience index and in
  `index.md` under a Topic. A shared page needs a decision: listed in the audience index (probably
  under its own "Getting around" or a first line) and in `index.md` under a Topic named by the flow
  map. A topic like "Getting around" would need a flow-map `Topic:` for it.
- "Refresh rule" (line 218-223): "rewrite it from the new run. Keep each existing sentence that
  still matches". Needs a clause for a page that uses a shared page (keep the one linked step;
  never re-expand it).
- "Explaining a choice" (line 132-150) and "Settings page shape" (line 79-104) are unaffected,
  except that the roles table is a new "choice-like" explanation.
- Existing test pins on page_standard wording (`tests/test_user_docs_commands.py:124-143`): the test
  `test_page_standard_holds_the_shared_rules` requires these phrases to remain: "Part N of M",
  "What happens next", "Page sources guide", "Related pages", "Result", "Who this is for", "Before
  you start", "Vocabulary", "<audience folder>", "<reader-facing name>", "Explaining a choice", "kind:
  concept", "# About <subject>", "Several tasks on one page", "Name the whole area that responds". A
  rewrite of item 6 must keep these. `test_page_standard_names_every_front_matter_key_the_check_requires`
  (line 113) requires each key in `check_manual.py`'s `FRONT_MATTER_KEYS` (+ `part`) to appear in
  backticks in page_standard. Any new required key needs the doc too.

### 3.2 `scripts/check_manual.py` (and `check_manual.sh`)

Checks it runs today: image/link resolve and stay inside the manual; every image has a caption
under a blank line (`caption_problems`, lines 135-149); front matter keys present
(`FRONT_MATTER_KEYS = ["flow","audience","url_paths","source_files","captured"]`, line 21;
`CONCEPT_FRONT_MATTER_KEYS` line 22); each task page listed in its audience index and in
`index.md`; each concept page in `reference/` with `kind: concept` and listed in each named
audience index; no unlinked or over-size image.

What would reject the new shapes:
- **Front matter**: a shared page with no `flow` (or `url_paths`) fails with "front matter lacks
  flow". `required_front_matter_keys` (line 100-103) branches on `kind == concept` only; add a
  third branch for shared pages, and the new required keys.
- **Page location**: `task_pages` (line 209-214) is every `.md` under an audience folder; a shared page
  placed in an audience folder is checked as a task page (needs `flow` key, index listing). Placing
  it in a new top-level folder: `audience_folders` (line 152-157) treats any folder not in
  `NOT_AUDIENCES = {"images", "reference"}` as an audience, requiring its own `index.md`
  (line 247-256 "index is missing").
- **Captions**: a linked-step page has no images; a step "may skip the screenshot" already, so OK.
  Shared pages with images are fine.
- **Images**: `no page links this image` (line 286). When a page drops its three opening steps its
  `-01`..`-03` images must be deleted and later images renumbered, or left with gaps; the
  step-number-NN naming (page_standard line 15-16) says NN is the step number, so renumbering
  triggers a rename pass for every affected page.
- **New checks the new rules need (none exist)**: a roles table present on every educator page
  (heading/columns `Role` and `Can do this`); a task page's opening steps linking a shared page
  rather than repeating the sequence (e.g. flag the verbatim "select your initials at the top
  right" line outside shared pages); link-to-shared-page resolves (existing link check covers
  that); every shared page listed in indexes. Also an optional dependency check (page uses `uses:`
  entries that resolve to real shared pages).
- Tests that pin this script: `tests/test_user_docs_check_manual.py` (uses `KEYS = ["flow",
  "audience","url_paths","source_files","captured"]` and a CLEAN_FILES tree); changes to required
  keys or new checks need new cases there. `tests/test_user_docs_portability.py` and
  `tests/test_user_docs_init.py` also read plugin files (not yet inspected in detail).

### 3.3 `resources/flow_map.md` and `.claude/user-docs/flows.md` (flow map format)

- Shape: `## <flow-id>` with `Topic`, `Seed`, `Start`, `Personas`, `Actors` (one page per actor
  persona), `Concepts` (`reference/<slug>.md | <subject> [| <topic>]`). A shared flow page is
  driven in the browser too (it needs screenshots), so it fits a flow with one actor and a `Start`
  of the dashboard `/`. Today every flow is a user task with a seeded scenario; a navigation flow's
  seed could be `none` and its persona any existing educator.
- Two decisions the spec needs: (a) shared pages get their own flow-map flows (e.g.
  `navigate-to-educator-interface`, Topic: "Getting around") so `document_flow` can drive and
  refresh them; (b) a new field is needed to record dependencies, such as `- Uses:` listing the shared flow ids a
  flow's pages link, so `update_user_manual` and `render_manual` can order and refresh them. (The
  existing `Concepts` field is the nearest analogue: pages link concept pages, and "Every
  concept page is named by at least one flow". A `Uses` field mirrors it for shared flows.)
- Flows today have `Start` of `/educator/learners`, `/courses/...`, `/admin/...`. The seven
  educator flows start at `/educator/learners` already, i.e. the flow map already assumes the persona
  is past the navigation. Under the new rule, the run for a task page starts from the screen the
  shared page leaves the reader on; `document_flow.md` Step 3 line 102-105 ("log in as the persona,
  then reach the flow's `Start` path ... through the navigation from the screen the persona lands
  on: that navigation is the page's first step") must change to: reach `Start` by the shared flow, and
  write that as one linked step instead of capturing it.
- Layering (`Upstream flow map`): `Override` replaces whole list fields (`Personas`, `Actors`,
  `Concepts`); a new list field `Uses` would follow the same rule; `flow_map.md` line 58 needs it added.
- Flow `question-bank-access`: Actors are `nina -> educator/give-access-to-quiz-questions.md` and
  `hal -> educator/view-quiz-questions.md`. The new "How to give a staff role" page needs either a
  new flow (e.g. `give-a-staff-role`, Topic `Users and roles`, persona an org admin, `Concepts` linking
  `about-educator-roles.md`) or becoming the first actor page of `question-bank-access`
  (nina's page then shrinks, per answer 3).
- Existing flows that start at `/educator/learners` but have an author first actor
  (`retire-content`, `quiz-disturbance`, the `none`/`none` author personas) do not walk the
  educator navigation in the author page; the educator part's first step is the repeated block.

### 3.4 Commands

- `commands/document_flow.md` (the writing driver):
  - Step 3 (line 102-105): the "navigation from the screen the persona lands on" rule, noted above.
  - Step 3 browser-step list (line 116-134): screenshots every step; a linked step needs none.
  - Step 5 (line 150-187): "Write each manual page" by `page_standard.md`; add: shared-page handling,
    writing the "where you are" lines, building the roles table. Add a rule to link, not repeat,
    shared steps, and a check for a third repeated step across pages.
  - Step 6 "Check other pages" (line 189-192): refreshes any page whose `url_paths` lists a path this
    run visited. This is the existing dependent-page mechanism, keyed on `url_paths`. For shared
    pages it will not trigger because pages that only link a shared page no longer list its paths in
    `url_paths`. Needs: after a shared page changes, list pages that link it (grep the manual for
    its filename, or read the `Uses` field) and check their one linked step's wording still matches
    (not re-run them).
  - Step 8 (line 234-244): runs `check_manual.sh`.
  - `tests/test_user_docs_commands.py:86-165` pins phrases in `document_flow.md` ("List every
    choice the flow makes", "Write each choice section", "Outline the whole area that responds",
    `<Manual directory>/reference/`, "reference/index.md", "mode: hook", "base-url=", "changed:", "Fix in:
    upstream", `Hotfix command`...). Keep those. It also asserts `document_flow.md` does NOT contain
    "## Who this is for" or "- Seed:" (page and flow shapes live in the resources only).
- `commands/update_user_manual.md`:
  - Step 1.3 (line 33-35): a page is affected when its `source_files` shares a path with the diff.
    Group by flow. A task page that links a shared page and no longer drives the navigation will not
    list the navigation's files (`header_bar_user_menu.html` etc.) in `source_files`, so it is not
    flagged when the menu changes; the shared page's own `source_files` is flagged, and its dependent
    pages must then be added (they are not re-run unless their own source changed, but the linked
    step wording may need checking).
  - Step 2 "unsure flows" (line 41-48): the shared navigation partials (`header_bar_user_menu.html`,
    a base layout) are shared files used by many screens, which Step 2 already calls unsure; with
    shared flow pages that file now maps to exactly the shared page.
  - Step 6 (line 73-80) "Find new screens" adds `- [ ] Document <flow> ...` todo lines.
  - Hook-mode tests: `tests/test_user_docs_commands.py:168+` (`update_user_manual` same tools,
    names inputs/endings).
- `commands/render_manual.md`: runs every flow in the effective flow map in flow-map order (Step 1)
  with a resumable progress file `.claude/user-docs/render-progress.md` (`pending|done|failed`).
  Shared flows are ordinary flows here, which works provided they run before the flows that link them
  (flow-map order, so shared flows listed first). Because render "retakes every screenshot" and
  "Text changes only where the screen did", a re-render run does not convert existing pages to the new
  shapes; the whole-manual re-run in the spec needs a different mode (the "rewrite under the new
  standard" pass, i.e. `update_user_manual` or `document_flow` over every flow without `render`, or a
  new command argument). `render_manual` text-change rule would block it (render text only changes where the screen did).
- `commands/init.md`, `resources/init_steps.md`, `templates/*`, `README.md`: the init templates
  seed `config.md` keys (`resources/config_keys.md` documents them). Any new config key (e.g. a
  "Permission source guide" so the plugin knows where roles live, like `Page sources guide`) needs
  `config_keys.md`, `templates/config.md`, `templates/config.local.md`, `init_steps.md`, the FLS
  `.claude/user-docs/config.md`, `claude_plugins/fls-dev/resources/init_steps.md` (the table at line
  97-119 that fills each key), and tests (`tests/test_user_docs_init.py`,
  `tests/test_user_docs_fls_wiring.py`, `tests/test_user_docs_portability.py`).
- `resources/config_keys.md` line 45-46 `Page sources guide`: "explains how to find the source
  files that render a URL path". The permission source for the roles table is a new concern: it is
  not a URL-to-file mapping but a role-to-capability one. Either extend the Page sources guide
  (`claude_plugins/fls-dev/resources/user_manual_page_sources.md`, which today has 5 steps, none on
  permissions) with a "Who can use the screen" step, or add a new key. The generic plugin must not
  name `roles.py` (FLS-specific, see CLAUDE.md "FLS names, paths and values go in `fls-dev`").

## 4. Where role and permission definitions live (to derive a per-page roles table)

- `freedom_ls/role_based_permissions/roles.py`: `BASE_ROLES = SiteRolesConfig({...})`, each a
  `Role(display_name, assignment_scope, lti_role, description, permissions: frozenset[str])`.
  Roles with permissions: `site_admin` (SCOPE_SITE), `cohort_admin`, `cohort_viewer`,
  `organisation_admin`, `organisation_staff_viewer`, `organisation_staff_roles_viewer`,
  `question_bank_viewer`, `mark_moderator` (all SCOPE_OBJECT). Placeholder roles with empty
  permissions: `system_admin` (SCOPE_SYSTEM), `learner`, `observer`. The docs' roles table must cover
  the 8 educator-relevant roles, not placeholders.
- `freedom_ls/role_based_permissions/types.py` (`Role`, `SiteRolesConfig`, `SCOPE_*`),
  `registry.py`, `loader.py` (`get_role_config(site.name)`): the config is **per site**. A site can
  add custom roles and change what a standard role allows (`reference/about-custom-roles.md`). The
  "Role | Can do this" table can therefore describe standard roles only; the standard-roles wording in
  `about-educator-roles.md` ("Your site can also have custom roles ... See About custom roles")
  already deals with that, and each table should carry or link that caveat.
- `freedom_ls/learner_management/capabilities.py`: `can(user, capability, scope)` is "the single
  capability check every permission decision in the educator interface answers through": superuser,
  then site-level grant, then organisation-level grant, then cohort-level grant, reading
  `roles_granting(capability, site)` from `get_role_config`. Constants `VIEW_COURSE_QUESTIONS =
  "freedom_ls_content_engine.view_course_questions"` and `MODERATE_QUIZ_MARKS =
  "freedom_ls_form_engine.moderate_quiz_marks"`; `can_view_course_questions`,
  `can_moderate_quiz_marks` are organisation-only (a cohort grant never passes). A grant on
  organisation or cohort also needs an active `StaffMember` row (`_staff_organisations`), so
  "deactivated staff member" is one more way to lose access.
- `freedom_ls/learner_management/queries.py`: the capability string constants (`VIEW_COHORT`,
  `VIEW_LEARNER`, `CHANGE_LEARNER`, `ADD_COHORTMEMBERSHIP`, `BULK_MANAGE_LEARNERS`,
  `VIEW_ORGANISATION_STAFF`, `VIEW_CONVERSATION`, `ADD_STAFF_MEMBER`, ...) at lines 98-125, and
  `STAFF_ROLES` (7 keys, line 69-77, in the order the **Add a role** dialog lists them) and
  `ORGANISATION_ROLES` (5: org admin, staff viewer, staff and roles viewer, question bank viewer, mark
  moderator; the other two, `cohort_admin` and `cohort_viewer`, go on a cohort). `role_target(role)`.
  `cohorts_visible_to(user, org, capability=...)`, `can_on_any`.
- `freedom_ls/learner_management/role_assignment.py`: checked grant path. `ASSIGN =
  "freedom_ls_role_based_permissions.assign_{role}"`. `assign_role` / `deactivate_role` call
  `_refuse_unless` (a grantor can't act on themselves on org/cohort targets unless the
  capability allows; can't grant to an inactive user; needs the `assign_<role>` capability). The
  `grantable_roles(grantor, organisation)` function returns the roles and cohorts a grantor may hand
  out, in `STAFF_ROLES` order: it is the source of what the **Add a role** dialog lists. Also
  `add_staff_member` (needs `ADD_STAFF_MEMBER` = `add_staffmember`; only site admin and org admin
  hold it), `set_staff_member_active`, `is_last_organisation_admin` (cannot remove the last org
  admin: Refusal reason `LAST_ORGANISATION_ADMIN`; site admins and superusers bypass), `_target_suits_role`
  (`site_admin` is a Site role, not in `STAFF_ROLES`, so the educator **Staff** page never offers
  **Site admin**).
- Educator views and how each checks permission: panels are classes with a `capability` (action,
  data-table, bulk action) or `view_capability` (section config), e.g. `panels/audit_log/config.py:35`
  `view_capability = "freedom_ls_audit_log.view_auditlogentry"`; `panels/staff/config.py:45`
  `view_capability = VIEW_ORGANISATION_STAFF`; `panels/cohort/actions.py:194` `change_cohort`,
  `:310` `ADD_COHORT_REGISTRATION`, `:366` `ADD_COHORTMEMBERSHIP`; `panels/learner/actions.py`
  (`change_learner`, `add_learnercourseregistration`, `ADD_LEARNER`, `delete_cohortmembership`);
  `panels/cohort/report_panels.py:96,126` and `report_download.py:42` `DOWNLOAD_COHORT_REPORT`;
  `panels/common/course_page.py` (`CoursePageAction.get_capability`, asked via `can_on_any`
  because `can()` has no course scope); `panels/common/bulk_actions.py:45`; `panels/common/request.py`
  (`OrganisationSectionConfig.is_visible`: a section with no `view_capability` shows to anyone who
  holds `view_cohort` on any cohort in the organisation, i.e. "works with cohorts");
  `panels/common/question_detail.py` (`can_view_course_questions`, the hidden-detail sentence);
  `panels/learner/mark_moderation_action.py`; `panels/course/content_preview.py` (`capability = None`
  quiz preview, gated by question detail). `panels/dashboard/panels.py:312` `is_organisation_admin=can(...)`.
- A machine-readable truth for "which role has which capability" exists as a test:
  `freedom_ls/educator_interface/tests/invariants/test_permission_matrix.py` (a matrix over `ROLES`,
  scopes `OWN/OTHER_COHORT/OTHER_ORGANISATION/OTHER_SITE`, with every capability constant). It is
  the closest existing artefact to a "role x capability" table and is checkable against
  `BASE_ROLES`.
- Derivation recipe for a page's table: (1) find the panel's `capability` / `view_capability` for
  each action the page uses, from the `source_files` of the page; (2) read `roles_granting(capability)`
  from `BASE_ROLES` (roles whose `permissions` contain it); (3) read scope: `assignment_scope`
  plus whether the check is organisation-only (`_can_on_organisation`) or any cohort the role holds
  (`can`), giving the partial-access notes ("only on cohorts they hold"). Site admin and superuser
  always pass. Note it is a derivation over `permissions` sets, not a stored table, so the plugin's
  generic instruction is "read the project's permission source" (a new config key / guide), and the
  FLS guide must say it is `roles.py` + the panel's `capability`.

### Standard-role to capability facts the tables and the new staff-role page rely on

| Role | Scope | Can give (assign_*) | Notes |
| --- | --- | --- | --- |
| Site admin | Whole site (SiteRoleAssignment) | all 7 staff roles + `assign_site_admin` | has `add_staffmember`, `change_staffmember`, `change_user`; not offered on **Staff** page |
| Organisation admin | One organisation | org admin, cohort admin, cohort viewer, staff viewer, staff and roles viewer, question bank viewer, mark moderator | no `assign_site_admin`. Has `view_conversation`. Lacks `view_course_questions` and `moderate_quiz_marks` |
| Cohort admin | One cohort | cohort admin, cohort viewer | `view_auditlogentry` (History tab) |
| Cohort viewer | One cohort | none | `download_cohort_report` |
| Organisation staff viewer | Organisation | none | `view_organisation_staff` only |
| Organisation staff and roles viewer | Organisation | none | + `view_organisation_staff_roles` |
| Question bank viewer | Organisation | none | `view_course_questions` only; opens nothing on its own |
| Mark moderator | Organisation | none | `moderate_quiz_marks`, `view_course_questions`, `view_cohort`, `view_learner` |

This matches the existing `about-educator-roles.md` text ("Cohort admin ... give the two cohort
roles to others"; QBV given by Organisation admin and Site admin, not Cohort admin; Mark moderator
the same). The new general page's "who can give it" column can be built from the `assign_*`
entries above.

## 5. `reference/about-educator-roles.md` and how it overlaps the new staff-role page

`docs/user_manual/reference/about-educator-roles.md` (concept page, audience `educator` and
`admin`, `source_files` incl. `roles.py`, `capabilities.py`, `role_assignment.py`) already holds:
how roles work (scope: cohort / organisation / site), a table "Roles that work with learners"
(Cohort viewer, Cohort admin, Organisation admin, Mark moderator, Site admin: Covers + What the person
can do), a table "Roles that do not work with learners" (Organisation staff viewer, Staff and roles
viewer, Question bank viewer), a "Who can see quiz questions" section (QBV, with its own 5-row
table including **Who can give it**), a "Who can change marks" section (Mark moderator, who gives
it), a messaging-by-role table, and a link list. So the content "every organisation role and who
can give it" is already about half in the concept page, scattered per role, with "Who can give it"
only for QBV and Mark moderator and prose for cohort roles.

Overlap and conflict risks with the new task page "How to give a staff role":
- Concept pages have no steps (page_standard line 162) and task pages hold the steps and choices
  ("Explaining a choice": per option, what it allows, for whom, when to pick it, and "a long
  explanation gets a concept page"). The new task page's role table is exactly a "choice" (the
  **Add a role** dialog lists every role you can give), so the rule says the option explanations go
  in the task page above the steps, unless the explanation is long enough to be a concept page.
  Both pages would then list the same 8 roles: DRY violation unless the split is clear. Suggested
  split (for the spec): the concept page keeps *what each role means and covers* (the role
  descriptions); the task page keeps *who can give which role* and a one-line "what you get" per
  role linking the concept page. Or the reverse; the spec must pick one, because the idea itself
  says "instead of having different files explaining them one at a time".
- `about-educator-roles.md` "Who can see quiz questions" and "Who can change marks" sections give
  the QBV and Mark moderator detail that the new page/`give-access-to-quiz-questions.md` also carry
  (the latter's "What the Question bank viewer role allows" table repeats "Who can give it", "Covers
  the whole organisation", "Logs every view", and the cohort report PDF sentence appears in both).
  After the change, `give-access-to-quiz-questions.md` "shrinks to what Question bank viewer does"
  (answer 3); it should be a pure description of the role, and its steps 7-11 (Staff -> **Add role**
  -> dialog -> confirm) move to the new page. Its flow `question-bank-access` then has page 1
  "give" (the new general page can be the Part-1 page, or the QBV page stays Part 1 with only a
  link). `view-quiz-questions.md` is Part 2 of 2; both pages' `part: N of M` needs reworking.
- `about-custom-roles.md` links `about-educator-roles.md` and says "It is not offered on the staff
  pages. ... only the standard roles are listed." The new staff-role page should link it for custom
  roles, not repeat.
- Pages linking `about-educator-roles.md` ("Related pages"): `give-access-to-quiz-questions.md`,
  `moderate-a-quiz-mark.md`, `read-a-learners-conversations.md`, `review-a-disturbed-quiz-attempt.md`,
  `choose-who-learners-can-message.md`, `view-quiz-questions.md`, `message-a-learner.md`,
  `review-a-quiz-attempt.md`. These carry per-page role prose ("Who this is for") that the new roles
  table replaces; the link stays for concept detail.
- Flow-map named: `about-educator-roles.md` appears under `Concepts` of `configure-messaging`,
  `question-bank-access`, `moderate-a-quiz-mark` ("Users and roles" topic). Index lines: `index.md`
  "Users and roles" topic, `reference/index.md`, `educator/index.md` and `admin/index.md` Reference
  sections. Adding the new task page needs index entries in `educator/index.md` and `index.md`
  (Topic `Users and roles`), `check_manual.py` will print each missing one.
- Audience question: who is the reader of "How to give a staff role"? The pages today put it under
  `educator` (Staff page is in the educator interface, org admins and site admins). The `Add a
  role` dialog only lists roles the grantor may give, so the page is "a general page naming every
  role and who can give it" for any educator.

## 6. fls-dev plugin hooks into user-docs

- `.claude/sdd/config.md:56` (documentation hooks list): `- User manual: user-docs:update_user_manual`,
  which `/sdd:document` runs per branch; line 109 `User manual pages:
  claude_plugins/user-docs/resources/page_standard.md` in the guidance list (so page_standard is
  what `/sdd:implement` and docs-writing agents read; new standard rules reach them with no other
  wiring). Line 108: `Educator interface pages: claude_plugins/fls-dev/skills/educator-interface/SKILL.md`.
- `claude_plugins/fls-dev/resources/init_steps.md` lines 49-53 (documentation hook entry is checked),
  87-119 (fills each user-docs config key; the table row for `Page sources guide` =
  `<plugin>/resources/user_manual_page_sources.md`, `Vocabulary` = domain-glossary skill, `Flow map` =
  `.claude/user-docs/flows.md`, the five upstream keys only in a concrete project). A new key must
  be added here too.
- `claude_plugins/fls-dev/resources/user_manual_page_sources.md`: the FLS-specific guide for
  finding the files that render a URL path (5 steps; step 5 covers concrete-project overrides:
  template shadow, URL route, subclassed view or panel, swapped backend). This is where a
  "who can use this screen" step for roles would go (point at `role_based_permissions/roles.py`,
  `learner_management/capabilities.py`, the panel's `capability`/`view_capability`, and
  `role_assignment.grantable_roles`).
- `claude_plugins/fls-dev/resources/user_manual_bug_classification.md`: row 9 "not a bug: the page
  documents what the project shows" for customised screens; unaffected.
- `claude_plugins/fls-dev/commands/concrete/update_fls.md` Step 6 ("Point at the user manual", line
  68-71): ends the report with "run `/user-docs:update_user_manual`" when `.claude/user-docs/config.md`
  exists. `claude_plugins/fls-dev/commands/update_concrete_projects.md:265` reads
  `user_manual_bug_classification.md`. `claude_plugins/fls-dev/README.md:88-89` names both resources.
- `claude_plugins/fls-dev/commands/sales_feature_doc.md:24` says clicks, tabs and step sequences
  belong to a user manual, so unaffected.
- `claude_plugins/fls-dev/skills/educator-interface/SKILL.md` "Staff roles" section (line 108-116)
  documents the Staff table layout the roles pages and give-a-role steps rely on; `docs/product/README.md`
  and `docs/product/educator-interface.md` / `security-and-data-handling.md` appear in page
  `source_files` as role prose sources.
- `/sdd:document` also has the `claude_plugins/fls-dev:update_product_docs` hook: a separate writer
  of `docs/product/`, not touched.

## 7. Other consumers of the manual structure

- Concrete projects (downstream) use `Upstream flow map` = `submodules/Freedom-LS/.claude/user-docs/flows.md`
  and `Upstream manual` = `submodules/Freedom-LS/docs/user_manual` (set by fls-dev init for
  a concrete project, `init_steps.md:119`). They layer on the FLS flow map by flow id (override /
  replace / omit; `resources/flow_map.md` "Layering"), and an inherited page starts from the upstream
  page of the same `<audience folder>/<page-slug>` (`document_flow.md` Step 5, "An inherited flow").
  This matters for the new shapes:
  - Renaming or moving an upstream page slug breaks downstream pages that started from it: the new
    shared pages and the shrunken `give-access-to-quiz-questions.md` add pages that downstream
    flow maps do not name. Downstream gets new flows by the Step 6 "Find new screens" rule in
    `update_user_manual` ("each flow in the effective flow map that has no page in this manual yet"),
    so new FLS shared flows arrive by inheritance with no work, provided they are flows in
    `flows.md`.
  - A shared-page step in an inherited task page links a shared page that must also exist
    downstream. Downstream "Link only within this manual ... A project manual built on an upstream
    manual stands alone" means the shared page must be a flow so downstream builds its own copy,
    not a link into `Upstream manual`. A shared page not in the flow map would break downstream.
  - A concrete project that changes the user menu or the educator navigation (customised screens)
    can override the shared flow once (`## <upstream flow-id>` override form), and every dependent
    page keeps its linked step. This is the strongest argument for putting shared pages in the flow map.
  - `fls-dev` `update_concrete_projects.md` and `concrete/update_fls.md` run the refresh on
    upstream pointer moves (`update_user_manual` Step 1.2 expands the upstream pointer into changed
    files).
- Nothing else reads the manual's folder structure: the tests (`tests/test_user_docs_*.py`, 8 files),
  `.gitignore`, `claude.sh`, `.claude/settings.json` (Playwright permission), and
  `docs/product/README.md` (a pointer). No application code reads `docs/user_manual/`.
- Other pages pinned to the old first-step rule: every task page's first step; `Part N of M` pages
  (see `give-access-to-quiz-questions.md` "Part 1 of 2" and `view-quiz-questions.md` "Part 2 of 2").

## 8. Conflicts and risks

1. **The first-step rule is the root conflict.** `page_standard.md` item 6 and `document_flow.md`
   Step 3 both require the full navigation as step 1; the new rule reverses it. Changing only the
   standard leaves `document_flow` re-capturing the navigation, so the command and the standard
   must change together, and `render_manual` ("Text changes only where the screen did") will not
   rewrite pages whose screens did not change, so the whole-manual re-run needs a distinct mode or must
   run `document_flow` without `render` per flow.
2. **Shared page is a new page kind with no home.** Not a concept page (concept pages have no steps
   and live in `reference/`), not a flow task page (no `flow`, no `part`). The check script, the
   front matter table, the file-location rules, index rules and the flow map all assume two kinds.
   Decide: a flow-map flow with its own page in an audience folder (recommended for downstream
   layering and render/refresh), with a new front-matter marker if needed.
3. **Audience-link rule vs reuse**: "A page for one audience links another audience's page only
   for what that other audience does" limits a shared page to one audience; the 8 learner pages
   and 7 educator pages share within audience, which fits, but a "view course content" page used
   by educator and author-facing pages (author pages are settings pages with no steps, so no
   issue today) would need a rule.
4. **Image numbering**: `images/<folder>-<slug>-NN.png` with NN = step number. Removing steps 1-3
   from ~18 pages orphans ~50 images (check_manual prints `no page links this image`) and
   forces renumbering of every remaining image on those pages (or a gap rule). The refresh rule says "delete an image the page no
   longer links". Budget for a rename pass (the `collect_images.sh` script handles collecting by step stem).
5. **Shared pages need browser runs too**: each is a flow needing a persona, `Seed` and a start
   path. Seeds are `qa_create_*` commands in `freedom_ls/*/management/commands/`; navigation flows can
   use seed `none` with an existing persona (e.g. `demodev@email.com`).
6. **Refresh dependencies are implicit**: `update_user_manual` Step 1.3 matches on `source_files`
   only; Step 6 of `document_flow` matches on `url_paths`. A dependent page that only links a shared
   page has neither. Without a dependency record (`Uses` in the flow map or a front-matter key), a
   change to the shared page cannot find its dependents. Backlink grep also works (no schema change)
   but is invisible to the owner.
7. **Roles table drift**: the table must be derived from `BASE_ROLES.permissions` and the panel's
   `capability`; both are code, per site, and can change (`FUTURE:` comments in `roles.py` list planned
   permissions). Custom roles per site cannot appear in a manual shipped with FLS; every table needs
   the caveat or link to `about-custom-roles.md`. The page's `source_files` must list `roles.py` and the
   panel files so `update_user_manual` finds the page when a role changes (the check script cannot
   verify table correctness; consider a test that compares a table to `BASE_ROLES`).
   Educator pages differ by scope: partial access (`can` any-cohort vs organisation-only). Pages
   whose function is gated on a non-capability condition (e.g. `spot-retired-content`: "You see
   retired content in every cohort ... you can see") get a table with a note rather than a role
   column per capability; `OrganisationSectionConfig.is_visible` uses "works with cohorts" (holds
   `view_cohort` anywhere in the org).
8. **Two overlapping role pages** (section 5): a duplicated role table in `about-educator-roles.md`
   and the new page violates the DRY rule the spec introduces. The staff-role page should own
   "who can give which role and how"; the concept page should own "what each role covers" and link
   across, and the per-page roles tables should link both rather than restate.
9. **Existing tests pin plugin wording** (listed in 3.1, 3.2, 3.4): `tests/test_user_docs_commands.py`,
   `test_user_docs_check_manual.py`, `test_user_docs_fls_wiring.py`, `test_user_docs_init.py`,
   `test_user_docs_portability.py`. `test_user_docs_portability.py` likely forbids FLS-specific
   names (e.g. `roles.py`, `freedom_ls`) in the generic plugin: the roles-table derivation
   instruction must stay generic and be pointed at an FLS file through config (confirm by reading
   that test before writing the spec).
10. **`give-access-to-quiz-questions.md` flow coupling**: it is Part 1 of 2 of `question-bank-access`
    with persona `nina` (non-holder). Its "Check what you can see now" section (steps 1-6) is a
    demonstration of the missing permission, not just navigation; the idea says it becomes a
    shared page "view course content" that says "if you don't have access to quizzes you'll see a
    **Needs permission** button". `view-quiz-questions.md` steps 3-5 repeat the same Courses ->
    course -> Content path, so both can link one shared page. The screenshots of the greyed-out
    button belong to the shared page (caption "As Educator without Question bank viewer").
11. **Author pages are settings pages** (no steps, `url_paths: []`): the "first step" and roles-table
    rules do not apply to them, and the "where you are" explanation rule applies to what the page
    describes. The roles table is for educator pages only (answer 4: "read from the permission source
    for that page"), but the admin pages (Admin Panel, Django admin permission model: superuser /
    staff flags, not `BASE_ROLES`) have a different permission source and no table is asked for.
12. **Seven educator pages already say who the page is for in different prose** ("Educator with the
    **Mark moderator** role", "Educator. You can review the attempts of any learner you can see");
    the roles table must replace this prose, not sit beside it (DRY), and `Who this is for` item 3 of the
    standard needs its wording updated so it stops requiring the role named in prose.

status: ok
