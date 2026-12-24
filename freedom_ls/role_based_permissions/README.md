# Role-Based Permissions

A role-based permission system for Freedom Learning System that maps roles to Django permissions and syncs them to [django-guardian](https://django-guardian.readthedocs.io/) for object-level access control.

## Overview

Permissions are organized into three scopes:

| Scope | Model | Example |
|-------|-------|---------|
| **System** | `SystemRoleAssignment` | Platform-wide admin |
| **Site** | `SiteRoleAssignment` | Admin of a specific site |
| **Object** | `ObjectRoleAssignment` | Instructor on a specific cohort |

Each role is a named collection of permission strings. When a role is assigned or deactivated, the system automatically syncs the corresponding guardian object permissions so that standard Django permission checks (`user.has_perm("app.codename", obj)`) work as expected.

## Quick start

### Assigning roles

```python
from freedom_ls.role_based_permissions.utils import (
    assign_object_role,
    assign_site_role,
    assign_system_role,
    deactivate_object_role,
    deactivate_site_role,
    deactivate_system_role,
)

# Assign a site-level role (permissions synced to the Site object)
assign_site_role(user, "site_admin", assigned_by=admin_user)

# Assign an object-level role (permissions synced to the target object)
assign_object_role(user, cohort, "cohort_admin", assigned_by=admin_user)

# Assign a system-level role (no guardian sync — global scope)
assign_system_role(user, "system_admin", assigned_by=admin_user)

# Deactivate roles (guardian permissions updated automatically)
deactivate_site_role(user, "site_admin")
deactivate_object_role(user, cohort, "cohort_admin")
deactivate_system_role(user, "system_admin")
```

### Checking permissions

After role assignment, use standard Django/guardian permission checks:

```python
# Object-level check
user.has_perm("freedom_ls_learner_management.view_cohort", cohort)

# Filter querysets by permission
from guardian.shortcuts import get_objects_for_user
cohorts = get_objects_for_user(user, "freedom_ls_learner_management.view_cohort")
```

### Querying role assignments

```python
from freedom_ls.role_based_permissions.utils import get_object_roles

# Get active roles a user has on an object
roles = get_object_roles(user, cohort)  # e.g. {"cohort_admin"}
```

## Built-in roles

The roles (`BASE_ROLES`, in [`base_roles/roles.py`](../base_roles/roles.py)) and the permission list (`PERMISSIONS`, in [`base_roles/registry.py`](../base_roles/registry.py)) live in the `freedom_ls.base_roles` app. They name permissions of many apps, so `base_roles` sits above all of those apps in `[tool.layers]` in `pyproject.toml`. One place above them keeps what a role may do from being spread over every app's files.

`base_roles` registers both with this app at startup, and this app never imports it. Keep `freedom_ls.base_roles` in `INSTALLED_APPS`, or call `register_role_definitions()` in [`loader.py`](loader.py) with your own definitions. With neither, `manage.py check` reports `freedom_ls_role_based_permissions.E001`, and loading the base roles raises `ImproperlyConfigured`.

| Role key | Display name | Description |
|----------|-------------|-------------|
| `site_admin` | Site Administrator | Full CRUD on cohorts |
| `cohort_admin` | Instructor | View cohorts |
| `cohort_viewer` | Teaching Assistant | View cohorts |
| `mark_moderator` | Mark moderator | Adjusts quiz attempt marks, with a reason kept in the audit log; sees every learner and cohort in its organisation |
| `content_maintainer` | Content maintainer | Held on a site; triages the comments on every course there, and opens any course and its previews, quiz questions included |
| `system_admin` | System Administrator | Placeholder (no permissions yet) |
| `learner` | Learner | Placeholder (no permissions yet) |
| `observer` | Observer | Placeholder (no permissions yet) |

`mark_moderator` is held on an organisation, not on a cohort. It carries four permissions: `freedom_ls_form_engine.moderate_quiz_marks`, `freedom_ls_content_engine.view_course_questions`, `freedom_ls_learner_management.view_cohort` and `freedom_ls_learner_management.view_learner`. Because an organisation-level role granting `view_cohort` shows its holder every cohort in the organisation, a mark moderator sees every learner and cohort there, and `organisations_accessible_to` admits it to the organisation. `site_admin` and `organisation_admin` carry `assign_mark_moderator`, so they can give the role to others.

`content_maintainer` is assigned on the Django admin page for site roles ([`SiteRoleAssignmentAdmin`](../learner_management/admin.py)). A site admin opens that page only with `is_staff`, which the `site_admin` role does not give.

## Customizing roles per site

Sites can extend or override the base roles. In your Django settings:

```python
FREEDOMLS_PERMISSIONS_MODULES = {
    "my-site": "myproject.permissions",  # maps site name to module path
}
```

The referenced module must define a `ROLES` attribute (a `SiteRolesConfig`). Typically this extends `BASE_ROLES`:

```python
# myproject/permissions.py
from freedom_ls.base_roles.roles import BASE_ROLES
from freedom_ls.role_based_permissions.types import Role, SCOPE_OBJECT

ROLES = BASE_ROLES.extend({
    # Add permissions to an existing role
    "cohort_viewer": {
        "add_permissions": frozenset({
            "freedom_ls_learner_management.change_cohort",
        }),
    },

    # Create a new role inheriting from an existing one
    "lead_instructor": {
        "inherits": "cohort_admin",
        "display_name": "Lead Instructor",
        "add_permissions": frozenset({
            "freedom_ls_learner_management.add_cohort",
        }),
    },

    # Replace a role entirely
    "observer": Role(
        display_name="Observer",
        assignment_scope=SCOPE_OBJECT,
        permissions=frozenset({
            "freedom_ls_learner_management.view_cohort",
        }),
    ),
})
```

Sites not listed in `FREEDOMLS_PERMISSIONS_MODULES` use `BASE_ROLES`.

## Permission registry

Every permission a role names must be in `PERMISSIONS` in [`base_roles/registry.py`](../base_roles/registry.py). Add a new permission there first, then reference it in a role. `validate_role_permissions` reports any that is missing.

## Management commands

### `sync_role_permissions`

Synchronizes guardian permissions to match all active role assignments. Fixes any drift between role assignments and actual guardian permissions.

```bash
# Preview changes without applying
uv run manage.py sync_role_permissions --dry-run

# Apply changes
uv run manage.py sync_role_permissions

# Also report guardian permissions that have no matching role assignment
uv run manage.py sync_role_permissions --report-orphans

# Sync for a specific site's config
uv run manage.py sync_role_permissions --site my-site
```

### `validate_role_permissions`

Validates role configuration. Run this in CI to catch errors before deployment.

```bash
uv run manage.py validate_role_permissions
```

Checks:
- Role names are valid Python identifiers
- All permissions referenced by roles exist in the registry
- `role_type` values are valid (`"standalone"` or `"composable"`)
- No active role assignments in the database reference roles that no longer exist in any config

## How it works

1. **Role definition** — Roles are defined as frozen dataclasses mapping a role name to a set of permission strings.

2. **Role assignment** — Calling `assign_*_role()` creates (or reactivates) a role assignment record and syncs guardian permissions. Assignments use soft-delete (`is_active=False`) rather than hard deletion.

   Every assign and deactivate, at all three scopes, writes a `role.assigned` or `role.deactivated` audit entry, and only when the row changed. A system role entry is site-level: it has no organisation and reads "on the system".

3. **Permission sync** — When syncing, the system computes the desired permissions from all active roles, compares against current guardian permissions, and applies the diff. Only permissions matching the target object's content type are synced (a guardian requirement).

4. **Permission checking** — Application code checks permissions through Django/guardian's standard API. The role system is transparent at check time.

## Key design decisions

- **Guardian as the enforcement layer** — The role system is an abstraction over guardian. It manages *what* permissions a user should have; guardian enforces them.
- **Content-type filtering** — When syncing permissions to an object, only permissions whose codename matches the object's content type are applied.
- **Soft deactivation** — `is_active=False` preserves audit history and enables reactivation without data loss.
- **Site-awareness** — `SiteRoleAssignment` and `ObjectRoleAssignment` are site-scoped via `SiteAwareModel`. `SystemRoleAssignment` is intentionally global.
- **No middleware or signals** — Role changes happen through explicit function calls, keeping the system predictable and easy to trace.
