# Best practices: cutting permission-check query cost per request

## What the code does today (read first)

- `can()` (`freedom_ls/learner_management/capabilities.py`) is uncached. For a cohort-only grant holder each call runs: `_site_grants(...).exists()` (1 query), `_granted_organisations(...).filter(pk=).exists()` (1), then a cohort check or `CohortMembership` check (1). `ContentType.objects.get_for_model` is already cached by Django's ContentType manager, so it costs nothing after the first call. `_site_of` / `organisation_of` may add queries for a Learner or Cohort scope. I did not check this.
- `OrganisationSectionConfig.has_capability` memoises `(capability, type(scope), scope.pk) -> bool` on the request object, for GET/HEAD only. Writes bypass it. This is the same pattern as Django's `_perm_cache`, applied one level up. It dedupes identical questions but not the repeated lower-level lookups that different questions share.
- The grant lookups inside `can()` depend on `(user, roles, site)`, and `roles` varies per capability. So the site-level answer is "does the user hold any of these roles on the site", which differs per capability.

## 1. Per-request memoisation

### Established approaches

| Approach | Example | Fits when |
|---|---|---|
| Attribute on the user object | `ModelBackend` sets `user_obj._perm_cache`, `_user_perm_cache` and `_group_perm_cache`. It loads the full set once, then answers from the set. | The check is `capability in set`. |
| Attribute on the request | The existing `capability_answers` and `works_with_cohorts`. | You hold the request. This is the most explicit and the least leaky. |
| contextvars / thread-local request | The repo already has `_thread_locals.request` in `site_aware_models` and `_current_site()`. | Deep helpers that have no request. It is implicit global state. |
| `functools.cache` / `lru_cache` | Not request-scoped. It needs a manual clear, and a stale entry leaks across requests and tests. | Pure functions of immutable inputs, such as the role config. Not grants. |

Django's own precedent (https://github.com/django/django/blob/main/django/contrib/auth/backends.py): the cache is a plain attribute on the user instance, populated lazily, with `hasattr` as the presence test. Nothing in Django invalidates it. It lives as long as the user instance, which in a request is `request.user`. Django's docs and tickets say outright that after you change permissions you must re-fetch the user (the docs on permission caching say so). See https://docs.djangoproject.com/en/stable/topics/auth/default/#permission-caching.

### Pitfalls

1. **Staleness after a write in the same request.** `_perm_cache` has this problem by design. The repo avoids it by skipping the memo for non-GET/HEAD. Keep that rule for any new memo. Better still, put the new memo behind the same switch, or give it an explicit `invalidate` that grant-writing code calls.
2. **Cache on the user object surviving in tests.** `request.user` is often a fixture-shared instance. A grant created after the first `can()` call is invisible to later calls on the same `user` instance. This is the classic `_perm_cache` test flake. Mitigations: key the memo to the request, not the user, or have tests re-fetch the user. A request-scoped dict dies with the request, so tests that build a new request are fine. Tests that reuse one `RequestFactory` request across a grant change would see stale data.
3. **Cross-request, thread and async leakage.** Request attributes are safe. Thread-locals are safe only if cleared at the end of each request. `_thread_locals.request` is set per request by middleware, so if the memo hangs off it, it goes when the request is replaced. Under ASGI with `sync_to_async`, thread-locals can be shared or lost between awaits. Use `contextvars.ContextVar` if the code ever goes async. A module-level `functools.cache` always leaks across requests.
4. **Key completeness.** Everything that affects the answer must be in the key: user pk, site, the role set or capability, and the `StaffMember.is_active` gate. If the memo stores "roles held" rather than "answers", the key does not need the capability. Applying the `StaffMember` gate must happen consistently, or the memo will disagree with `queries.py`'s queryset twins.
5. **Two sources of truth.** `capabilities.py` says the queryset twins in `queries.py` reuse the private builders so the two cannot disagree. Any memo must go through the same builders, or the permission matrix test (`test_permission_matrix.py`) should be the guard.

### Fit for the proposal

