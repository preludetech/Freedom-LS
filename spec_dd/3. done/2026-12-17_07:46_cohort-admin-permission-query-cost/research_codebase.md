# Research: codebase (cohort-admin-permission-query-cost)

Paths are relative to the project root. Line numbers are from this worktree at start.

## 1. How `can()` works

`freedom_ls/learner_management/capabilities.py`, `can(user, capability, scope)` at line 175. Steps, in order:

1. `not user.is_authenticated or not user.is_active` returns False. No query. (L185)
2. `user.is_superuser` returns True. No query. (L188)
3. `site = _site_of(scope)` (L80). Accepts only `Site`, `Organisation`, `Cohort`, `Learner`; anything else raises `TypeError`. Calls `site_of(scope)` (`site_aware_models/models.py:161`), which is `obj.site` for a non-Site. That is an FK access, so a scope instance without `site` cached costs one query.
4. `roles = roles_granting(capability, site)` (L55). It reads `get_role_config(site.name)` (`role_based_permissions/loader.py:39`). That is `functools.cache`d per site name, so it costs no query. No roles means False.
5. **Site level**: `_site_grants(user, roles, site).exists()` (L103, L194). One query on `SiteRoleAssignment` (`role_based_permissions/models.py:47`): `user`, `site`, `role__in`, `is_active=True`. It is not gated on `StaffMember`.
6. `organisation = _organisation_of(scope)` (L91), via `organisations.utils.organisation_of` (L13). It is the scope itself for an Organisation, None for a Site, else `scope.organisation`. For a Cohort or Learner that is an FK access, one query if not cached. None means False.
7. **Organisation level**: `_granted_organisations(user, roles).filter(pk=organisation.pk).exists()` (L156, L199). One query: `Organisation` filtered by `Exists(ObjectRoleAssignment ...)` and `pk__in=StaffMember(user, is_active).values("organisation_id")`. Both are subqueries, so it is one SQL statement.
   - `_active_role_assignments` (L112) uses `ContentType.objects.get_for_model(model)`. That is Django's process-level ContentType cache, so it is free once warm.
   - `_grant_exists` (L126) joins `ObjectRoleAssignment.object_id` (a CharField) to `Cast(OuterRef("pk"), CharField)`.
8. **Cohort level**: `cohorts = _granted_cohorts(user, roles)` (L166), lazy.
   - `scope` is a Cohort: `cohorts.filter(pk=scope.pk).exists()`. One query: `Cohort` with `Exists(ObjectRoleAssignment)` and `organisation_id__in=StaffMember` subquery.
   - `scope` is a Learner: `CohortMembership.objects.filter(learner=scope, cohort__in=cohorts).exists()`. One query.
   - Any other scope (an Organisation reaching this point) returns False with no query.

Query cost per `can()` call, with the role config cached and no scope FK access:

| Scope | Cohort admin (no site or organisation grant) | Organisation admin |
|---|---|---|
| Organisation | 2 (site, organisation) | 2 (site, organisation hit), or fewer if the capability's roles are empty |
| Cohort | 3 | 2 |
| Learner | 3 | 2 |

An organisation admin who holds the capability stops at the second query. A cohort admin pays the site and organisation queries on every call and then the cohort query. A call whose capability no role grants returns False before any query (step 4).

Models hit: `SiteRoleAssignment`, `ObjectRoleAssignment` (indexes on `(user, is_active)` and `(content_type, object_id, role, is_active)`), `StaffMember` (the gate; deactivating it switches off organisation and cohort grants without touching the assignments), `CohortMembership`, plus the `Organisation` and `Cohort` tables as the base of the queries.

Related helpers:
- `_can_on_organisation` (L211), `can_view_course_questions` (L222) and `can_moderate_quiz_marks` (L227). All wrap `can(user, cap, organisation)`.
- `queries.py` re-uses `_site_grants`, `_granted_organisations`, `_granted_cohorts` and `roles_granting` for the queryset twins (the module docstring says they must stay in lockstep, so the two can never disagree):
  - `organisations_accessible_to` (L649)
  - `cohorts_visible_to` (L685): one `_site_grants` existence check, then one `_granted_organisations` existence check, then a lazy `pk__in=_granted_cohorts`. The same two wasted queries for a cohort admin.
  - `all_cohorts_visible_to` (L718)
  - `learners_visible_to` (around L1085), via `visible_learners_expression` (L1034)
  - `can_on_any` (L1105): `can()` plus `cohorts_visible_to(...).exists()`
  - `learners_permitted_for` (L1114)
