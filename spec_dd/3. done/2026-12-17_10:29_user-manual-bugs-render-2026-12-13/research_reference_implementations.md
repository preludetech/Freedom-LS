# Research: reference implementations

Scope: part A bugs 1-4 and part B seeds (bugs 7-8) of the idea. Findings come from the
documented behaviour of each system and my knowledge of it. I did not re-fetch the pages in this
run, so check details against the URLs before relying on them.

## 1. Scrollable tab bars with overflow cues (bug 1)

| System | Approach | Applicable to Alpine/Tailwind |
|---|---|---|
| Material UI Tabs | `variant="scrollable"` plus `scrollButtons="auto"`: arrow buttons appear only when tabs overflow. On mobile they hide by default (`allowScrollButtonsMobile` re-enables them). | Arrows are JS-measured. Alpine can do the same: `x-ref` on the row, check `scrollWidth > clientWidth`, show prev/next buttons. |
| GitHub Primer UnderlineNav | Measures the items, moves the ones that don't fit into a "More" disclosure menu. Every tab stays reachable and visible as a name. | Heaviest to build, but the only option that guarantees a tab can be found without a swipe. |
| GOV.UK Design System tabs | Below the tablet breakpoint tabs turn into a stacked list of headings and sections (accordion-like). No horizontal scroll at all. | CSS-only, no JS. Fits when tab panels are links or content sections. |
| Bootstrap `.nav-tabs` | No built-in overflow handling. The common fix is `flex-nowrap overflow-auto` (a scroll row with no cue) or letting the tabs wrap onto several lines. | Wrapping (`flex-wrap`) is the cheapest fix that removes the hidden-tab problem. |

Cheap cue options with Tailwind: `flex-wrap` on narrow screens, or keep the scroll row and add an
edge fade (a gradient mask or `mask-image` on the scroll container, toggled by an Alpine scroll
listener) so a half-visible tab signals more. Scroll-snap alone is not a cue.

Accessibility note: Primer and MUI keep the WAI-ARIA tab pattern. When the tabs are page links
(as here, one URL per tab), a nav landmark with `aria-current="page"` is more accurate than
`role=tablist`.

URLs:
- https://mui.com/material-ui/react-tabs/#scrollable-tabs
- https://primer.style/components/underline-nav
- https://design-system.service.gov.uk/components/tabs/
- https://getbootstrap.com/docs/5.3/components/navs-tabs/

## 2. Live error clearing in forms (bug 2)

- GOV.UK Design System validates on submit and shows an error summary plus inline messages. It
  does not clear errors live. The errors go away on the next submit. That matches the behaviour the
  idea reports, so clearing is a product choice here, not a standard.
- Django-HTMX pattern: put `hx-post` to a validation endpoint on the field (`hx-trigger="input
  changed delay:300ms"` or `change`), `hx-target` the error container, and return the re-rendered
  field partial. The server stays the single source of truth. The project convention of HTTP 422
  for invalid responses applies, and HTMX needs `htmx:beforeSwap` set to swap 422 bodies.
- Alpine pattern (no round trip): wrap the form in `x-data="{ errors: {...} }"` seeded from the
  server-rendered errors, and clear a field's error on input, for example
  `@input="errors.name = ''"` and `@change="errors.declaration = ''"` on the checkbox. Only the
  specific message clears; the server still re-validates on submit. This fits two fields whose
  rules are simple (box ticked, name non-empty). The server-rendered error block needs
  `x-show` or `x-text` bound to the state, or the error element can be removed with
  `x-on:input="$el.closest('[data-field]').querySelector('.error')?.remove()"`.
- Use `aria-live="polite"` on the error container, and drop `aria-invalid` when clearing.

URLs:
- https://design-system.service.gov.uk/components/error-message/
- https://design-system.service.gov.uk/patterns/validation/
- https://htmx.org/examples/inline-validation/
- https://alpinejs.dev/directives/on

## 3. LMS outlines showing in-progress state (bug 3)

- Moodle: activity completion has states (incomplete, complete, pass, fail) shown as a tick or
  box beside each activity in the course page. "Started but unfinished" is not a first-class
  state in core; manual or conditional completion show a box only.
- Canvas: modules list shows a completion mark per item. Module progression requirements show
  "must view", "must submit", "score at least". An "in progress" label appears on the module, not
  on every item.
- Open edX: the course outline shows a complete/incomplete icon per subsection, with a partial
  (half) icon in the learner outline when some units are done. This is the closest match: a derived
  state from child progress, drawn in the outline.
