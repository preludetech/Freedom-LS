# Research: known complaints about organisation switchers and tenancy libraries

Topic: `known_complaints`. Question: what do users commonly complain about with this kind of work?

Method note: web search only. Several source pages returned metadata rather than full text. Items marked (unverified) are secondhand and need a check at the source before the spec relies on them.

## A. End-user complaints

### A1. Not knowing which organisation you are in
- SaaSUI names hiding the current workspace name, or leaving it off most screens, as an anti-pattern. Users then infer context from the data and sometimes infer wrong. Acting in the wrong workspace "makes a product feel dangerous". https://www.saasui.design/blog/saas-workspace-organization-switcher-ux-patterns
- SaaSFrame advises that the switcher make the current context clear and stop actions applying to the wrong workspace. https://www.saasframe.io/patterns/workspace-switcher
- Implication: the switcher's trigger must always show the current organisation name. This includes the single-organisation case. In that case the answers.md rule shows a plain label, or a dropdown if there is a create option.

### A2. Multiple tabs with different organisations
- WorkOS: with one session holding one active organisation, two tabs on different organisations means each navigation changes the shared state. The recommended safeguard is to re-check the organisation on each page load. https://workos.com/blog/multi-tenant-session-management
- Engage describes the two models. Strict isolation: all tabs share one workspace, which prevents mixed data. Tab-based isolation: each tab keeps its own workspace, which makes cross-organisation work easier. Slack, Cloudflare and Google Cloud are named as tab-based. https://engage.so/blog/how-to-move-from-strict-to-tab-based-workspace-isolation/
- Asana users complain that each switch opens a new tab, and with several tabs open they cannot tell which tab is which workspace. https://forum.asana.com/t/switching-between-workspaces-without-opening-a-new-tab/69263 and https://forum.asana.com/t/switching-between-companies-without-opening-new-windows/51055?page=5
- Jira users complained when multi-account use needed logout and login, after they had been able to keep accounts in different tabs. https://jira.atlassian.com/browse/JRACLOUD-67304
- Implication: the spec puts the organisation slug in the URL. That gives tab-based isolation for free, because the URL is the source of truth. The remembered last organisation should be only a fallback for the bare entry URL. It must never override the slug. Tab titles or the visible name help users tell tabs apart.

### A3. Losing your place on switch
- Not found as a well-documented complaint in this search (gap). The Asana threads imply users want to switch without losing the current context. A common design is to land on the same section in the new organisation when it exists, otherwise on the organisation home. This is design inference, not a sourced complaint.
- Implication: decide explicitly what a switch does. Options are the organisation home, or the same panel and page with the new slug. Object-specific URLs, such as a cohort id from the old organisation, will 404 or be forbidden in the new one.

### A4. Data from the wrong organisation
- Filament issue: after switching tenant in SPA mode, global search showed results from the previous tenant. The component was not reloaded and kept the initial tenant scope. https://polar.sh/filamentphp/filament/issues/14196 (mirror page, status unknown)
- WorkOS: the most common real failure is a missing tenant filter in a query. It recommends tests that create a resource as one organisation and try to read it as another. https://workos.com/blog/multi-tenant-session-management
- Filament docs warn that partial or incorrect tenancy can expose one tenant's data to another. https://filamentphp.com/docs/4.x/users/tenancy
- Implication: any HTMX fragment, search or cached widget that is loaded once and left on the page can go stale after a switch. A switch should do a full navigation, such as `HX-Redirect`, not swap one fragment. Add a cross-organisation access test.

### A5. Long organisation lists
- The SaaSFrame and SaaSUI pattern pages cover search and recents for switchers with many entries. Their detail was not retrieved. (unverified)
- Filament discussion: a v4.0 user reports the switcher does not show all of the tenants that `getTenants()` returns. https://github-users.yhajoa.workers.dev/filamentphp/filament/discussions/18015 (third-party mirror, check the original)
- Implication: the host's accessible-to(user) query could return hundreds of rows. Decide on a cap, a search box or a scroll area, and show a sensible order (recent first, then alphabetical).

### A6. The create option cluttering the menu
- No direct complaint found (gap). Pattern pages generally place "create/add workspace" as a separated, last item. This is not confirmed from a primary source.
- Implication: the create item must be hidden, not disabled, when the may-create check fails. That matches the idea ("only show to people who are allowed"). It should sit visually separated at the bottom. Also enforce the check server-side, because hiding is not security.

### A7. Switch friction and re-authentication
- WorkOS notes that a full re-authentication on each organisation switch adds friction for people who move between many organisations. https://workos.com/blog/multi-tenant-session-management
- Implication: the switch must be a plain navigation, not a login round-trip.

## B. Developer complaints about tenancy libraries