- `_current_site()` (capabilities L63) reads the request from `_thread_locals`.
- A fix confined to `can()` does not reduce the site and organisation lookups made by `cohorts_visible_to` (used by `LearnerHistoryPanel.history_scope`, `LearnerRegistrationsPanel`, `grantable_roles`, `can_on_any`). The idea says "every `can()` call", so the spec must decide whether the queryset twins share the cache. They call `_site_grants` and `_granted_organisations` directly.

## 2. Callers of `can()` and helpers (non-test, `freedom_ls/`)

All have a request or user in scope. None is in a task, signal, management command or template tag.

Educator interface panels (a request is available; `ctx.request` or `request`):
- `educator_interface/panels/common/request.py:84, 77, 112`: `OrganisationSectionConfig.has_capability` (cached on GET) and `get_denied_context` (calls `can` directly, uncached).
- `educator_interface/panels/learner/data_table_panels.py:258-260, 275`: `LearnerHistoryPanel.has_permission` and `history_scope`. Both go through `config.has_capability` (cached).
- `educator_interface/panels/cohort/actions.py:358, 402`: `can()` directly, uncached.
- `educator_interface/panels/cohort/panels.py:248`: two direct `can()` calls.
- `educator_interface/panels/cohort/report_download.py:42`: direct call.
- `educator_interface/panels/common/course_page.py:69`: direct call.
- `educator_interface/panels/common/question_detail.py`: `can_view_course_questions`.
- `educator_interface/panels/course/content_preview.py:46`: imports `can_view_course_questions` (and possibly `can_moderate_quiz_marks`).
- `educator_interface/panels/dashboard/panels.py:318`: direct call.
- `educator_interface/panels/learner/actions.py:632, 712`: `can(ADD_COHORTMEMBERSHIP, ...)` in actions.
- `educator_interface/panels/learner/bulk_actions.py:151`: `can` per cohort in a loop.
- `educator_interface/panels/learner/import_views.py:124`: direct call.
- `educator_interface/panels/learner/mark_moderation_action.py:39` and `quiz_attempt.py:76`: use `can_view_course_questions` and `can_moderate_quiz_marks`.
- `educator_interface/panels/organisation_settings/config.py:43`: direct call.
- `educator_interface/panels/staff/actions.py:65, 377`, `staff/filters.py:38`: `can` plus its own per-request caches (`may_see_staff_roles`, `grantable_roles`, `role_reach`; see section 4).
- `educator_interface/panels/cohort/report_panels.py:39`: only `record_question_view`.
- `educator_interface/learner_import.py:121-127`: `check_import_gate(user, organisation, cohort)` is called with a user and no request. A caller may call it from a view or a test.
- `accounts/panels/personal_details/config.py:32`: a `has_capability` override that never calls `can()`.

Outside the educator interface:
- `reports/views.py:58, 77`: Django admin views (`generate_report_view`, `download_report_view`) call `can(request.user, "...download_cohort_report", cohort)`. They have a request and are not `OrganisationScopedRequest`. The generate view's `can()` runs on POST.
- `learner_management/role_assignment.py:74` (`_refuse_unless`), `:263` (`grantable_roles`), `:285` (`add_staff_member`): service functions that take `grantor` or `actor`, not a request. They are called from POST handlers in `panels/staff/actions.py` (L839, 1068-1069, 1108, 1272, 1387-1389, 1461, 1503). Other callers are unclear, possibly none.
- `learner_management/queries.py:1109, 1121, 1474, 1514`: `can_on_any`, `learners_permitted_for`, plus the staff-listing helpers at L1474 and L1514 (`can(actor, VIEW_ORGANISATION_STAFF, ...)` and `can(actor, ADD_STAFF_MEMBER, ...)`).
- `messaging_policy/{forms,models,policy}.py` import only `roles_granting`, which does no I/O beyond the cached config.
- `qa_helpers/management/commands/qa_create_audit_log_subjects_scenario.py:72` imports `record_question_view`. It does not call `can()`. Two QA commands (`qa_create_notification_scenarios.py:114-123`, `qa_create_organisation_scenarios.py:136-145`) fake a request on `_thread_locals` by hand.
- Templates and template tags: no `can` use found in `templatetags/` (grep). Permission decisions reach templates through context built by panels.
- Tasks, signals and notifications: none call `can()`. `learner_management/signals.py:36` only mentions it in a comment, about StaffMember rows.
- Django admin classes use `all_cohorts_visible_to` (queries), with no request-scoped cache.

