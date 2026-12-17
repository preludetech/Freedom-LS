# Reference implementations: caching or batching role-grant lookups within a request

Note: written from knowledge of these projects' source. I did not re-fetch each file in this run, so check line-level details against the URLs before quoting them in the spec.

## What `can()` does today (for comparison)

- `can(user, capability, scope)` in `freedom_ls/learner_management/capabilities.py` runs a fresh `.exists()` per level: site grants, then organisation grants (gated on `StaffMember`), then cohort grants or `CohortMembership`.
- The only cache is `OrganisationSectionConfig.has_capability`. It keys `(capability, type(scope), scope.pk)` in a dict on the request, GET and HEAD only.
- That cache dedupes identical questions. It does nothing for different questions that re-read the same grant rows.

## 1. Django `ModelBackend`

- Source: https://github.com/django/django/blob/main/django/contrib/auth/backends.py
- Where the cache lives: attributes on the user object, `_perm_cache`, `_user_perm_cache` and `_group_perm_cache`. The user object lives for the request, so the cache does too.
- Key: none per permission. `_get_permissions` loads the whole permission set for the user, as a `set` of `"app_label.codename"` strings. It stores that once per user object, in `_user_perm_cache` and `_group_perm_cache`, with the union in `_perm_cache`. Every later `has_perm(perm)` is a set membership test.
- Invalidation: none by design. The docs say permissions are cached on the user object after the first check, and tell you to re-fetch the user (or `del user._perm_cache`) after changing them. Callers pay for a stale answer inside the request.
- Lesson: load the set of everything a user holds once, and answer each question from memory. It does not cache per question. It is a fixed number of queries per user, not per check.

## 2. django-guardian

- Source: https://github.com/django-guardian/django-guardian/blob/devel/guardian/core.py (`ObjectPermissionChecker`)
- Docs: https://django-guardian.readthedocs.io/en/stable/userguide/check.html
- Where the cache lives: an instance dict `_obj_perms_cache` on a checker object (built per user or group, `ObjectPermissionChecker(user)`). The caller holds the checker, so the lifetime is whatever scope the caller picks. In a view that is normally one request.
- Key: `(content type id, object pk)` via `get_local_cache_key(obj)`. The value is the list of permission codenames the holder has on that object.
- `prefetch_perms(objects)` batches. One query fetches the user and group object permissions for a whole iterable of objects and fills the cache for all of them. Later `has_perm(perm, obj)` calls read the cache. A checker that was not prefetched queries once per object on first use, then caches it.
- Invalidation: none automatic. A new checker means a fresh cache. Guardian's own docs say to create a new checker if permissions change.
- Lesson: key the cache by the object, hold it in an explicit object the caller creates, and offer a batch prefetch for lists. It does not model hierarchy, so containment is the caller's problem.

## 3. django-rules and django-rules-light

- django-rules: https://github.com/dfunckt/django-rules (`rules/predicates.py`, `Context`)
- django-rules-light: https://github.com/yourlabs/django-rules-light
- Mechanism in django-rules: a `Predicate` is called with `(user, obj)`. It can be marked `@predicate(cache_by=...)` or called with a per-evaluation `Context`. Within one `has_perm` evaluation, the result of a predicate is memoised on the `Context`, keyed by the predicate and its arguments. The `Context` is dropped after the call.
- Where the cache lives: the single evaluation, not the request. Repeated predicates inside one composed rule (`is_owner | is_editor`) run once.
- Invalidation: not needed, because the cache dies with the call. Across calls nothing is shared, so a request that asks ten permission questions repeats the predicate each time.
- django-rules-light: rules are registered in a registry and evaluated as plain callables with no result caching. Memoisation is left to the predicate's author.
- Lesson: memoise the shared sub-predicate (such as "has a site grant"), not only the final answer. It stops short of the request, which is the gap `can()` has.

## 4. Open edX

- `RequestCache`: https://github.com/openedx/edx-django-utils/blob/master/edx_django_utils/cache/utils.py (`RequestCache`, `TieredCache`, `DEFAULT_REQUEST_CACHE`)
- Docs: https://edx-django-utils.readthedocs.io/en/latest/caching/
- `CourseAccessRole`: https://github.com/openedx/edx-platform/blob/master/common/djangoapps/student/models/course_enrollment.py and https://github.com/openedx/edx-platform/blob/master/common/djangoapps/student/roles.py
- Where the cache lives: a thread-local dict, cleared at the start and end of each request by `RequestCacheMiddleware`. `RequestCache(namespace)` gives named buckets. `TieredCache` layers a request cache over Django's cache (Memcached or Redis).
- Key: free-form, set by the caller, usually a string or tuple such as a role name plus user id plus course key.
- Role lookups: `student/roles.py` has `RoleCache`, built per user. It loads all `CourseAccessRole` rows for the user in one query, then `has_role(role, course_key, org)` filters the loaded rows in Python. `CourseRole.has_user` creates `user._roles = RoleCache(user)` on first use, so it is a cache on the user object like Django's. Org-level roles (a row with a blank `course_id`) match every course in the org, so hierarchy is applied in Python over a preloaded list.
- Invalidation: `RoleCache` is per user object and so per request. `add_users` and `remove_users` clear `user._roles` when they change a grant. `RequestCache.clear_all_namespaces()` runs per request, and tests clear it explicitly.
- Lesson: one query for all of a user's role rows, then evaluate the hierarchy in Python. This is the closest match to a site, organisation and cohort chain. Writes that change a grant drop the cache.

