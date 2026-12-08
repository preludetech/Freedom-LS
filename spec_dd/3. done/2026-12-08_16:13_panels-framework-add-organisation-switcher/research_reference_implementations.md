# Research: reference implementations of organisation scoping and switchers

Question: how do reference implementations solve host-defined organisation scoping, a switcher dropdown, and a permission-gated "create new" flow?

Scope note: this research did not read the FLS panel framework code. Mapping to the spec's answers (full scoping in the framework; host supplies model, accessible-to(user) query, may-create check; create opens the standard dialog with a host-supplied form; switch into the new organisation) is stated per finding.

## 1. Filament PHP multi-tenancy (closest analogue)

Source: https://filamentphp.com/docs/3.x/panels/tenancy

Host contract on the tenant (organisation) model and user model:
- User implements `HasTenants`: `getTenants(Panel)` returns the tenants the user may switch between (this is the "accessible-to(user)" query). `canAccessTenant(Model $tenant)` is the guard against guessed IDs or slugs in the URL.
- Optional `HasDefaultTenant::getDefaultTenant(Panel)` picks the landing tenant; otherwise the first of `getTenants()`.
- Tenant model optionally implements `HasName` (`getFilamentName()`), `HasCurrentTenantLabel`, `HasAvatar`, for display only.

Panel configuration (host opts in; no tenancy if absent):
- `->tenant(Team::class, ownershipRelationship:, slugAttribute:)` sets the model and the URL slug column. The tenant is in the URL (id or slug). `tenantRoutePrefix()` and `tenantDomain()` vary URL shape.
- `->tenantRegistration(RegisterTenant::class)`: a page class the host subclasses, overriding `form()` and `handleRegistration(array $data)` (the host builds and returns the model). Framework owns the page chrome and the redirect into the new tenant.
- `->tenantProfile(EditTenantProfile::class)`: same pattern for edit.
- `->tenantMenu(false)` hides the switcher. `->tenantMenuItems([...])` adds or overrides items, including the built-in `register`, `profile`, `billing` keys. `MenuItem` supports `visible()`/`hidden()` closures evaluated at render time, so the create item is shown only to permitted users. `postAction()` makes an item POST.
- `tenantMiddleware([...], isPersistent: true)` for tenant-aware routes.
- `Filament::getTenant()` returns the current tenant.
- Scoping: resources auto-scope via an ownership relationship (`$tenantOwnershipRelationshipName`, `$isScopedToTenant`, `Resource::scopeToTenant(false)` flips to opt-in). Not auto-scoped: relation managers, form option queries, filters (the host writes them, or adds global scopes in middleware). Lesson: auto-scoping is partial; the docs warn about leaks.

Create-new flow: a menu item links to a dedicated registration page (full page, not a dialog); the host supplies form fields and a handler that returns the model; framework then redirects into the new tenant. Visibility of the menu item is gated by the item's `visible()` closure; Filament's own docs lean on the registration page's `canView()`-style authorisation (not verified in this fetch).

Takeaways for the spec: (a) a user-model-level or panel-level pair of hooks (accessible list + can-access check) is the standard; (b) the slug attribute is a host-declared column name; (c) switcher menu is default-on when tenancy configured, with a one-line off switch; (d) the create item is a visibility-gated menu entry; (e) the create handler returns the object and the framework does the switch.

## 2. Laravel Jetstream teams

Source: https://jetstream.laravel.com/features/teams.html

- Switcher lives in the navigation bar; "create team" is in the user dropdown.
- Current team is stored per user (`$user->currentTeam`), i.e. server-side "remembered last organisation", not in the URL. Queries scope by `team_id` by convention (host code).
- Creation logic is an overridable action class, `App\Actions\Jetstream\CreateTeam`; extra form fields are passed to it. Equivalent of a host-supplied form plus handler.
- Authorisation via `TeamPolicy` and `hasTeamPermission`; gate the create option via policy. Every user gets a personal team (not relevant to FLS).
- Roles and permissions are registered in a service provider (`Jetstream::role`).

Takeaway: remembered-current is on the user record; create is a host-owned action class invoked by framework UI.

## 3. django-organizations

Sources: https://django-organizations.readthedocs.io/en/latest/cookbook.html (reference/models page did not render in fetch).

- Model contract is by abstract bases (`AbstractOrganization`, `AbstractOrganizationUser`, `AbstractOrganizationOwner`, `AbstractOrganizationInvitation`) or minimal `*Base` classes; hosts can also use multi-table inheritance for custom types (e.g. a "team" or "pharmacy"). One organisation set per app.
- Views are class-based and take `org_model` and `org_context_name`, as class attributes or in `as_view()` (a per-view model injection pattern).
- Scoping advice: FK from resources to organisation, and a `for_user` queryset method on managers or querysets; enforce in views through mixins.
- No built-in switcher UI documented in what was fetched. It resolves the organisation from URL (`organization_pk`/slug) per view, not a global current.