### B1. Filament tenancy
- Switcher dropdown missing tenants, and stale global search after a switch (see A4 and A5).
- Docs say `canAccessTenant()` runs on each request to verify the user belongs to the tenant in the URL. This is the hook model to copy. https://filamentphp.com/docs/4.x/users/tenancy
- Community advice says the switcher uses the `HasName` interface for display. Secondhand. https://laracasts.com/discuss/replies/968196 (unverified)
- Implication: the host model needs a minimal display contract, such as a name and a slug. Avoid forcing interfaces or base classes onto the host model.

### B2. Jetstream teams
- `currentTeam()` falls back to a hardcoded personal team when `current_team_id` is null. A Laracasts poster found this hard to override. https://laracasts.com/discuss/replies/898094
- Disabling personal teams needs workarounds. https://medium.com/devlan-io/disabling-personal-teams-in-laravel-8-and-jetstream-1fd083593e08 and https://github.com/laravel/jetstream/issues/117 (closed, contents unverified)
- `switchTeam` silently returns false for a non-member. https://kiwix.lema.org/stackoverflow.com_en_all_2023-11/questions/64589920/how-to-set-a-users-current-team-in-laravel-jetstream
- A `current_team_id` column on the user means one current organisation per user, which clashes with multiple tabs. The persisted "current" state is a per-user server-side value.
- Implication: avoid baked-in defaults such as "create a personal organisation". Make failures to switch explicit (403 or 404), not silent. Keep the remembered last organisation a soft preference.

### B3. django-organizations
- Customisation is by inheritance of abstract bases (`organizations.abstract`) or multi-table inheritance. It is not a clean swappable model setting. The cookbook says only one custom organisation model set per app. https://django-organizations.readthedocs.io/en/latest/custom_usage.html and https://django-organizations.readthedocs.io/en/latest/cookbook.html
- Release notes mention ownership validation bugs for custom models that inherit directly from `Organization`. https://pypi.org/project/django-organizations/
- Implication: this is the "inflexible model contract" complaint. The spec's approach (host supplies a model, an accessible-to(user) query and a may-create check) avoids it, because the framework does not own the model. It should not require the host model to inherit from anything.

### B4. django-tenants
- Not researched in depth (gap). The known pain is that schema-per-tenant forces a hard architecture on the whole project and is not optional. This is background knowledge, not a sourced finding. The contrast is that the switcher here is row-level and opt-in.

### B5. URL tenancy versus session tenancy
- Session tenancy: shared-tab problems (A2), and links cannot be shared. Auth0 users report "impossible to share link for tenant management". https://community.auth0.com/t/impossible-to-share-link-for-tenant-management/151294/2
- URL tenancy: needs every `reverse()` and link to carry the slug, and every view must verify membership on every request. This is the Filament approach.
- Implication: with the slug in the URL, the framework needs one place that resolves and verifies the organisation (middleware or a mixin), and a URL helper that adds the slug automatically. Otherwise hosts will forget it.

### B6. Hard to make optional
- Not found as a sourced complaint in this search (gap). It follows from the idea: "Not all uses of the panels framework will need it". Hosts that do not configure an organisation model must see no switcher, no slug in URLs and no extra queries.

## C. Summary of risks for the spec

1. Always show the current organisation's name.
2. The URL slug is authoritative. The remembered last organisation is only a fallback.
3. A switch is a full navigation. Define where the user lands. A same-section landing may 404 for object URLs.
4. Verify membership on every request, and test cross-organisation reads and writes.
5. The create option is hidden, not disabled, when not permitted, and re-checked server-side. It is visually separated.
6. Plan for long lists: ordering, a cap or search.
7. Minimal host contract (name and slug). No inheritance. No hardcoded defaults such as personal organisations.
8. Opt-in: no organisation model configured means no behaviour change.
9. Failure to switch to an inaccessible organisation is an explicit error, not a silent fallback.

## Sources
- https://www.saasui.design/blog/saas-workspace-organization-switcher-ux-patterns
- https://www.saasframe.io/patterns/workspace-switcher
- https://workos.com/blog/multi-tenant-session-management
- https://engage.so/blog/how-to-move-from-strict-to-tab-based-workspace-isolation/
- https://forum.asana.com/t/switching-between-workspaces-without-opening-a-new-tab/69263
- https://forum.asana.com/t/switching-between-companies-without-opening-new-windows/51055?page=5
- https://jira.atlassian.com/browse/JRACLOUD-67304
- https://community.auth0.com/t/impossible-to-share-link-for-tenant-management/151294/2
- https://polar.sh/filamentphp/filament/issues/14196
- https://github-users.yhajoa.workers.dev/filamentphp/filament/discussions/18015
- https://filamentphp.com/docs/4.x/users/tenancy
- https://laracasts.com/discuss/replies/968196
- https://laracasts.com/discuss/replies/898094
- https://medium.com/devlan-io/disabling-personal-teams-in-laravel-8-and-jetstream-1fd083593e08
- https://github.com/laravel/jetstream/issues/117
- https://django-organizations.readthedocs.io/en/latest/custom_usage.html
- https://django-organizations.readthedocs.io/en/latest/cookbook.html

status: ok
