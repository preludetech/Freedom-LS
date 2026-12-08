# Research: best practices for an optional organisation switcher in a reusable Django panel framework

Sources are cited from established documentation and well-known libraries. I did not re-fetch the pages in this run, so check the details against the URLs before quoting them.

## 1. Pluggable organisation model in a reusable app

**Established patterns, strongest first for this case:**

1. **Settings-named model via `django.apps.apps.get_model`.** The host sets a dotted `"app_label.Model"` string, as `AUTH_USER_MODEL` does. The library resolves it lazily and never imports it at module load. Reference: https://docs.djangoproject.com/en/stable/topics/auth/customizing/#substituting-a-custom-user-model. Use `settings.X` as the FK target in any library model. Avoid a hard `swappable` Meta unless the library ships a concrete default model. Here it doesn't, because the host owns the model.
2. **Dotted-path callables in settings, resolved with `import_string`.** The host supplies `accessible_organisations(user)` and `may_create_organisation(user)`. Django uses the same pattern for `AUTHENTICATION_BACKENDS`, context processors and `PASSWORD_HASHERS`. Reference: https://docs.djangoproject.com/en/stable/ref/utils/#django.utils.module_loading.import_string.
3. **A single config object or class (a "tenant adapter") per panel framework instance.** It bundles `model`, `slug_field`, `get_accessible(user)`, `may_create(user)`, `get_create_form_class()` and `get_label(obj)`. Django admin's `ModelAdmin` hooks (`get_queryset`, `has_add_permission`) and DRF's `permission_classes` follow the same idea. Reference: https://docs.djangoproject.com/en/stable/ref/contrib/admin/#modeladmin-methods. This is easier to type-hint, which the project requires, and `typing.Protocol` fits it. A class gives one place to validate at startup.
4. **Checks framework.** Validate the config in a system check, using `django.core.checks`. The checks cover whether the callables import, whether the model exists, whether the slug field is unique and whether the form class is a `ModelForm` for that model. This turns host misconfiguration into a startup error instead of a runtime 500. Reference: https://docs.djangoproject.com/en/stable/topics/checks/.

**Prior art in tenant libraries:**
- `django-multitenant` and `django-tenants` fix their tenant model through settings (`TENANT_MODEL`). Reference: https://django-tenants.readthedocs.io/.
- `django-organizations` lets the host swap its models through abstract bases and a settings-named model. Reference: https://django-organizations.readthedocs.io/.
- `django-guardian` and `django-allauth` use the `get_user_model` and settings-callable approach.

**Practices:**
- Make the feature off by default. With no config the framework should render nothing and add no URL segment. State the opt-in as one setting or one object.
- Use neutral names in the library (`scope`, `organisation` as a label only). Let the host set the display noun ("Pharmacy", "Team") for the label and the create button text.
- Don't hard-code the field names. Take a `slug_field` and a `label` accessor.
- Don't let the library own migrations for the host's model.

## 2. URL-scoped versus session-scoped tenancy

- **URL-scoped (slug in the path) is the common recommendation.** It gives bookmarkable, shareable links and stateless requests. It also supports several tabs on different organisations, and back and forward work. Session-only scoping has a known failure mode. Two tabs share one session, so a switch in one tab silently changes the other, and a form posted from a stale tab can write to the wrong organisation. Examples are GitHub (`/org/...`), Slack and Linear (workspace slug) and Sentry (`/organizations/<slug>/`). Reference for the stale-tab hazard: https://docs.djangoproject.com/en/stable/topics/http/sessions/.
- **Session (or a cookie) is right for remembering the last-used organisation.** Use it to choose a default when the user lands on a URL with no slug, such as `/` or a login redirect. The URL stays the source of truth whenever a slug is present.
- **Resolution order:** URL slug, then last-used from session (checked as still accessible), then the first accessible organisation, then an empty or "no organisation" state. If the remembered organisation is no longer accessible, fall through silently and clear it.
- **Where to resolve:** do it in middleware or a view mixin. The URLconf takes `<slug:organisation_slug>/` as a prefix, and a resolver sets `request.organisation` and `request.accessible_organisations`. Evaluate the accessible set lazily (`SimpleLazyObject`, as in `request.user`) so unscoped views pay no query.
- **Update the session when a scoped URL is visited,** not only on an explicit switch. Then the last-used value matches reality.
- **Make the slug unique on the host model.** Slugs in URLs leak existence, so return 404 and not 403 for organisations the user cannot access. Slack and GitHub private-organisation behaviour works this way.
- Reverse URLs with the slug supplied automatically. Tenant libraries (django-tenants, `django-multitenant`) provide a context-aware `reverse` or a URL kwarg default for this. A template tag or `request`-aware helper avoids every template passing the slug.

## 3. Authorisation when switching

