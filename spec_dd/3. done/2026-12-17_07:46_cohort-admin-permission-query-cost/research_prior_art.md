# Prior art: caching permission answers per request

Scope note: no shell was available to this worker, so `git log` was not run. Findings come from reading the code and `spec_dd/`. The web part is one search plus Django's own docs; treat it as pattern evidence.

## 1. Here: what earlier specs decided

### The capability model (`2026-10-01_22:00_educator-interface-5-permissions`)
- `can()` was built to resolve in a fixed order (superuser, site grant, organisation grant, cohort grant, then CohortMembership for a Learner). Each step is its own private queryset builder in `capabilities.py`, and `queries.py` (`cohorts_visible_to` etc.) reuses the same builders so "a list and a single-object check cannot disagree" (`idea.md` l.87, `1. spec.md` l.150). Any change to how site or organisation grants are read has to keep that single-source property. A cache on top of the builders must not fork the logic.
- The grant model is deliberate: a grant on a container covers everything inside, and nothing is copied onto children (`research_scoped_capability_models.md`). So a cached site/organisation answer is valid for every scope under that organisation. It does not need a per-cohort key.
- An organisation or cohort grant only counts with an active `StaffMember` row (`_staff_organisations`). A site grant is "ungated". A cached "no site grant" answer therefore does not depend on StaffMember, but an organisation answer does. A cache has to follow these gates.
- Role config is already cached process-wide: `get_role_config` uses `functools.cache`, cleared by `clear_caches()`. The permissions spec tests that "a changed role config, after `clear_caches()`, takes effect with no guardian re-sync" (`1. spec.md` l.228, `2. plan.md` l.308). That is the only existing cross-request cache. Grants themselves are not cached across requests.
- The original plan was `has_capability` returns `can(...)` plainly (`2. plan.md` l.267). Nothing in the plans or specs records adding the per-request cache.

### The per-request cache in `has_capability`
- `OrganisationSectionConfig.has_capability` (`educator_interface/panels/common/request.py` l.70-85) keeps `capability_answers` on the request, keyed `(capability, type(scope), scope.pk)`. Writes (anything but GET/HEAD) call `can()` directly.
- The only recorded reason is the in-code comment: a page asks the same question of the same scope once per action and tab, a read cannot change a grant, a write re-asks because it may have changed one. No spec, plan or todo names the decision. The `spec_dd/3. done` greps for `capability_answers` and "caches `can()` per request" find it only as description in `2026-12-16_05:20_user-manual-bugs-render-2026-12-09-manual-render-1-upstream` (`2. plan.md` l.44, `research_codebase.md` l.134: "a per-request cache over `can`"). It was already in place by then. The idea file's wording ("re-asks, as has_capability does today") matches the comment. I could not find the commit without `git log`. Run `git log -S capability_answers -- freedom_ls/educator_interface/panels/common/request.py` to attribute it.
- Sibling per-request memos use the same pattern: `works_with_cohorts` (`_works_with_cohorts` in the same file) and `may_see_staff_roles` (`panels/staff/filters.py` l.30-39). They are stored as request attributes and are explicitly deleted after a write: `panels/staff/actions.py` l.297 loops over `("works_with_cohorts", "may_see_staff_roles")` to drop them. This is the established convention in this repo: memoise on the request, invalidate by deleting attributes after a grant-changing write. Note that `capability_answers` is not in that list, because writes bypass it. Check that a role-changing action on a GET-then-render path (a write followed by re-rendering via GET-like code in the same request) does not read a stale `capability_answers`. Read actions.py l.280-310.
- Same-pattern precedent for "once per request, not across requests": `2026-10-24_08:10_educator-interface-10-reporting-dashboards` (capability checked once per request) and `2026-11-13_..._13-staff-roles` (`grantable_role_keys` once per request).