Callers with no request in scope: the service functions in `role_assignment.py`, `queries.py` helpers, and `learner_import.check_import_gate`. Any per-request cache must not assume a request, so a fix needs a fallback of "no request, no cache".

`can()` itself takes no request. It can find the current request through `_thread_locals.request`, which `CurrentSiteMiddleware` (`site_aware_models/middleware.py:10-36`) sets for the length of every request and restores afterwards. `capabilities._current_site()` already does exactly this (L63-77).

## 3. `OrganisationSectionConfig.has_capability` today

`educator_interface/panels/common/request.py:70-85`:
- **Where the cache lives:** a `dict` attribute `capability_answers` on the request object, declared on `OrganisationScopedRequest` at L57 as `dict[tuple[str, type[Model], object], bool]` and created lazily by `getattr(scoped, "capability_answers", None)`.
- **Key:** `(capability, type(scope), scope.pk)`.
- **Value:** the bool from `can(request.user, capability, scope)`.
- **Invalidation:** none within a request, because the cache dies with the request object. "A write re-asks" means that for any `request.method not in ("GET", "HEAD")` the cache is skipped entirely: it neither reads nor writes `capability_answers` and calls `can()` fresh each time (L76-77). The comment says "a read cannot change a grant, so it answers once; a write re-asks, as it may have changed one". There is no explicit invalidation hook after a grant.
- **Granularity:** per-question (one `(capability, scope)` pair), not per-grant-level. Different capabilities each walk the grant levels again, which is the cost the idea targets.
- **Other request-attribute caches** in the same style: `works_with_cohorts` (L99-104, `_works_with_cohorts`, via `can_on_any`), `may_see_staff_roles` (`panels/staff/filters.py:30-39`), `grantable_roles` and `role_reach` (`panels/staff/actions.py:140-168`). `staff/actions.py:297` clears `works_with_cohorts` and `may_see_staff_roles` by name after a write (loop `for cached in ("works_with_cohorts", "may_see_staff_roles")`). Read the surrounding code before relying on that, as it is the only explicit invalidation I found.
- Test of this behaviour: not located. Worth a grep for `capability_answers` in tests (the grep found no other users).

## 4. Existing per-request caching patterns

- Request attributes with `getattr` or `setattr`, as above. The site is cached on the request too: `get_cached_site(request)` (`site_aware_models/models.py:37`, attr `_CACHED_SITE_ATTR`).
- `functools.cached_property` on a panel instance: `LearnerHistoryPanel.history_scope` (L269). Panel instances live for one request.
- `_thread_locals.request` set by `CurrentSiteMiddleware`. Used by `SiteAwareManager`, `get_cached_site`, `webhooks/events.py:20`, `accounts/models.py:32`, `site_aware_models/time_zones.py:27` and `factories.py:15`. This is the existing way for non-request code to find the request, and the likely hook for a `can()`-level cache. It is restored in `finally`, so it does not leak between requests. Tests use `site_context` (`freedom_ls/tests/site_context.py`) or `mock_site_context` (`conftest.py:312`).
- Process-level caches: `get_role_config` (`@cache`, `loader.py:52`), `ContentType` manager cache, `clear_caches()` in `loader.py:31` for tests.
- No contextvars use found for permissions. No per-request middleware exists for grants.

## 5. Existing query-budget tests

