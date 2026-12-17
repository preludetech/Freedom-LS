# Known complaints: per-request permission caches, query-count tests, slow admin pages

Scope: what developers and users complain about, and which complaints apply to `can()` in `freedom_ls/learner_management/capabilities.py` and `OrganisationSectionConfig.has_capability` in `freedom_ls/educator_interface/panels/common/request.py`.

## What the code does today (relevant facts)

- `can()` is stateless. It hits the database on every call: site grants, then organisation grants (gated on an active `StaffMember`), then cohort grants / `CohortMembership`. It keeps nothing on the user object, so Django's `_perm_cache` problem does not exist here.
- `has_capability` already caches answers per `(capability, type(scope), scope.pk)` on the request object. It skips the cache for any method other than GET/HEAD, so a write re-asks. That is a request-scoped cache keyed on the request, not on the user.
- `_works_with_cohorts` caches a boolean on the request.
- `_current_site()` reads `_thread_locals.request`, so the codebase already has a thread-local in this path.
- `_active_role_assignments` calls `ContentType.objects.get_for_model`. That is cached per process, so the first call after a process start costs a query.

## 1. Per-request permission caches

| Complaint | Source | Applies here? |
|---|---|---|
| Permissions cached on the user object go stale after a grant or revoke. A permission granted after a check stays invisible on that instance until the user is re-fetched. | Django ticket #26514, #20834; the Django auth docs example | Only if the new cache is hung on the `User` instance. Hang it on the request, as `has_capability` does, and a fresh request is a fresh cache. |
| `refresh_from_db()` does not clear `_perm_cache`. You must re-fetch the user or `del user._perm_cache`. | #26514 | Same condition. A cache on the user would add a second hidden attribute that `refresh_from_db()` does not clear. Avoid it. |
| Stale answer after a grant or revoke in the same request. | Common form of the above | Applies to the proposal. The idea keeps "a write still re-asks", which matches `has_capability`. The gap is a GET that runs a grant or revoke as a side effect, or a POST handler that grants and then reads. Those need the cache dropped, or never populated, on a write. |
| Caches leak across requests or users: thread-locals, module globals, `lru_cache` on functions taking a user. | General Django lore | Applies if the new cache is keyed in `_thread_locals` or a module dict. `_thread_locals` is already used for the request. A cache stored there must be cleared when the request ends or when the user changes. Keying on the request object avoids that. |
| Async: thread-locals do not follow a coroutine, so an async view can read another request's state. | Django docs on `asgiref.Local` | Low risk today, since the panels are sync. Using `asgiref.local.Local` or a request attribute avoids it. |
| Tests reuse one `request.user` or user object across assertions, so a cached answer hides a changed grant. | #20834 discussion; Django's own tests re-fetch the user | Applies to tests of the new cache. A test that grants a role and re-asks must build a new request, or re-fetch, to see the change. A cache on the request with a per-test request is safe. |
| The cache key is too coarse and returns the wrong answer for a different scope or user. | General | The existing key includes capability, scope type and pk, but not the user. That is fine only while the cache lives on one request with one user. If the new site and organisation grant cache is keyed by user only, it must also key by site. Roles come from `roles_granting(capability, site)`, so a role set differs per capability. Cache grants by `(user, site)`, not by capability. |
| The cached answer differs from the uncached one. | General | The permission matrix test (`test_permission_matrix.py`) passing unchanged is the right guard. Add one test that runs each matrix cell with the cache warm and cold. |

## 2. Query-count tests

