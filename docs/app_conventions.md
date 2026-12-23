# App conventions

## App labels: `freedom_ls_<app>`

Set `label = "freedom_ls_<app>"` on every FLS `AppConfig`. It keeps FLS's tables and system-check ids
apart from a host project's own apps: `freedom_ls.webhooks` owns `freedom_ls_webhooks_*` tables, where
a plain app of that name would own `webhooks_*`.
`freedom_ls/contrib/conformance/tests/test_app_labels.py` enforces it. An app with a reason to stay
unprefixed goes in `UNPREFIXED_LABEL_ALLOWLIST` in that file.

### Extractable apps

An app is extractable when a spec has committed it to leaving `freedom_ls/` as its own package: it may
skip the label prefix (see `UNPREFIXED_LABEL_ALLOWLIST`) and the `SiteAwareModel` base, and it never
imports from an FLS app, because that import would not resolve after extraction.

## Admin headings: `verbose_name`

Set `verbose_name` on every FLS `AppConfig`. Without it Django builds the admin section heading from
the label, giving `Freedom_Ls_Webhooks`. Use a plain string in sentence case, the name a person would
say: `"Course recommendations"`, `"QA helpers"`. `test_fls_app_headings_do_not_read_as_their_label`
in `test_app_labels.py` fails on a heading that still contains the label.

## System-check ids

A check id is `<label>.<severity><number>`, with the app's actual `AppConfig.label`: `icons.E001` for
the bare-labelled `icons`, `freedom_ls_deployment.E001` for `deployment`. With any other prefix,
a `SILENCED_SYSTEM_CHECKS` entry written from the label misses the check.

## The `"site"` constraint spelling

Name the field `"site"`, never `"site_id"`, in a tenant-scoped `UniqueConstraint`.
`SiteAwareModelAdmin` excludes `site` from its forms, and `UniqueConstraint.validate()` skips a whole
constraint when one of its fields is excluded. A form on such a model therefore takes
`ConstraintValidationFormMixin` (`freedom_ls/site_aware_models/forms.py`), so a duplicate is a form
error instead of an `IntegrityError` 500. `freedom_ls/organisations/forms.py` is a worked example.

## `default_auto_field`

Set `default_auto_field` on every FLS app that defines models. A concrete model with no explicit
primary key otherwise follows the host project's `DEFAULT_AUTO_FIELD`, which changes the migrations
`makemigrations` generates for FLS. `SiteAwareModel` declares its own UUID primary key, so its
subclasses are unaffected.

## Generic foreign key `object_id` type

- Use `UUIDField` when the set of target models is closed and all of them have UUID primary keys, as
  for content targets.
- Use `CharField(max_length=255)` when the set is open, so a target's primary key type cannot be
  fixed: `ObjectRoleAssignment.object_id` (`freedom_ls/role_based_permissions/models.py`).

## Test organisation

[The FLS testing skill](../claude_plugins/fls-dev/skills/testing/SKILL.md) holds where a test file lives and which apps it may
import from.