- **Authorise on every request, not only at switch time.** The slug in the URL is untrusted input. Each scoped request re-checks `organisation in accessible_to(user)`. This is the OWASP "broken access control" and IDOR guidance: https://owasp.org/Top10/A01_2021-Broken_Access_Control/ and https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html.
- **Look up the organisation through the accessible queryset** (`get_object_or_404(accessible_to(user), slug=slug)`). One query both authorises and fetches, and it can't be forgotten.
- **A switch is a navigation, so make it a GET link** to the target organisation's URL. It changes no data, so there is no CSRF concern. If the switch must write the session, do it on the scoped page load as above, not in a separate POST endpoint. A POST-only "set current organisation" endpoint invites the stale-tab problem.
- **Every query in scoped views must filter by the current organisation.** The framework should expose it and make the safe path the easy one (for example, a mixin that passes the scoped queryset). It cannot enforce filtering on host models, so document this clearly.
- **Re-check on create.** `may_create(user)` must gate both the menu item (visibility) and the create view and POST (enforcement). Hiding a menu item is not authorisation. Return 403 for users who may not create.
- **Cache with care.** Evaluate `accessible_to` once per request. Don't cache it in the session, because permissions change and revocation would lag.

## 4. Preserving the current path across a switch

- **Established approach:** build each switcher link by replacing the organisation slug segment in the current resolved URL. In Django, take `request.resolver_match`, copy `kwargs` and swap `organisation_slug`. Then `reverse(resolver_match.view_name, kwargs=...)`, with the namespace included, and append the query string only if it is safe to keep. GitHub, Sentry and Linear all try to land on the same section of the new organisation.
- **Fall back to the organisation's home** when the same page doesn't exist for the target. That happens when the path has an object id or slug belonging to the old organisation (for example `/org-a/cohorts/12/`). The object won't exist in organisation B, so the link would 404. Practical rule: preserve the path only when the current view is a list or index view with no object kwargs. Otherwise link to the section's index or the organisation root. Either keep the kwargs-less prefix of the route or let each panel declare a "switch target" name.
- **Drop pagination, filters and any object identifiers from the query string.** Keep only parameters known to be organisation-independent.
- **HTMX specifics:**
  - The switcher links should be plain `<a href>` (optionally `hx-boost`), so history and open-in-new-tab work. Reference: https://htmx.org/docs/#boosting.
  - Use `HX-Redirect` for server-driven switches after a create. A full page load is simpler and safer than swapping because the navigation, the page title and all scoped fragments change together. Reference: https://htmx.org/reference/#response_headers.
  - Set `Vary: HX-Request` on views that return partials or full pages, so caches don't mix them.
- **Open-redirect safety:** if a `next` parameter is accepted, validate it with `url_has_allowed_host_and_scheme`. Reference: https://docs.djangoproject.com/en/stable/ref/utils/#django.utils.http.url_has_allowed_host_and_scheme. Prefer rebuilding from `resolver_match` so no user-supplied URL is needed.

## 5. Creating a new organisation from the switcher

