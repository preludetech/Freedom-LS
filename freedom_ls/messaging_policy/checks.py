"""Django system checks for the messaging policy app.

E001: MESSAGING_DEFAULT_FLAGS does not name exactly the flags, or holds a value
other than "open" or "closed".
E002: MESSAGING_OFFERED_EDUCATOR_ROLES names a role the base role config or a
site's role config does not define.
W001: a site's stored offered educator roles are not a list of role keys, or
name a key that is not a VIEW_LEARNER-granting role in that site's role config.
It reads the database, so it runs only when a database is named: `migrate`
and `check --database default`, not every management command.
"""

from __future__ import annotations

from collections.abc import Sequence

from django.apps import AppConfig
from django.core.checks import CheckMessage, Error, Tags, Warning, register
from django.db import DatabaseError

from freedom_ls.messaging_policy.config import config
from freedom_ls.messaging_policy.models import FLAG_NAMES, MessagingFlag
from freedom_ls.role_based_permissions.config import (
    config as role_permissions_config,
)
from freedom_ls.role_based_permissions.loader import (
    get_role_config,
    has_role_definitions,
    load_base_config,
)

_RESOLVED_VALUES = (MessagingFlag.OPEN.value, MessagingFlag.CLOSED.value)


@register()
def check_default_flags(
    app_configs: Sequence[AppConfig] | None, **kwargs: object
) -> list[CheckMessage]:
    flags = config.MESSAGING_DEFAULT_FLAGS
    errors: list[CheckMessage] = []
    if set(flags) != set(FLAG_NAMES):
        errors.append(
            Error(
                f"MESSAGING_DEFAULT_FLAGS keys {sorted(flags)} must be exactly {sorted(FLAG_NAMES)}.",
                hint="Name every flag once and no others.",
                id="freedom_ls_messaging_policy.E001",
            )
        )
    bad_values = sorted(
        f"{name}={value!r}"
        for name, value in flags.items()
        if value not in _RESOLVED_VALUES
    )
    if bad_values:
        errors.append(
            Error(
                f"MESSAGING_DEFAULT_FLAGS has values other than 'open' or 'closed': {bad_values}.",
                hint="The settings layer must always decide, so 'inherit' is not allowed.",
                id="freedom_ls_messaging_policy.E001",
            )
        )
    return errors


@register()
def check_offered_roles_exist(
    app_configs: Sequence[AppConfig] | None, **kwargs: object
) -> list[CheckMessage]:
    if not has_role_definitions():
        # role_based_permissions' own check reports this; raising here would hide it.
        return []
    site_names = sorted(role_permissions_config.FREEDOMLS_PERMISSIONS_MODULES)
    role_configs = {
        "the base role config": load_base_config(),
        **{
            f"the role config of site {name!r}": get_role_config(name)
            for name in site_names
        },
    }
    errors: list[CheckMessage] = []
    for role in config.MESSAGING_OFFERED_EDUCATOR_ROLES:
        missing_from = [
            label
            for label, role_config in role_configs.items()
            if role not in role_config
        ]
        if missing_from:
            errors.append(
                Error(
                    f"MESSAGING_OFFERED_EDUCATOR_ROLES names {role!r}, which is not in {', '.join(missing_from)}.",
                    hint="Offer only roles that every role config defines.",
                    id="freedom_ls_messaging_policy.E002",
                )
            )
    return errors


@register(Tags.database)
def check_stored_offered_roles(
    app_configs: Sequence[AppConfig] | None,
    databases: Sequence[str] | None = None,
    **kwargs: object,
) -> list[CheckMessage]:
    from freedom_ls.messaging_policy.models import (
        OrganisationMessagingConfig,
        SiteMessagingConfig,
        is_role_list,
        organisation_controllable_roles,
        unknown_offered_roles,
    )

    if not databases:
        return []
    if not has_role_definitions():
        # role_based_permissions' own check reports this; raising here would hide it.
        return []
    try:
        site_rows = list(
            SiteMessagingConfig.objects.all()
            .filter(offered_educator_roles__isnull=False)
            .select_related("site")
        )
        organisation_rows = list(
            OrganisationMessagingConfig.objects.all()
            .filter(offered_educator_roles__isnull=False)
            .select_related("site", "organisation")
        )
    except DatabaseError:
        # migrate runs checks before the table exists.
        return []
    hint = "Edit the site messaging config and tick only roles that grant view_learner."
    organisation_hint = (
        "Edit the organisation's messaging settings and tick the roles again."
    )
    stored_rows: list[tuple[SiteMessagingConfig | OrganisationMessagingConfig, str]] = [
        *((row, hint) for row in site_rows),
        *((row, organisation_hint) for row in organisation_rows),
    ]
    warnings: list[CheckMessage] = []
    for row, row_hint in stored_rows:
        stored = row.offered_educator_roles
        if not is_role_list(stored):
            warnings.append(
                Warning(
                    f"{row} stores offered educator roles that are not a list of role keys: {stored!r}.",
                    hint=row_hint,
                    id="freedom_ls_messaging_policy.W001",
                )
            )
            continue
        unknown = (
            unknown_offered_roles(stored, row.site)
            if isinstance(row, SiteMessagingConfig)
            else set(stored) - organisation_controllable_roles(row.site)
        )
        if unknown:
            warnings.append(
                Warning(
                    f"{row} stores offered educator roles that its site no longer offers: {sorted(unknown)}.",
                    hint=row_hint,
                    id="freedom_ls_messaging_policy.W001",
                )
            )
    return warnings