Takeaway: model injection by a class attribute or setting and a `for_user`-style queryset method on the host manager mirror the "accessible-to(user)" hook.

## 4. django-tenants

Source: https://django-tenants.readthedocs.io/en/latest/use.html

- Tenant model is host-defined by subclassing `TenantMixin` (and a domain model); `get_tenant_model()` resolves it (setting `TENANT_MODEL` exists in the project but was not on the fetched page).
- Current tenant is set by middleware from the request domain; exposed as `request.tenant`. Isolation is by PostgreSQL schema, which is far heavier than FLS needs.
- Creating a tenant is plain model save (auto-creates a schema); `tenant_context()` and `schema_context()` for programmatic switching. No switcher UI, no user-to-tenant membership concept (django-tenant-users adds it; not fetched).

Takeaway: `get_tenant_model()`-style resolution from a dotted setting is conventional; `request.<org>` attribute set by middleware is the common way to expose the current organisation. Schema isolation is out of scope.

## 5. Unfold admin

Source: https://unfoldadmin.com/docs/configuration/settings/

- `SITE_DROPDOWN` is a static settings list of dicts (`icon`, `title`, `link`) for a header site menu. It is not tenant-aware and no per-item permission key was shown in what was fetched. Other Unfold settings (sidebar items) accept a `permission` callable taking `request`, which is the precedent for a gating callable keyed on request.
- Takeaway: settings-based dropdown config exists, but it is static and does not solve scoping; a callable `permission(request)` is the community idiom.

## 6. Hosted switcher components (Clerk, WorkOS, Asgardeo)

Source (search result only, pages not read in detail): https://clerk.com/docs/react/reference/components/organization/organization-switcher , https://workos.com/blog/how-to-implement-an-organization-switcher-with-workos-and-react

- Clerk's `<OrganizationSwitcher />` lists the user's organisations, can include a personal account, and has a built-in "create organisation" entry (opens a modal form) that is shown or hidden by configuration/permissions. After creation the new organisation becomes active. Matches the spec's answers (dialog, switch into the new org).
- Not found: react-admin or Refine specific multi-tenant patterns; the search returned only vendor components. Not covered: GitHub/Vercel/Linear/Slack (no fetch done; their UX is well known to be a header dropdown with a "New organization/workspace" entry, not verified here), Wagtail site switching.

## Synthesis: API surface patterns across references

| Concern | Common pattern | Source |
|---|---|---|
| Opt-in | Tenancy off unless configured; one setting hides the menu | Filament |
| Model | Host-declared model by class or dotted path; slug column named by the host | Filament, django-tenants, django-organizations |
| Accessible list | A hook that takes the user and returns a queryset/list | Filament `getTenants`, org `for_user` |
| Access check | A separate can-access(user, org) guard, used for URL slug lookups (prevents guessed slugs) | Filament `canAccessTenant` |
| Current org | URL-borne (Filament, django-organizations) or user-stored (Jetstream); middleware attaches it to the request | all |
| Remembered last | Optional default-tenant hook (Filament) or `current_team` column (Jetstream) | Filament, Jetstream |
| Create gating | Menu item visibility callback or a policy | Filament `visible()`, Jetstream policy |
| Create flow | Host supplies form plus a handler that returns the new object; framework does UI, authorisation check and redirect/switch | Filament `RegisterTenant`, Jetstream `CreateTeam`, Clerk |
| Display | Optional name/label/avatar methods on the model with a fallback | Filament |
| Scoping data | Framework-provided auto-scoping is partial; hosts must scope forms/filters/relations themselves | Filament docs |

## Implications for this spec

1. Hooks to ask the host for: model; slug field name; `accessible_to(user)`; `may_create(user)` (a request or user based callable); form class for creation; a handler or `save()` returning the new object. Optional: display name, default (remembered) organisation.
2. Re-validate access on every request from the URL slug via the accessible-to query (Filament `canAccessTenant` lesson), 404 (not 403) for non-members is a design choice to settle.
3. Switch-after-create: the framework redirects to the same view under the new slug, which matches Filament and Clerk.
4. Show the dropdown if more than one accessible organisation or may_create is true (already decided in answers); Filament's `visible()` per item gives the model.
5. Document that framework scoping covers panel URLs and the organisation list; host querysets and form choice fields still need host-side scoping (Filament leak lesson).
6. Open: where the remembered-last value is stored (user column, session or cookie) differs between Jetstream (user column) and URL-first designs; the host-agnostic option is session or cookie unless the host supplies storage.

status: ok