- **Dialog with a host-supplied form** matches the answers. Use a "form class provider" in the adapter: `get_create_form_class()` returns a `ModelForm` (or `Form`) and `save()` or `create(user)` returns the new object. The framework renders the form in its standard dialog and owns the HTMX plumbing, validation status and redirect. Return HTTP 422 for invalid forms (the project convention, and htmx 2 doesn't swap 4xx and 5xx by default, so the dialog must opt in with `htmx:beforeSwap` or `hx-status:422` or equivalent). Reference: https://htmx.org/docs/#modifying_swapping_behavior_with_events.
- **Let the host hook the post-create steps.** Typically the creator becomes an owner or admin member. The framework should call a host callback (`on_created(user, obj)`), or the form's `save` should handle it, inside one `transaction.atomic`. The framework must not assume a membership model.
- **After success:** redirect, with `HX-Redirect` for HTMX or a normal 302, to the new organisation's URL. Show the landing page of the new organisation, which sets the last-used value through section 2's rule. Slack, Notion and Linear all switch the user into the newly created workspace.
- **Slug collisions:** the host form is responsible for generating a unique slug. The framework should document that the slug field must be unique and validated. For race conditions, rely on the DB unique constraint and surface an `IntegrityError` as a form error.
- **Menu item placement:** put "Create ..." in a separate group, after a separator, at the end of the list. Use a plain `menuitem`, not a radio item, because it is an action and not a state. Linear, Notion, Vercel and GitHub all do this.

## 6. Accessibility of the switcher menu

- **Pick the right pattern.** A switcher that navigates to a different URL is semantically a **menu button** or a **disclosure of links** and not a radio group. The W3C APG gives two relevant patterns:
  - **Menu button** (https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/). Trigger `button` with `aria-haspopup="menu"`, `aria-expanded` and `aria-controls`. The popup is `role="menu"`. Items are `role="menuitem"`, or `menuitemradio` for a single-select group with `aria-checked="true"` on the current item. Arrow keys move focus, Home and End jump, Escape closes and returns focus to the trigger, Enter or Space activates, and typeahead is expected.
  - **Disclosure navigation** (https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/examples/disclosure-navigation/). A button with `aria-expanded` that reveals a list of ordinary links. Items stay `<a>` with `aria-current="true"` (or `"page"`) on the current organisation. This is simpler, works without JavaScript for the link behaviour and is APG's recommendation for site navigation.
  - **Recommendation for this case:** since each choice is a link to a URL, the disclosure-with-links pattern with `aria-current` is the lowest-risk. If the framework already has a menu component, `menuitemradio` with `aria-checked` marks the current organisation, and the create action is a separate `menuitem` after a `role="separator"`. Do not use `role="menu"` with plain links unless the full keyboard model is implemented, because APG warns that a half-implemented menu is worse than none. References: https://www.w3.org/WAI/ARIA/apg/practices/menu-and-menubar/ (when not to use `menu`) and https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/examples/menu-button-links/.
- **Name and state:** the trigger shows the current organisation name, so its accessible name includes it, for example "Organisation: Acme". Use a visible label, or `aria-label` containing the visible text (WCAG 2.5.3 Label in Name: https://www.w3.org/WAI/WCAG22/Understanding/label-in-name.html).
- **Announcements:** because a switch is a full navigation, the new page title and heading are announced by the normal page-load flow, so make the `<title>` and `<h1>` include the organisation name. Don't add an `aria-live` region for a full load. If an HTMX swap (not a navigation) changes content, move focus to the new heading or announce the change through a polite live region (`role="status"`, which WCAG 4.1.3 Status Messages covers: https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html). Do not announce on open or close, since `aria-expanded` already does that.
- **Focus:** the create dialog should be a native `<dialog>` opened with `showModal()` (focus trap, Escape to close, inert background). On open, focus the first field or the heading. On close, return focus to the trigger that opened it. Reference: https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/. Because the trigger sits inside a menu that closes when its item is chosen, return focus to the menu trigger button, not to the removed item.
- **Static single-organisation state:** the plain text for a user with one organisation and no create right needs no widget role. Keep the same visible label so the layout and the accessible name stay consistent.
- **Other basics:** visible focus indicator (WCAG 2.4.7), touch targets of 24px or more (WCAG 2.5.8), and don't rely on colour alone for the current item (show a check mark plus `aria-checked` or `aria-current`). Long lists (more than about 10 organisations) want a filter input at the top. If added, use the combobox or listbox pattern, which is more work, so leave it out unless needed.

## 7. Summary of recommendations for the spec

1. A single host-supplied adapter or settings group (model string, slug field, `accessible_to(user)`, `may_create(user)`, create form class, optional `on_created`, display noun), validated by system checks and off by default.
2. The URL slug is authoritative. The session holds only a validated last-used fallback. The slug is resolved by looking it up inside `accessible_to(user)`, and a miss is a 404.
3. Switch links are plain GET links built from `resolver_match` with the slug swapped. Preserve the path only for index-style views and otherwise fall back to the organisation home.
4. The create option is gated for both display and enforcement. It opens the standard dialog with the host form, returns 422 on error, and on success redirects into the new organisation.
5. The accessible pattern is a menu button (or disclosure with links) with `aria-current` or `menuitemradio` and `aria-checked`. It has full keyboard support, Escape restores focus, a title and heading naming the organisation, and no extra live region on navigation.
6. Document that host views must filter by the current organisation, and provide a mixin that makes the scoped queryset the easy path.

## Sources

- https://docs.djangoproject.com/en/stable/topics/auth/customizing/#substituting-a-custom-user-model
- https://docs.djangoproject.com/en/stable/ref/utils/#django.utils.module_loading.import_string
- https://docs.djangoproject.com/en/stable/topics/checks/
- https://docs.djangoproject.com/en/stable/ref/contrib/admin/#modeladmin-methods
- https://docs.djangoproject.com/en/stable/ref/utils/#django.utils.http.url_has_allowed_host_and_scheme
- https://docs.djangoproject.com/en/stable/topics/http/sessions/
- https://django-tenants.readthedocs.io/
- https://django-organizations.readthedocs.io/
- https://owasp.org/Top10/A01_2021-Broken_Access_Control/
- https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html
- https://htmx.org/docs/#boosting
- https://htmx.org/reference/#response_headers
- https://htmx.org/docs/#modifying_swapping_behavior_with_events
- https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/
- https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/examples/menu-button-links/
- https://www.w3.org/WAI/ARIA/apg/practices/menu-and-menubar/
- https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/examples/disclosure-navigation/
- https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/
- https://www.w3.org/WAI/WCAG22/Understanding/label-in-name.html
- https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html

status: ok
