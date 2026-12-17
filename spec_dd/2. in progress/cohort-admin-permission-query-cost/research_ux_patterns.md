# UX patterns: cohort admin permission query cost

There is no intended UI change, so there is little to say. The one thing that matters is stale answers inside a single request.

## Do any answers change within one request?

Yes, on role-changing POSTs. The risk is real but already handled for the existing caches.

- `freedom_ls/educator_interface/panels/staff/actions.py` holds the role-changing actions: `AddRoleAction`, `ChangeRoleAction`, `RemoveStaffFromCohortAction`, `DeactivateRoleAction` and `ChangeCohortsAction`. They finish through `staff_member_changed_response` (about line 284).
- That function re-checks whether the actor can still see the section they posted from. This matters when an organisation admin removes their own Organisation admin role on Staff.
- If they cannot, it sends `HX-Redirect` to the first section they can still see, or to the educator root. Without that, they would stay on a page that now returns 404.
- It first clears two per-request caches by hand: `vars(request).pop("works_with_cohorts" / "may_see_staff_roles")`. The comment there reads "Visibility answers cached earlier in this request predate the change."
- `OrganisationSectionConfig.has_capability` (`panels/common/request.py`, line 70) only caches on GET and HEAD. A write calls `can()` directly. The idea's rule "a write still re-asks" matches this.

### What the user would see if a cached answer were stale

- Self-demotion: `is_visible` and `is_available` would still answer true. The redirect would not fire. The user would stay on Staff, with the dialog closed and Staff content they can no longer see. The next click would 404 or 403.
- Granting a role to oneself or to another person: a stale "can't" would hide the refreshed rows' actions until a reload.
- Other `HX-Trigger` responses (`learner/actions.py`, `organisation_settings/actions.py`) re-render fragments, not role-gated chrome. They are not role-changing, so the risk is small.

### Implication for the spec

- Any new per-request cache of site and organisation role grants must be read-only (GET and HEAD) as `capability_answers` is.
- Alternatively, it must be dropped alongside the two names popped in `staff_member_changed_response`.
- Add a test that a self-demoting POST still redirects. Check whether one exists in the staff action tests.
- `learner_import.py` re-checks permission mid-job (`PERMISSION_LOST_MESSAGE`). It runs outside the request, so a request-scoped cache cannot leak into it. Confirm the cache lives on the request object, not on the user object. A user object reused across requests or a long-lived job would otherwise serve stale grants.

## Perceived-performance expectations

Nothing project-specific applies. These are general benchmarks only, and I did no web search.

- The usual interaction guidance is about 100 ms for "instant" and about 1 s to keep the user's flow. Both are in the Nielsen response-time limits (https://www.nngroup.com/articles/response-times-3-important-limits/).
- A drop from about 55 queries to about 22 on a warm page saves a few tens of milliseconds at most. That is nowhere near a user-visible threshold. The value is headroom and consistency with organisation admins, not perceived speed. The spec should frame it that way, with query budgets as the guard.

status: ok