### Earlier call on this exact cost
- `2026-12-16_05:20_..._render-1-upstream/todo.md` l.22: "Decide whether a cohort admin's learner History may cost 44 fixed queries against an organisation admin's 13 ... then accept it or ask for the repeated permission lookups in `LearnerHistoryPanel` to be cut". It is ticked, and this spec's idea.md is the follow-up. Its test (`panels/audit_log/test_config.py`) only proves the count does not grow with rows. There is no absolute budget today.
- The same spec made the History scope a `cached_property` on the panel instance ("worked out once per panel", `1. spec.md` l.87), so per-instance memoisation is also accepted there.
- That spec reversed the 2026-11-13 call (cohort admin sees learner History, filtered). Do not undo it: it is why a cohort admin now reaches these pages at all.

### Decisions this work must not undo
1. Writes re-ask (no cache across a write). Keep the `request.method not in ("GET","HEAD")` bypass, or an equivalent that also covers any grant-changing path.
2. No cross-request caching of grants. Only role config is process-cached, and it has `clear_caches()`. A per-request cache for site/organisation grants must live on the request or in a request-scoped object, not on the user instance or module globals, or `ModelBackend`-style staleness follows.
3. `can()` semantics: superuser, inactive and anonymous short-circuits first; organisation and cohort grants gated on active `StaffMember`; site grants ungated; unsupported scope types raise `TypeError`. The permission matrix (`tests/invariants/test_permission_matrix.py`) must pass unchanged.
4. `queries.py` and `can()` share the builders. The faster-test-runs specs (`2026-11-22_09:22_faster-test-runs-3-permission-matrix-test`) built the matrix test around calling `can()` directly. A request-scoped cache has to be optional (no request means no cache), or the matrix test and non-request callers (`can_view_course_questions`, reports, API) break or share state.
5. `can()` already reaches the current request via `_thread_locals` / `get_cached_site(request)` in `_current_site()`. That is existing precedent that `capabilities.py` may read the current request, but note it only reads there, and thread-locals are a test-isolation hazard (see below).

## 2. Elsewhere: per-request and per-object permission caches

- **Django `ModelBackend`** caches permissions on the user instance (`_perm_cache`, `_user_perm_cache`, `_group_perm_cache`). Django's docs warn that changes after the first check are not seen on the same instance, and ticket #26514 reports that `refresh_from_db()` does not clear it. The standard fix is to re-fetch the user. Lesson: a cache on a long-lived object (the user) goes stale after a write in the same request, the exact reason FLS's writes re-ask. Prefer a cache on the request, not on `request.user`.
  - https://code.djangoproject.com/ticket/26514
  - https://docs.djangoproject.com/en/5.0/topics/auth/default/#permission-caching
  - https://groups.google.com/g/django-updates/c/_umpsb28iYc/m/nclXOkjFoyoJ (ticket #20834, user objects cache permission data)
- **Django's own tests** need to delete `_perm_cache` etc. between steps in `test_auth_backends.py`, a sign of test-isolation friction: https://sources.debian.org/src/python-django/3%3A4.2.29-1/tests/auth_tests/test_auth_backends.py
- Lessons I could not source with URLs in this pass, flagged as general knowledge and unverified here: a module-level or `lru_cache` cache keyed by user leaks between requests and between tests in a persistent process; keying by `user.pk` only (not role set) goes stale when roles change; tests that reuse a `RequestFactory` request or a cached `user` object see earlier answers. Mitigations used in practice: store on the request object, key by the full question, clear on write, and make the cache absent when there is no request.

## 3. Implications for the spec

- Safest design matches the repo convention: memoise the user's site and organisation grant answers on the request (as `capability_answers` and `works_with_cohorts` do), keep `can()` pure when no request memo is passed, keep the write bypass, and make post-write invalidation explicit (extend the `actions.py` l.297 deletion list if a new attribute is added).
- Query budgets should be absolute numbers on a cohort admin per page. The only existing proof is the "does not grow with rows" test.
- Open for the spec: how `can()` receives the memo (an optional parameter, or the request memo read via `_thread_locals`), and whether the existing `capability_answers` dict and the new grant memo should be one structure. The `git log` attribution above is not done.

status: ok