- Common pattern: a tri-state (not started, in progress, complete) shown as an icon with a text
  alternative, derived from the existing progress record (a started attempt with
  no completion). For a multi-page form that is a form attempt that exists, is unsubmitted, and
  has at least one saved page.

Takeaway for the spec: the data for in progress already exists in the form attempt; the decision
is whether the outline shows it. If it does, follow the Open edX partial-state approach and
include a text label (not colour alone).

URLs:
- https://docs.moodle.org/en/Activity_completion
- https://community.canvaslms.com/t5/Canvas-Instructor-Guide/How-do-I-add-requirements-to-a-module/ta-p/1034
- https://docs.openedx.org/en/latest/learners/completing_assignments.html

## 4. 403 pages for wrong-organisation or insufficient-role users (bug 4)

- Django: raise `PermissionDenied` (or return 403) and supply `handler403` or a root
  `403.html`. Django renders it with `request` context, so the template can say who is signed in
  and which organisation the page belongs to. Note the default 403 view discards the exception
  message unless the template prints `{{ exception }}`.
- Django `get_object_or_404` / filtered querysets return 404 for objects in other sites. That
  hides existence and is right for data. Here the 404 happens at the interface entry
  (`/educator/`), where the user has a role but in another organisation. A 403 with a reason is
  appropriate because the page itself is not secret.
- GitHub: returns 404 for private resources the user cannot see (avoids leaking existence), but
  shows a 403/"You don't have access" style page when it is known that the user has some
  relationship, and the SAML SSO gate tells the user which organisation to authorise.
- GitLab: same split. 404 for private projects, an explicit "You don't have permission" message
  for known-but-forbidden cases.

Takeaway: separate "does not exist or is not yours" (404) from "you are signed in, this page exists, your role does
not cover this organisation" (403 with a message naming the active organisation and the fix, such as
switching organisation or contacting an admin).

URLs:
- https://docs.djangoproject.com/en/stable/ref/views/#the-403-http-forbidden-view
- https://docs.djangoproject.com/en/stable/topics/http/views/#customizing-error-views
- https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api (404 for private resources)
- https://docs.gitlab.com/ee/user/permissions.html

## 5. Idempotent Django seed and fixture commands (bugs 7-8)

- `update_or_create` / `get_or_create` keyed on a stable identifier. The key must be something
  that does not change when someone renames the record. A rename of the lookup field is exactly
  what produced the duplicates and the "topics looked up by placeholder title" failure.
- Natural keys: fixtures with `natural_key()` / `get_by_natural_key()` let `loaddata` update rows
  in place across databases. Use a slug or a stable `seed_key` field rather than the title or
  email.
- A stable seed key per record (slug, UUID constant in the seed, or a dedicated `external_id`).
  Seeds look up by that key and write the display values (title, email, name) from the current
  seed data on every run, so rerunning converges instead of duplicating.
- factory_boy: `django_get_or_create = ("slug",)` in `Meta` makes a factory idempotent on the
  named fields. Combined with a `Sequence` only for the non-key fields.
- Rerun semantics to decide: "create if missing" (never overwrite local edits) versus "converge"
  (overwrite to seed). The password reset to the dev default shows the cost of converging on
  secrets; use `defaults=` for fields set only on creation (`get_or_create` defaults, or
  `update_or_create(create_defaults=...)` in Django 5.0+), and keep the password there.
- Related versions: seeds that create questions should go through the same service that saves
  question versions, or the attempt Paper reads "Version not recorded". Treat as a shared helper,
  not per-seed code.
- Demo data realism: the content for demos belongs in the same seed key scheme so the manual-run
  rename (done in the database) moves into the seed source.

URLs:
- https://docs.djangoproject.com/en/stable/ref/models/querysets/#update-or-create
- https://docs.djangoproject.com/en/stable/topics/serialization/#natural-keys
- https://factoryboy.readthedocs.io/en/stable/orms.html#factory.django.DjangoModelFactory (`django_get_or_create`)

## Summary of applicable options

1. Tabs: wrap, or scroll with an edge fade and Alpine-driven arrows. A "More" menu only if tabs vary a lot.
2. Errors: Alpine clears per field on input or change; server re-validates on submit.
3. Outline: derived tri-state from existing attempt data, with a text label. Product decision first.
4. 403: custom `403.html` naming the organisation mismatch; keep 404 for missing data.
5. Seeds: key on stable slugs or seed keys, converge display values, set secrets only on create.

status: ok