`django_assert_*`, `CaptureQueriesContext` or `num_queries` appear in 29 files under `educator_interface/` (133 hits). The ones nearest this work are in `educator_interface/tests/panels/audit_log/test_config.py`:
- Constants, L322-326: `BUDGET = 11` (organisation export, 3 entries vs 30, via `django_assert_max_num_queries(BUDGET)`), `HISTORY_BUDGET = 13` (learner History export, one entry, a superuser).
- `test_the_learner_history_export_target_is_the_stored_label` (L464): uses `staff_client` (a superuser, from `conftest.py:331`) with `django_assert_max_num_queries(HISTORY_BUDGET)`. A superuser skips every grant query, so it is not the cohort-admin number.
- `test_the_learner_history_export_costs_a_cohort_admin_the_same_queries_for_3_entries_as_for_25` (L496-525): the cohort-admin setup, and the only cohort-admin cost test.
  - The setup is `OrganisationFactory()`, a Cohort via `CohortFactory`, a learner via `LearnerFactory(organisation=...)` with a `CohortMembershipFactory`, `grantor = LearnerFactory(user__superuser=True).user`, `educator = LearnerFactory(user__staff=True, organisation=organisation).user`, then `assign_role(grantor, educator, "cohort_admin", cohort)` and `logged_in_client(educator)`.
  - It warms with one request, measures the 3-entry count with `CaptureQueriesContext(connection)` and asserts `django_assert_max_num_queries(small_count)` for 25 entries. It is a relative, row-independent check. It sets no absolute number, which is why the idea asks for explicit budgets.
- Fixtures: `mock_site_context`, `logged_in_client`, `staff_client` (`freedom_ls/conftest.py:312, 319, 331`) and the `DjangoAssertNumQueries` type from `pytest_django.fixtures`.
- Helpers in `educator_interface/tests/helpers.py`:
  - `_cohort_admin_on(organisation, *cohorts)` (L724): creates a cohort admin (a staff user in the organisation, `assign_role(superuser grantor, educator, "cohort_admin", cohort)` per cohort). Reuse it.
  - `_grant(user, role, target)` (L537).
  - `_interface_url` (L329), `_history_export_url(learner)` (L521), `_cohort_history_url(cohort)` (L1044), `_get_document`, `_export_audit_csv`.
- Factories: `CohortFactory`, `CohortMembershipFactory`, `LearnerFactory(user__staff=True, organisation=...)`, `OrganisationFactory`, `UserFactory`; all in `learner_management/factories.py`, `organisations/factories.py` and `accounts/factories.py`.
- To get an **organisation admin** for the comparison: `assign_role(grantor, educator, "organisation_admin", organisation)`. The audit-log test above has the pattern at L73-74.
- Other query-budget tests nearby: `educator_interface/tests/panels/learner/test_learner_course.py` (9 hits), `learner/test_quiz_attempt.py` (16), `cohort/test_report_panels.py` (7). Open these when setting the budgets, to follow the same style.
- Existing absolute budgets elsewhere use `django_assert_max_num_queries(N)` (for example `comms/tests/test_messaging_views.py:668`: "max 15 for small, then not more for large").

## 6. `test_permission_matrix.py`

`educator_interface/tests/invariants/test_permission_matrix.py`:
- `MATRIX` (L185 on) is a hand-written table: capability, then role, then the `(scope kind, relation)` pairs where `can()` is True. Scope kinds are site, organisation, cohort and learner. Relations are `own`, `other_cohort`, `other_organisation`, `other_site`.
- `_build_world` (called at L888) builds users, one per role, and scopes across site A (O1 with C1 granted and C2, learners L1 and L2; O2 with C3 and L3) and site B (O3, C4, L4). Grants are made through `assign_role` and `assign_object_role`.
- `test_can_matches_the_matrix` (L885, parametrized over `CAPABILITY_SCOPE_KINDS`): calls `_walk_matrix` (L860), which calls `can(world.users[role], capability, world.scopes[(kind, relation)])` for each cell **directly**, with no request. The docstring at L863-864 says "`can()` keeps no cache between calls, so one world answers every cell". **That sentence must stay true.** Its cells run in one test, with many users and one thread. A cache keyed per request would be inert here, because the test calls `can()` outside a request. Check whether `_thread_locals.request` is set during `mock_site_context` (`site_context` in `freedom_ls/tests/site_context.py`). If it sets a request, a cache keyed on that request would leak answers across users and scopes inside this test. The cache key must include the user, and the cache must not outlive a grant change in a test.
- `_walk_visibility` (L936): checks `can()` against the `cohorts_visible_to` / `learners_visible_to` querysets for every role and scope. This checks the lockstep invariant in section 1.
- Other users of `can()` in the file: L1240 and L1255-1259 (`test_cohort_admin_holds_add_cohortmembership_on_another_cohort_only_with_a_grant_there`). **This one calls `can()` -> False, then `assign_object_role(user, other_cohort, "cohort_admin")`, then `can()` -> True, with no request boundary in between.** A cache that is not scoped to a real request, or that does not invalidate on grant, would fail it. This is the main hazard for "passes unchanged".
- `walk_interface` (L1143, 1168), from `educator_interface/tests/interface_walk.py`, enumerates actions and their capabilities. `_moderate_mark_offered` (L1185-1205) builds a `RequestFactory().get("/x")` with `request.user` and `request.organisation`, then calls the action's `has_permission`. It runs under GET and goes through `has_capability` (the cache path), once per user per fresh request.
- Remaining checks (`_course_deactivation_offered` L1262 on, `check_import_gate` and others) use fresh requests per call, so a request-scoped cache is safe there.