| Complaint | Source | Applies here? |
|---|---|---|
| Exact counts break on unrelated changes: a middleware, a new context processor, a new `select_related`. | General; widely reported | Applies. A budget as a ceiling (`assertNumQueries` for exact, `django_assert_max_num_queries` for a ceiling) is the common advice. The idea says "budgets", so prefer ceilings with a small margin and a comment on why the number is what it is. |
| Counts depend on cache state. `assertNumQueries` can differ depending on what is in the ContentType cache, so test order changes the result. | Django ticket #23746 | Applies directly. `_active_role_assignments` calls `ContentType.objects.get_for_model`. The first test in a process pays one extra query. Call `ContentType.objects.clear_cache()` in setup, or warm it before the measured block, and say which. The idea's measurements are "one warm GET". Tests should do the same on purpose. |
| Connection setup or a closed connection adds a query. | Django ticket #28203 | Minor. Make one warm-up request before measuring. |
| Session, auth and site lookups add queries on the first request: session load, user load, `Site` lookup. | General | Applies. Log in with `client.force_login` and do one throwaway GET, or measure the delta around the panel only. `get_cached_site` and `get_role_config` may also be cached per process. Check that they are warm. |
| Savepoints (`TestCase` transactions, `atomic` blocks) show as `SAVEPOINT` and `RELEASE SAVEPOINT` queries and inflate counts. | Django test docs | Applies if a view uses `atomic`. A read-only GET normally does not. If a count includes them, filter by `SELECT` or say so in the comment. |
| Failures are hard to read: "21 != 14" with the SQL dumped. | General | Applies. Use `CaptureQueriesContext` and, on failure, print the queries grouped by normalised SQL. `django_assert_max_num_queries` (pytest-django) lists the queries. The idea already found the repeats this way: 12 of 45 queries were one site-role check. A budget test that also asserts "no query text appears more than N times" says what regressed. |
| One total for a whole page hides which question got slower. | General | Add budgets for the repeated pieces, such as "site-grant existence check runs once per request", and keep the page total as a coarse ceiling. |
| A count fixed against dev data says nothing about a page that grows with rows. | General | The existing History export test (3 entries cost the same as 25) is the right pattern. Reuse it for the new pages. |
| Tests that need `--reuse-db` or xdist get different counts. | General | Low risk. |

What people recommend instead of exact counts: ceilings with headroom; assert "does not grow with N rows" rather than an absolute number; assert on the shape of the SQL for the hot repeated query; keep a budget table in one module so a bump is a visible one-line diff with a reason.

## 3. Slow admin pages for narrowly-scoped roles in LMSs

- Moodle: users with many role assignments get a slow `my/courses.php` (MDL-81304, MDL-78618). `get_user_access_sitewide()` has a query taking over six seconds (MDL-56890, MDL-18587). Calling `has_capability()` per user in a loop causes memory errors on large courses (MDL-82584). Adding capabilities one at a time clears and rebuilds the capability cache each time (MDL-76129). Moodle's answer is a per-request and per-user cache of the access data (`accesslib`, MDL-49398). The complaint is that the cache gets built from every assignment, not just the ones the page needs.
- Open edX and Canvas: I did not search these. I have no sourced complaint to report. Do not cite either as evidence.
- Pattern across the Moodle reports: cost tracks the number of grants, and users with narrow roles pay more than admins, because the check walks every level before it finds the one grant. That matches the idea's finding that a cohort admin pays 45 queries against an organisation admin's 14. The fix in Moodle was to load a user's grants once and answer from memory.

## Summary: which complaints bite

1. High: ContentType-cache and warm-up effects on query counts (the first test pays an extra query).
2. High: choosing where the cache lives. On the request: safe. On the user, a thread-local or a module global: stale, leaking and async problems.
3. High: a write must not read a cached answer. Keep the existing GET/HEAD rule for the new cache.
4. Medium: exact-count brittleness and unreadable failures. Use ceilings, group repeated SQL, and record why each number is what it is.
5. Medium: tests that reuse one user or request across a grant change.
6. Low: async, xdist.

## Sources

- Django #26514, `refresh_from_db()` and `_perm_cache`: https://code.djangoproject.com/ticket/26514
- Django #20834, user objects cache permissions: https://code.djangoproject.com/ticket/20834
- Django #23746, `assertNumQueries` depends on cache state: https://code.djangoproject.com/ticket/23746
- Django #28203, extra query from a closed connection: https://code.djangoproject.com/ticket/28203
- Moodle MDL-81304, slow `my/courses.php` with many role assignments: https://tracker-old.moodle.org/browse/MDL-81304
- Moodle MDL-78618: https://tracker-old.moodle.org/browse/MDL-78618
- Moodle MDL-82584, `has_capability()` per user: https://tracker-old.moodle.org/browse/MDL-82584
- Moodle MDL-76129, capability cache rebuilt per capability: https://tracker-old.moodle.org/browse/MDL-76129
- Moodle MDL-56890 and MDL-18587, `get_user_access_sitewide()`: https://tracker-old.moodle.org/browse/MDL-56890 , https://tracker-old.moodle.org/browse/MDL-18587
- Moodle MDL-49398, role definition caching: https://tracker-old.moodle.org/browse/MDL-49398

The search results gave only summaries of these pages. I did not open the pages, so the details above come from those summaries.

status: ok
