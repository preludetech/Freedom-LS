# Research: reference implementations

## (a) Renaming allauth's `account` app in the admin (bug 4)

- Django's `AppConfig.verbose_name` sets the admin section heading. It defaults to `label.title()`, which is why allauth shows as "Account(s)". The label stays the key used in DB tables and migrations, so only `verbose_name` changes. https://docs.djangoproject.com/en/dev/ref/applications/
- Django documents the pattern: subclass another app's config, set `verbose_name`, and name the subclass's dotted path in `INSTALLED_APPS`. Allauth ships no setting for this, and its quickstart is silent on it. https://docs.allauth.org/en/latest/installation/quickstart.html
- No allauth-specific blog or recipe turned up in search. The allauth example project only sets `verbose_name` on its own app (https://sources.debian.org/src/django-allauth/65.15.0-1/examples/regular-django/example/users/apps.py).
- Recipe, from Django docs rather than a found example:
  ```python
  from allauth.account.apps import AccountConfig
  class EmailAddressesConfig(AccountConfig):
      verbose_name = "Email addresses"
  ```
  Put `"freedom_ls.accounts.allauth_apps.EmailAddressesConfig"` in `INSTALLED_APPS` in place of `"allauth.account"`.
- Gotchas:
  - Do not set `label` or `name`. Migrations, `AUTH_USER_MODEL`-style references and `allauth.account.*` imports depend on `label = "account"`.
  - Django allows only one AppConfig per app. Keeping `allauth.account` listed as well gives a duplicate-label error.
  - The repo has `"allauth.account"` at `config/settings_base.py:167`. The `AccountMiddleware` at line 196 and the auth backend at 367 are unaffected.
  - Allauth's own `AccountConfig` has a `ready()` that loads checks and signals. A subclass inherits it. If one overrides `ready()`, it must call `super()`.
  - Allauth upgrades may add attributes to `AccountConfig`. A thin subclass inherits them.
- Repo: no existing subclass of a third-party AppConfig (grep `AccountConfig` found none). All `apps.py` files are plain `AppConfig` for FLS apps. `freedom_ls/accounts/apps.py` has `label = "freedom_ls_accounts"` and `verbose_name = "Accounts"`, which is the group that stays as it is, per answers.md.
- The repo's own `freedom_ls/contrib/conformance/tests/test_app_labels.py` checks app labels. Check that a config with label `account` is not flagged there (it defines `_PrefixedLabelOnlyConfig`).

## (b) Extra quiz attempts granted by a group-level teacher (bug 1)

- Moodle: per-user and per-group overrides change attempts, dates, time limit and password. A user override beats group overrides. A student in several groups gets the most generous values. https://docs.moodle.org/503/en/Quiz_overrides
- The permission is `mod/quiz:manageoverrrides` (sic, three r's), granted to Teacher and Manager by default. It is checked in the quiz's module context, so it does not depend on group membership. https://docs.moodle.org/404/en/Capabilities/mod/quiz:manageoverrrides
- Group scoping in Moodle comes from group mode. When a quiz is in separate-groups mode and the teacher lacks `moodle/site:accessallgroups`, the override pages list only the groups and users that teacher belongs to. I could not confirm this from the fetched docs, so verify it before relying on it.
- Open edX and Canvas: not researched here. I did not fetch their docs.
- Pattern relevant to FLS: the capability is one named permission, and the scope narrows the objects it applies to (users or groups the teacher may see). This matches the idea's expected result: ask the same permission, but against the learner, so a cohort-scoped role passes.

## (c) Checking object permissions against a narrower object (bug 1)

- django-rules: predicates receive `(user, obj)`. `user.has_perm("books.change_book", book)` evaluates against that object, and predicates can follow related objects (e.g. `book.author`). The check always receives the narrowest object the caller names. https://github.com/dfunckt/django-rules/blob/master/README.rst
- Class-based views check against `get_permission_object()`, which can differ from the page's own object. This is the same idea as FLS's `permission_object(ctx)`.
- django-guardian: its docs URL returned 404, so none of its behaviour is cited. Known from general knowledge, unverified here: permissions are assigned per object, and `get_perms(user, obj)` and `has_perm(perm, obj)` match only that object (plus global grants).
- Repo analogues for `permission_object`:
  - `educator_interface/panels/learner/extra_attempts_actions.py:99` returns `self.learner(ctx).organisation`. This is the bug.
  - `educator_interface/panels/learner/mark_moderation_action.py:96` returns `self._learner(ctx).organisation` and also ANDs in `can_view_course_questions(user, organisation)` in `has_permission`.
  - `educator_interface/panels/learner/actions.py:466-476` is the closest model. It returns the narrower object (the cohort) once the request names one, and otherwise falls back to `ctx.scope_object()`. Its comment explains that rendering asks `has_permission` before any row names a cohort.
  - `educator_interface/panels/common/course_page.py:58` and `staff/actions.py` (lines 371, 916, 950, 1139, 1428) are further `permission_object` overrides to compare.
- Suggested approach for the spec: have `permission_object` return the learner (or the object the course-registration change action asks about), and check how that action's permission is resolved for a cohort-scoped role. The idea says the same permission checked against the learner already passes for Naledi.

## (d) Null numeric values in tables (bug 3)

- Django admin: a `None`, empty string or empty iterable shows `ModelAdmin.empty_value_display`, default `-` (a dash). It can be overridden site-wide (`AdminSite.empty_value_display`), per ModelAdmin, or per field via `@admin.display(empty_value=...)`. https://docs.djangoproject.com/en/5.2/ref/contrib/admin/#django.contrib.admin.ModelAdmin.list_display
- This matches the answer in answers.md: a dash.
- Repo analogues:
  - `freedom_ls/course_applications/admin.py:208` uses `self.get_empty_value_display()`.
  - `educator_interface/panels/course/panels.py:44` compares row values against `self.empty_value_display`. That attribute is the panel framework's existing empty-value convention. Check what it renders in the Quiz results table and reuse it rather than hardcoding "-".
- The quiz attempt's quick view says "No pass mark". A dash in the table is what the user chose.

## (e) Inactivity warning modal without layout changes (bug 2)

- USWDS: no dedicated session-timeout page. Its modal component carries a "Your session will end soon" example. https://designsystem.digital.gov/components/modal/
- UK Home Office pattern: warn with at least 2 minutes left, in a modal dialog, because assistive-technology users are alerted faster by a modal than by a warning page. https://design.homeoffice.gov.uk/design-system/patterns/help-users-to/manage-service-timing-out
- DWP: ties the pattern to WCAG 2.2.1 (Timing Adjustable): warn before timeout and allow an extension. https://design-system.dwp.gov.uk/manage-a-session-timeout
- ONS: announce the remaining time to assistive technology, and put no limit on extensions. https://service-manual.ons.gov.uk/design-system/components/timeout-modal
- CMS idle-timeout builds on the design system's modal component. https://design.cms.gov/components/idle-timeout/
- None of these fetched pages cover layout shift. The usual technique, from general knowledge and not verified here, is a native `<dialog>` opened with `showModal()`. It renders in the top layer, so it does not reflow the page. The only risk is the scroll lock on `body`, so use `scrollbar-gutter: stable` or add padding for the scrollbar width. Do not move or resize page containers when opening.
- Repo: not inspected for the warning's markup. The spec should look at how the "Are you still there?" window and the course outline sidebar are built. A full-width outline suggests a flex or grid parent that loses a class or sibling when the dialog opens. The fix lies in the repo's own markup.

status: ok