The proposal (memoise a user's site and organisation grants once per request) matches the standard pattern: load the grants once, then answer each question from memory. Because roles differ per capability, the memo should hold the user's active grants (role keys per level), not booleans. Then `can()` intersects with `roles_granting(capability, site)` in Python. That is the same shape as `_perm_cache` (a set, then membership tests).

## 2. Invalidation when the same request writes a grant

Options, from simplest to most elaborate:

1. **Bypass on unsafe methods** (the repo's current rule). It is simple and correct if every grant write comes from a non-GET request. A GET that writes a grant is a bug in itself.
2. **Explicit invalidate hook.** The grant-writing function (`role_assignment`) clears the memo on the request, or bumps a version. This needs the request to be reachable, which usually means passing it in or using the thread-local.
3. **Signals.** `post_save` / `post_delete` on `SiteRoleAssignment`, `ObjectRoleAssignment` and `StaffMember` clear the memo. This works with the thread-local request. It also catches writes made by background code in the same thread, but it is implicit and easy to forget when `bulk_create` or `update()` skips signals. Both skip signals, so this does not cover queryset-level writes.
4. **Per-instance version.** Store the memo with a counter. This is more machinery than this codebase needs.

Recommendation for this codebase: keep the method-based bypass, as it already works for `has_capability`. If the new memo lives where `can()` can see it without the request (via `_thread_locals`), then the bypass has to live in `can()` or the memo's accessor too, otherwise a POST that calls `can()` after a grant write would be stale. Whichever layer owns the memo should own the bypass. Also remember `StaffMember.is_active` flips, which switch grants off: they are writes the memo must also respect.

## 3. One query for all grants vs per-level existence checks

- **Per-level `exists()`** (today): each query is cheap and short-circuits, so an org admin pays 1-2 queries. Its cost is repeated per question. It is the right shape for a single question.
- **Load everything once** (`ModelBackend` style): one or two queries per request, then in-Python answers. Django chose this for permissions (one query for user perms, one for group perms, then set membership). The tradeoff is a larger result set. For one user's active role grants (tens of rows at most) it is negligible. It is the standard recommendation once you ask more than about 2-3 questions per request, and this page asks 7 or more.
- **Hybrid (best fit here):** two bulk loads per request, both for the user: (a) active `SiteRoleAssignment` roles on the site, (b) active `ObjectRoleAssignment` rows for Organisation and Cohort content types, joined with the active `StaffMember` organisations. Then:
  - Site level: `roles & site_roles`.
  - Organisation level: `organisation.pk` in the user's organisation grants for matching roles.
  - Cohort level: `cohort.pk` in the cohort grants. The Learner case still needs one `CohortMembership` query, but it can use a plain `pk__in` list from the memo rather than a subquery. It can itself be memoised per learner.
  Note `ObjectRoleAssignment.object_id` is a CharField (see `_grant_exists`). Compare as `str(pk)` in Python.
- Keep `exists()` for the non-memoised path (writes) so that path keeps its fresh-read behaviour and short-circuiting.
- Do not add `prefetch_related` or caching on `Cohort` / `Learner` rows for this. The cost is in grants, not rows.
- The cost is fixed per page (the idea file notes that), so it is not an N+1. This is a constant-factor reduction, not a scaling fix.

## 4. Query-count regression tests (pytest-django)

Source: https://pytest-django.readthedocs.io/en/latest/helpers.html

- `django_assert_num_queries(num, connection=None, info=None, using=None)` asserts an **exact** count. It yields the `CaptureQueriesContext`, so the captured SQL is available for debugging.
- `django_assert_max_num_queries(num, ...)` asserts a **ceiling**.

### Guidance

- **Exact vs ceiling.** Exact counts catch improvements as well as regressions, so someone must update them when queries drop. This forces a visible diff and keeps the budget tight. Ceilings are less brittle against unrelated changes (a new sidebar entry or a migration to ContentType caching) but leave slack that lets cost creep back. For a goal of "the cost cannot creep back", a ceiling set at the achieved count (or a few above it) is the usual compromise. Exact is best for a tiny, fully controlled test. Use exact for the scope that proves what you built (for example "two `can()` calls with different capabilities cost no more than one site query"), and ceilings for whole pages.
- **Warm vs cold.** Warm everything the page legitimately caches across requests before the measured request: ContentType cache (`ContentType.objects.get_for_model`), `get_role_config`, the Site cache (`get_cached_site`), and sessions. The idea file measured "one warm GET", so the tests should do one throw-away request first, then measure the second. A cold run adds one-time queries that make the count order-dependent. In pytest, `ContentType.objects.clear_cache()` and the Site cache clear are the usual cold resets. Do not rely on test order to warm them.
- **Fixed cost, not row count.** The existing `audit_log/test_config.py` pattern (3 vs 25 entries cost the same) is the right model: assert the equality of two runs' counts in addition to the absolute budget, so a regression into per-row queries is caught independently of the number chosen.
- **One budget per audience.** The idea asks for a cohort admin budget. Also assert the organisation admin count for the same page, so a fix for one role does not regress the other.
- **Failure output.** Use `info=` or the context's `captured_queries` to print the SQL. The budget should be a named constant in the test, with a comment on what it contains, so a failing diff is reviewable.
- **Test the memo directly too.** Add a unit test that asks the same user two different capabilities on the same request and asserts the grant tables are read once. Add a test that a grant written mid-request (POST path) is seen. Add a test that a grant added after the first `can()` on a reused user instance is seen on a new request. These cover the three pitfalls above.
- **Equivalence.** Keep `test_permission_matrix.py` unchanged and run it with the memo both enabled (GET) and bypassed (POST). The matrix is the proof that answers did not change.

## Recommendations summary

1. Memoise a user's grants (role keys per level, with the `StaffMember` gate applied), not booleans, so differing capabilities reuse it.
2. Scope the memo to the request (the request attribute pattern already in use). Do not use `functools.cache` or a module global.
3. Keep the "writes re-ask" rule, and put it in whichever layer owns the memo. Treat `StaffMember.is_active` and grant writes alike.
4. Keep the short-circuiting `exists()` path for writes and when no request is in scope.
5. Add page budgets as ceilings at the achieved count plus a same-count-regardless-of-rows check, measured warm. Add one exact-count unit test for the memo itself.

## Sources

- Django ModelBackend (`_perm_cache`): https://github.com/django/django/blob/main/django/contrib/auth/backends.py
- Django docs, permission caching: https://docs.djangoproject.com/en/stable/topics/auth/default/#permission-caching (cited from memory; not fetched)
- pytest-django helpers: https://pytest-django.readthedocs.io/en/latest/helpers.html

status: ok
