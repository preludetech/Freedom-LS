# Research: prior art for the panel framework organisation switcher

Question: what has already been tried for this, here or elsewhere, and what happened?

All paths are relative to the FLS repo root unless absolute. The package repo is
`/home/sheena/workspace/software_factory/django-panel-framework.git/main` (I could not run `git log` there; no shell tool was available, so package history is read from files only).

## 1. Summary

- The switcher and organisation scoping were built in FLS in the `organisations` spec (2026-08-21) and polished in `educator-interface-looks-good`. The feature has been through two full QA rounds (nine defects fixed, then a clean pass), so the behaviour below is proven. Move it, do not redesign it.
- The package is already partly prepared. It has generic hooks that FLS fills in: `request.panel_scope_name`, `request.panel_url_kwargs`, `request.panel_announcement`, `request.panel_extra_oob`, and `required_request_attrs`. It has no switcher, no organisation resolution and no create option. The remaining work is the part still in FLS: `educator_interface/views.py` (`interface_root`, `_resolve_organisation`, `scope_request`, switch handling) and `educator_interface/templates/educator_interface/partials/organisation_switcher.html`.
- Constraint from the package: `tests/invariants/test_plugin_is_generic.py` denylists the words "organisation", "organization", "cohort", "learner", "educator" and the FLS app names, but only in `claude_plugins/panel-framework` and `docs/reference.md`. The package's Python and templates already use "organisation" in comments. Docs written for this feature in `docs/reference.md` and the plugin must say "scope" or "workspace" instead, or the invariant must be changed on purpose.

## 2. What was built in FLS (here)

### 2.1 The `organisations` spec

Location: `spec_dd/3. done/2026-08-21_09:09_organisations/` (`1. spec.md`, `2. plan.md`, `3. frontend_qa.md`, `qa_report.md`, `research_switcher_ux.md`, `research_scoping_patterns.md`, `upgrade_notes.md`).

Design decisions (spec §5, §6):

- **Scope lives in the URL, not the session.** `/educator/organisations/<organisation_slug>/<path_string>`. Reason: a session value is shared across tabs, so two tabs can silently follow the last switch. QA §3.8 confirmed two tabs on two organisations stay independent.
- **Single catch-all `re_path`** with two named groups (`organisation_slug`, `path_string`), because `path()` cannot express a trailing catch-all. One URL name (`educator_interface:interface`) with the slug as an extra kwarg. A separate bare `/educator/` pattern redirects.
- **Session remembers only the last organisation**, and only to choose where bare `/educator/` redirects. It is re-authorised on every use and falls back to the first accessible organisation by name. The URL always wins. The write is guarded so the session is not dirtied on every page load (`views.py` `interface`).
- **Authorisation, not filtering.** "No such slug" and "slug exists, no access" both return 404, so a 403 cannot be used to enumerate organisation names. A user with no accessible organisations gets 404 from `/educator/`.
- **Switcher always names the current organisation**; with exactly one accessible organisation it renders static text in the same shell, so a later grant turns the same element into a dropdown. Menu semantics (`role="menuitemradio"`, `aria-checked`), reusing the `c-dropdown-menu` component, not listbox semantics. Visually hidden live region `#scope-announcer` as a sibling of `#main-content`, never inside it, so it survives swaps.
- **Switching = the existing HTMX navigation** (`hx-get`, `hx-target="#main-content"`, `hx-push-url`, `hx-swap="outerHTML"`) plus an `X-Organisation-Switch: true` request header (a header, not a query parameter, so `hx-push-url` leaves no `?switched=1`).
- **Wrong-organisation soft landing.** On a detail page whose object is not in the new organisation, the dispatcher re-renders the section list, sets `HX-Push-Url`, and adds a `messages.info` toast ("Switched to X — that cohort isn't in this organisation"). Only a dedicated `OrganisationScopeDenied(Http404)` raised by `authorise_instance` triggers this, and only when the switch header is present. All other 404s (unknown section, missing object) propagate even mid-switch. QA §3.6 forged the header on bad URLs to prove this.
- **Never a bare 404 as the direct consequence of a switch.**

Current FLS implementation points (all still in FLS, all to be moved or rewired):