## 5. Moodle

- `has_capability`: https://github.com/moodle/moodle/blob/main/lib/accesslib.php
- Docs: https://moodledev.io/docs/apis/subsystems/roles
- Where the cache lives: `$USER->access`, the "accessdata" structure, plus a request-static copy. Its parts are `ra` (role assignments, keyed by context path, such as `/1/3/17`) and `rdef` (role definitions, keyed by `roleid:contextid` with capability to permission). Rights are loaded lazily and by branch. `load_all_capabilities` loads at login, then `load_course_context` adds the rows for one course on first use.
- Key: the context path, the ancestors of the scope, which are cached in the context record (`$context->path`). `has_capability` splits the path, collects roles from every ancestor's `ra` entry, then walks `rdef` to resolve the permission. One level can override another.
- Invalidation: `accesslib` marks the user dirty with `mark_user_dirty` or `reload_all_capabilities`. This is a per-user timestamp compared against the session, so a changed grant takes effect on the next request. Requests are also protected by `$ACCESSLIB_PRIVATE->dirtycontexts`. A change to role definitions bumps the shared cache version so all sessions reload.
- Lesson: a materialised path is the ancestor chain, so one preloaded structure covers every level and `has_capability` becomes pure in-memory work. The cost is a robust invalidation story (dirty flags), because the cache outlives the request.

## 6. Others

- Zulip: https://github.com/zulip/zulip/blob/main/zerver/lib/user_groups.py and `zerver/lib/streams.py`. Permissions are bulk-computed (`get_recursive_membership_groups`, `is_user_in_group`), with data fetched in one query per request for a whole list. Stream views use `bulk_get_*` helpers so a list of 100 streams costs a fixed number of queries. Per-user caching also lives in Django's cache (memcached) with explicit `cache_delete` on writes.
- Sentry: https://github.com/getsentry/sentry/blob/master/src/sentry/auth/access.py. `from_request` builds one `Access` object per request or user and organisation, which holds the loaded member row, team memberships and scopes (`has_scope`, `has_team_access`). Views ask the `Access` object many questions, and queries run once, when it is built. It is cached on the request (`request.access`). That fits "one object per request, holding the loaded grants".
- Canvas LMS: https://github.com/instructure/canvas-lms/blob/master/app/models/role_override.rb. `RoleOverride.permission_for` caches role overrides in a per-account hash, `permissions_for` batches several permissions at once, and Rails' `RequestCache` plus Redis back the memoisation. Invalidation is by a cache key that includes `account.updated_at`-style versioning (`Account.invalidate_cache`).

## Comparison

| Project | Cache holder | Scope of life | Key | Invalidation |
|---|---|---|---|---|
| Django ModelBackend | user object attrs | request | none (full set) | none, re-fetch user |
| guardian | `ObjectPermissionChecker` | caller's checker | (content type, pk) | new checker |
| django-rules | `Context` | one evaluation | predicate and args | dies with the call |
| Open edX `RoleCache` | `user._roles` | request | rows filtered in Python | dropped on grant write |
| Moodle accessdata | `$USER->access` | session | context path | dirty flag, version bump |
| Sentry `Access` | `request.access` | request | built for user and org | none, rebuilt per request |

## Which fits `can()` best

Open edX `RoleCache` and Sentry `Access`, which share a shape: preload the user's grants once, hold them in one object on the request or user, and test the hierarchy in Python.

- It matches the proposed direction exactly: one site-grant read and one organisation or cohort-grant read per request, then every `can()` is an in-memory test.
- A request-lifetime cache needs no invalidation machinery. Moodle's dirty flags, Zulip's `cache_delete` and Canvas's cache versioning exist only because those caches outlive a request.
- A write can drop the cached object (as Open edX's `add_users` does), or bypass it as `has_capability` does today. That keeps the permission matrix test unchanged.
- Django's `_perm_cache` shows the pattern is standard, but it stores the whole set of strings. Here the role keys come from `roles_granting(capability, site)`, so the cache should hold the user's grant rows (role key and scope), not per-capability answers. Different capabilities then share one load.
- Guardian's `prefetch_perms` is a later option if a list page ever asks `can()` per row. The idea notes no such growth today.
- One constraint from the code: the `StaffMember` gate (`_staff_organisations`) must go into the same preload, or the cached answer would ignore a deactivated staff row.

status: ok