## 7. URLs, views and panels

All educator pages route through one URL: `educator_interface/urls.py:60-62`, `re_path(r"^organisations/(?P<organisation_slug>[-\w]+)/(?P<path_string>.*)$", views.interface, name="interface")` (reverse name `educator_interface:interface`, app_name at L8). The panel framework resolves `path_string`. `tests/helpers.py:329` `_interface_url(slug, path_string)` builds it.

| Page | path_string | Panel |
|---|---|---|
| Learner History tab | `learners/<learner_pk>/__tabs/history` | `LearnerHistoryPanel` (`panels/learner/data_table_panels.py:243`), in `LearnerTabSet` (`panels/learner/instance_view.py:97-105`, key `"history"`), over `HistoryPanel` (`panels/audit_log/data_table_panels.py:24`) |
| Learner History export (CSV) | same URL plus `?history-export=csv` (the table key `history` and `-export`). The test helper `_history_export_url` (helpers.py:521) returns the plain tab URL and `_export_audit_csv` adds the query string. Confirm the exact query key in `_export_audit_csv`. | same panel: `get_export_queryset` (L57), `before_export` which writes an `audit_log.exported` entry via `_record_export` (a DB write inside a GET) |
| Learner Courses tab | `learners/<learner_pk>/__tabs/courses` | `LearnerCoursesStack` (`panels/learner/instance_view.py:60`), child `LearnerCoursesPanel` (`panels/learner/data_table_panels.py`; the stack's registrations are `LearnerRegistrationsPanel` at L153, which uses `cohorts_visible_to`) |
| Cohort History tab | `cohorts/<cohort_pk>/__tabs/history` | `CohortHistoryPanel` (`panels/cohort/data_table_panels.py:123`), `_cohort_history_url` (helpers.py:1044), in `CohortInstanceView` (`panels/cohort/instance_view.py:75`) |

Capability the History panels ask: `HistoryPanel.capability = "freedom_ls_audit_log.view_auditlogentry"` (`audit_log/data_table_panels.py:31`). `LearnerHistoryPanel.has_permission` asks it twice, on the learner's organisation, then the learner. Together with `history_scope` (organisation again, cached by key) and `cohorts_visible_to(...)`, that is the permission cost. The cohort History panel inherits `HistoryPanel`'s default permission through the panel framework.

The learner and cohort pages also ask, through the sidebar and tab visibility, many other capabilities, each via `has_capability` (e.g. `VIEW_COHORT`, `VIEW_ORGANISATION_STAFF`). The idea states 7 distinct questions on the learner History export.

The panel framework is the external `panel_framework` package (`django-panel-framework`; see `.claude/xpkg/config.md`). `SectionConfigBase.has_capability` is defined there. Any change to `has_capability` stays inside FLS (`OrganisationSectionConfig`), but a change to how the framework calls it would need the xpkg workflow.

## 8. Possible conflicts and hazards

1. **Grant changes mid-request, in non-GET handlers.** `panels/staff/actions.py` calls `assign_role`, `deactivate_role` and `set_staff_member_active` at L839, 1068-1069 (`assign_role` then `deactivate_role` to move a role between cohorts in one POST), 1108, 1272, 1387-1389, 1461 and 1503. Each calls `can()` inside `_refuse_unless` (`role_assignment.py:74`) or `add_staff_member` (L285), and may call it again later in the same request after the write. This is the "write re-asks" requirement. Because those paths call `can()` directly and not through `has_capability`, a cache inside `can()` itself (keyed off `_thread_locals.request`) would need the same GET/HEAD-only rule, or it would hand out stale answers within one POST. In particular `role_assignment.py:263` and `grantable_roles` loop `can()` over roles.
2. **GET handlers that write.** `LearnerHistoryPanel` export writes an `audit_log.exported` entry on GET (`_record_export`). That is not a grant, so it is safe, but "GET means read-only" is not strictly true. No GET handler grants roles in the code I read (QA scenario commands do, outside requests).
3. **Tests that rely on `can()` re-querying.** See section 6: `test_cohort_admin_holds_add_cohortmembership_on_another_cohort_only_with_a_grant_there` (grant between two `can()` calls). More generally, any test that runs `can()`, then changes a grant, then runs `can()` again inside `mock_site_context`/`site_context` could fail if `_thread_locals.request` is set there. Check `freedom_ls/tests/site_context.py` (not read). `grep` of `can(` in the tests was only done for the matrix file; the full set of tests calling `can()` directly (outside the matrix) was not enumerated. Do that with `Grep "\bcan\(" freedom_ls --glob "**/tests/**"`.
4. **`StaffMember` gate.** Organisation and cohort grants depend on `StaffMember.is_active`; site grants do not. A cached "organisation-level grants for this user" answer must include the StaffMember gate (the `pk__in=_staff_organisations` clause) so that deactivating a StaffMember mid-request (`set_staff_member_active`) is still re-asked on a write.
5. **Per-capability roles.** The site and organisation lookups are keyed on `roles` (a frozenset from `roles_granting(capability, site)`), which differs per capability. A "once per request" answer is therefore either "all the user's active site and organisation role keys" (one query, then filter in Python against `roles`) or "per `(site, roles)`". The first is the one that actually removes queries. It changes the unit from "exists" to "fetch all rows", which the spec should state explicitly. The organisation answer is a set of organisation ids the user holds a role on, with the role key.
6. **Queryset twins** (`cohorts_visible_to`, `organisations_accessible_to`, `all_cohorts_visible_to`, `learners_visible_to`) call `_site_grants` and `_granted_organisations` directly. If the cache only covers `can()`, `cohorts_visible_to` still pays its own site and organisation queries on the History tab (`history_scope`) and the Courses tab. The matrix's `_walk_visibility` test requires the two to agree.
7. **Anonymous or no-request callers** (service layer, `check_import_gate`, matrix test, QA commands): the cache must degrade to the current behaviour with no request on the thread local.
8. **Scope FK access.** `site_of(scope)` and `_organisation_of(scope)` hit `scope.site` and `scope.organisation`, so passing a scope without them cached adds queries that the grant cache would not remove. Check the History tabs' scopes (`learner.organisation` is `select_related` in some paths, not confirmed).
9. **Tab-level `@claude`/TODO comments** were not searched; none found in the files read.

## 9. Open items the spec must decide or check

- What lives under the "once per request" cache: the user's site-role keys and organisation-role grants (one or two queries) held on the request, read by `can()` (via `_thread_locals.request`) and, if wanted, by the queryset twins.
- How to decide "a write": the existing rule is `request.method not in ("GET", "HEAD")`, applied in `has_capability`. `can()` would need the same rule read from the thread-local request.
- Whether `OrganisationScopedRequest.capability_answers` stays as a second-level cache (a `(capability, scope)` memo above the grant cache), or the two merge.
- Confirm the query key for the CSV export (`_export_audit_csv`, helpers.py) and the exact `LearnerCoursesPanel` class; not read.
- Run the four pages as a cohort admin and an organisation admin in a test to get the baseline counts, and set budgets with a small margin (the existing style is `django_assert_max_num_queries`).

status: ok