- `freedom_ls/educator_interface/views.py`: `interface_root`, `_resolve_organisation`, `_attach_organisation`, `scope_request`, `standalone_page_context`, `interface` (session key, switch header, landing logic, `OrganisationScopeDenied` handling).
- `freedom_ls/educator_interface/templates/educator_interface/partials/organisation_switcher.html`.
- `freedom_ls/educator_interface/panels/common/request.py` (`OrganisationScopedRequest`, `LAST_ORGANISATION_SESSION_KEY`).
- `freedom_ls/educator_interface/urls.py`, `exceptions.py`, `paths.py`, `_shell.html`.
- `freedom_ls/learner_management/queries.py` `organisations_accessible_to`; `freedom_ls/organisations/models.py`.
- About 17 more files use `organisation_slug` or `panel_extra_oob` in `educator_interface/panels/learner/import_views.py`, `report_download.py`, `accounts/views.py`, `learner_progress/force_delete_admin.py`, and the `qa_helpers` commands (92 hits in 29 non-test files). Each needs checking when the URL kwarg is renamed or moved.

### 2.2 What is already in the package

- `panel_framework/views.py` `build_menu_items` merges `request.panel_url_kwargs` into every reverse, and builds a `scope_key` from those kwargs into the polled menu-count element id. Comment at lines 1563-1565: switching scope yields a fresh element instead of a preserved one holding the old scope's count. This was a bug found while building the switcher.
- `views.py` lines 1466-1467 read `panel_announcement` and `panel_extra_oob` into the navigation OOB bundle.
- `panel_tags.py` `resolve_url_path_template` (lines 150-167) also merges `panel_url_kwargs`.
- `document_title.html` appends `panel_scope_name`.
- `docs/` holds only `reference.md`; `panel_framework/CUSTOMISING.md` documents `panel_scope_name` and `panel_url_kwargs` (lines 87-92) and the `sidebar.html` override ("a logo above the menu: override `panel_framework/shell/sidebar.html`"). That override is the natural slot for the switcher.
- `templates/cotton/panel-dropdown-menu.html` (line 71) and `partials/sidebar_nav.html` (line 6) already carry comments about the organisation switcher, so the dropdown component was extracted with the switcher in mind (it opens in flow below `md` inside the navigation sheet).
- `models.py` `BulkActionRun.scope` already points at "an organisation, a workspace, a tenant" generically. That is the established pattern: the framework never names the host's model and holds it as a generic reference. The `scope` naming is the package's vocabulary; the new feature should reuse it.
- Extraction history: `spec_dd/3. done/2026-11-16_19:13_extract_panels_framework-1-gather-generic-code` to `-6-claude-plugin`, plus the parent `2026-12-07_14:46_extract_panels_framework/`. The coupling audit (`research_coupling_audit.md` P9) listed `panel_url_kwargs` and `panel_scope_name` as "host-set request attributes read with getattr, already optional", and spec 4 (`...-4-template-contract/1. spec.md` lines 101-102) made them part of the template contract. Decision D2 there ("Tenant model: package-owned manager plus explicit site") is why `Site` stays a package concern while organisation was left to the host. Spec 4 left the switcher itself in FLS on purpose; this spec is the follow-on.

### 2.3 Later specs that touched the switcher

- `educator-interface-1-panel-framework-core`: the switcher regression checks became QA section 9 (`3. frontend_qa.md`). Passed.
- `educator-interface-5-permissions` (`1. spec.md`, `qa_report.md`): roles are per organisation, so which sections show differs per organisation. Superusers and site admins see all organisations in the switcher, and a user with one organisation sees static text. Findings: QA row 7.8 and bug B1 (stale delete on an object that dropped out of scope returns 404, which htmx drops silently). It is marked UNRESOLVED and needs a product decision on feedback for 404s from in-page actions. This is adjacent, not the switcher, but any new in-framework create dialog meets the same htmx 404/422 rule.
- `educator-interface-looks-good`: `idea.md` and `human_qa_report.md` §8 recorded the switcher "looks like a bare select box". Fixed with initials tiles, check mark column, popover on lg and in-flow list on mobile (current template). `plan.md` has 24 switcher mentions, mostly the Alpine/styling split.
- `learner-terminology-rename` and `learners-associated-with-organisations`: QA only checked the switcher in the mobile drawer. Pass.
- `1. next/roadmap.md` line 255 and `priority.md` line 56 list this spec; `multi-step-course-applications/research_review_foundations.md:498` assumes "superusers and site admins see every organisation through the switcher". Keep that behaviour.

## 3. Bugs and QA findings, and the lesson from each

From the two QA runs of the organisations spec (`qa_report.md` re-verified table, nine defects) and the plan's own pre-emptive notes (`2. plan.md` G4/G5):

| Finding | Fix | Lesson for the move |
| --- | --- | --- |
| Switcher label went stale after a switch: it is a sibling of `sidebar_nav`, not part of the OOB-swapped nav (`plan` line 1335). | Root element `#organisation-switcher` with an `oob` flag, rendered via `panel_extra_oob`. | The framework must render the switcher into the OOB bundle itself, not leave it to the host. Never fold it into `sidebar_nav.html`. |
| **Stale `path_string` in option links.** Each option's `hx-get` embeds the current `path_string`; it changes on every navigation, so the links go stale after moving section without switching (see the comment in `scope_request`). | The switcher is OOB-rendered on every navigation, not only on a switch. | The switcher's per-organisation links depend on the current path. Keep it in the per-navigation OOB bundle and source `path_string` from the request, never from `request.path`. A cached or once-rendered switcher breaks. |
| **Switching to a section the user's roles hide.** Roles are per organisation, so the section you are on may not appear in the destination. | `interface` computes `asked.is_in_menu(...)`; if hidden, lands on `first_visible_section` and sets `HX-Push-Url` to the real URL (`landed_elsewhere`). `interface_root` and an org's bare URL use `first_visible_section` too; no visible section means 404. | The framework needs a "first visible section" concept and must push the actual landing URL, or the address bar lies. `first_visible_section` and `sections_by_url_name` already exist in the package's `views.py`. |
| **Wrong-organisation redirect on a detail page** (Grafana #10776 style "not found" after switching). | `OrganisationScopeDenied`, toast, `HX-Push-Url` to the list. | Move the exception into the package (a generic name) and keep it a distinct subclass of `Http404`. Gate it on the switch header. Back must return to the previous organisation's detail (QA 3.5 confirmed). |
| Forged switch header could mask unrelated 404s. | Soft landing only for `OrganisationScopeDenied` plus switch header. | Keep the tests that forge the header on a missing section and a missing object (QA 3.6). |
| `#scope-announcer` destroyed and recreated each switch. | Placed beside `#main-content` in `{% block content %}`; framework already renders `announcer.html`. | Package already has `partials/announcer.html` and `panel_announcement`. Test with an element-identity check as QA did. |
| Mobile and tablet drawer stayed open after a switch. | Close the dropdown through the registered Alpine component. | The switcher lives in the navigation sheet. The dropdown needs an explicit close on option click. Test at 375 and 768 px. |
| Switcher last in tab order, arrow keys dead. | Moved before section nav; Up/Down/Escape wired in the dropdown component. | Already in the package's `panel-dropdown-menu`. Re-run the keyboard test after the move. |
| Three 500s: duplicate organisation name (`IntegrityError`), duplicate cohort name, non-UUID id segment. | Form validation errors; plain 404 on bad ids. | Directly relevant to the create option: a duplicate name must be a field error on the form (HTTP 422 for htmx), never a 500. The host form must own uniqueness. The framework must render form errors in its standard dialog. |
| Empty `<title>` on educator pages. | `panel_scope_name` in the document title ("Cohorts — RPAS Training — DemoDev"). | Already in the package. |
| `Educator Interface` header link hidden from organisation educators. | Visibility rule tied to access. | A create option or switcher must only be offered to those who can use it; this matches "only superusers" for create. |
| Menu count element kept the old scope's number after a switch. | `scope_key` in the element id. | Already fixed in the package. Keep a test. |
| Dropdown closes on window scroll (`c-dropdown-menu` `x-on:scroll.window`). | Left alone; an existing `@claude` comment tracks it. Not a switcher bug. | Leave that comment alone. |

Not-bug observations to carry over: touch targets are 36 px in the old QA; the polish spec later raised the trigger to `min-h-11`. Courses is not organisation-scoped; the slug prefixes it anyway and it scopes nothing (spec §5, §6.4). The new framework feature must allow sections that ignore the scope.

## 4. Lessons for this spec

1. **URL kwarg naming is the hardest part of the move.** The host's URLconf, about 20 `reverse()` and `{% url %}` call sites, and the data-table `url_path_template` entries all carry `organisation_slug`. The package only knows `panel_url_kwargs` (a dict). Decide up front whether the kwarg name is host-chosen (generic, e.g. configured) or fixed. Keeping FLS's URL shape (`organisations/<slug>/…`) avoids breaking links. The spec 5 plan lists `educator_interface:interface` conformance probes in `freedom_ls/contrib/conformance/test_urls.py` that need the kwargs.
2. **The "stale link" class of bug is the main risk.** Every piece of switcher state is derived from three things: current scope, accessible scopes, and the current section path. All three must come from the request and ride the OOB bundle on every navigation.
3. **Authorisation, not filtering.** Resolve the scope once per request, do it before any panel runs, and 404 both unknown and forbidden. The host supplies `accessible_to(user)`. The package should never run its own lookup of the host model by slug without going through that query (otherwise the cross-site and cross-organisation isolation tested in QA §4 breaks).
4. **Keep the session value advisory.** Only used for the bare-root redirect, re-authorised, guarded write.
5. **Create option.** No FLS precedent exists for creating an organisation outside the Django admin. The `organisations` spec made organisations admin-only (no delete, slug read-only and generated, collisions get `-2`, unique name per Site, logo validation up to 2 MB). The framework's standard dialog and 422 conventions (educator-interface-3-panel-framework-dialogs) are the precedent for the form dialog. After creation, "switch straight into the new organisation" means an `HX-Push-Url` or redirect to the new scope's landing URL, and the new scope must pass `accessible_to` for the creator (a superuser sees it; a non-superuser creator would not unless the host grants it). The may-create check must be enforced server-side on the create view, not only by hiding the menu item. QA B1 shows a stale action on an out-of-scope object silently 404s in htmx.
6. **Single-scope case.** FLS shows static text for one organisation. The answers change this: with a create option the user sees a dropdown even with one organisation (answers.md Q3). The old QA 3.2 expectation (no button, no chevron, `cursor: auto`) and `educator-interface-5` QA rows 1.1 and 2.1 must be updated.
7. **Host with no organisation concept.** The framework must work with the switcher absent. Keep all hooks `getattr(..., default)` as today.
8. **Test portability.** The plugin-is-generic invariant (section 1) and the FLS conformance suite (`freedom_ls/contrib/conformance`) both check URLs. Package tests use stub models (`tests/stub_models.py`, `tests/stub_panels.py`), so the new feature needs a stub scope model there, as `BulkActionRun.scope` did.

## 5. Elsewhere: pitfalls from tenancy and switcher libraries

Prior research in this repo, `spec_dd/3. done/2026-08-21_09:09_organisations/research_switcher_ux.md` (full URLs inside), found:

- GitLab's rule (issue #417778): stay on the page if it is cross-organisation; go to the organisation's front page if it is organisation-scoped. https://gitlab.com/gitlab-org/gitlab/-/issues/417778
- Grafana #10776: after switching, the user landed on "dashboard not found" because the URL still named the previous organisation's object. https://github.com/grafana/grafana/issues/10776
- CircleCI: the switcher reverted to the first organisation on routes with no organisation identifier, so the chrome contradicted the data. Derive current scope from the same source that drives content. https://discuss.circleci.com/t/organization-keeps-reverting-to-the-first-one-in-the-list/20291
- Filament added an option to hide the tenant menu for single-tenant apps; the tenant model is host-defined there too, which is the closest design to this spec's shape. https://github.com/filamentphp/filament/discussions/7872
- Notion puts "create new" in the workspace dropdown, the same placement as the requested create option. https://www.notion.com/help/intro-to-workspaces
- Session-held scope is shared across tabs, so put the scope in the URL. https://www.ibm.com/support/pages/node/878412

Library-generalisation pitfalls from a brief web search (shallow; the search surfaced overviews, not post-mortems):

- django-tenants has a `TENANT_MODEL` setting, the same shape as a host-defined organisation model. It requires the tenant model to be set at project start. Swapping later is hard. Our design avoids a swappable model setting by taking an accessor from the host (`accessible_to(user)`, `may_create(user)`), which is lighter than a setting that names a model. https://testdriven.io/blog/django-multi-tenant/
- django-multitenant (Citus) assumes every tenant-owned model carries a tenant id column and auto-scopes queries. It is a different layer; the lesson is that automatic scoping hides leaks when a model is missed. For this spec the framework only carries the scope, and the host's `authorise_instance` does the filtering. https://github.com/citusdata/django-multitenant
- Database-enforced isolation (row-level security) is argued as safer than application filtering. Out of scope here; the existing FLS isolation invariant tests (`educator_interface/tests/invariants/test_organisation_isolation`) must keep passing. https://dev.to/dvoraj75/why-postgresql-row-level-security-is-the-right-approach-to-django-multitenancy-3e1m
- Django forum threads on multitenancy are generally about request-level resolution, so the "resolve once, attach to request" approach is conventional. https://forum.djangoproject.com/t/multitenancy-in-django/41540

Not verified: I found no public post-mortem of a library that extracted a tenant switcher. The above are indirect.

## 6. Open questions this research raises

- Kwarg name: fixed (`organisation_slug`), or host-configured? The package denylist forbids "organisation" in its docs and plugin.
- How does the framework identify a scope instance? It needs a display name, a slug and a pk. A protocol or three configured attribute names would do, and `BulkActionRun.scope` shows the package avoids naming host models.
- After creation, who is accessible? A superuser sees everything, but a generic framework cannot assume that.
- The create dialog's 422 handling and duplicate-name errors reuse the dialog framework; confirm the form class interface for hosts.
- `educator-interface-5` QA row 7.8 (B1, UNRESOLVED) shows htmx drops 404 silently; decide whether a stale create or switch request is worth handling.

status: ok
