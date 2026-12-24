"""Saving the messaging flags an owner sets, with the audit entry for the change."""

from __future__ import annotations

from collections.abc import Mapping

from django.contrib.sites.models import Site
from django.db import transaction
from django.db.models import Model

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.base.json_types import JSONValue
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.messaging_policy.inherited import MessagingConfigOwner
from freedom_ls.messaging_policy.models import (
    FLAG_LABELS,
    OFFERED_ROLES_LABEL,
    CohortCourseRegistrationMessagingConfig,
    CohortMessagingConfig,
    LearnerCourseRegistrationMessagingConfig,
    LearnerMessagingConfig,
    MessagingFlag,
    OrganisationMessagingConfig,
    SiteMessagingConfig,
    is_role_list,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import organisation_of
from freedom_ls.role_based_permissions.loader import get_role_config

__all__ = [
    "CONFIG_MODELS",
    "KEEP_ROLES",
    "KeepRoles",
    "role_names",
    "save_messaging_settings",
    "stored_flags",
    "stored_offered_roles",
]

ROLES_FIELD = "offered_educator_roles"


class KeepRoles:
    """Passed for an owner whose save leaves the offered roles alone."""


KEEP_ROLES = KeepRoles()

#: The row model for each kind of owner, and the field that points at the owner,
#: which is also the noun the audit entry names the owner by.
CONFIG_MODELS: dict[type[Model], tuple[type[Model], str]] = {
    Site: (SiteMessagingConfig, "site"),
    Organisation: (OrganisationMessagingConfig, "organisation"),
    Cohort: (CohortMessagingConfig, "cohort"),
    Learner: (LearnerMessagingConfig, "learner"),
    LearnerCourseRegistration: (
        LearnerCourseRegistrationMessagingConfig,
        "registration",
    ),
    CohortCourseRegistration: (CohortCourseRegistrationMessagingConfig, "registration"),
}


def _stored_row(owner: MessagingConfigOwner) -> Model | None:
    model, owner_field = CONFIG_MODELS[type(owner)]
    return model._default_manager.filter(**{owner_field: owner}).first()


def stored_flags(owner: MessagingConfigOwner, flags: tuple[str, ...]) -> dict[str, str]:
    """What the owner's own row holds for each flag; inherit when it has no row."""
    row = _stored_row(owner)
    return {
        flag: str(getattr(row, flag)) if row else MessagingFlag.INHERIT
        for flag in flags
    }


def stored_offered_roles(organisation: Organisation) -> list[str] | None:
    """The organisation's own list of offered roles; None when it uses the
    default."""
    row = _stored_row(organisation)
    stored = getattr(row, ROLES_FIELD) if row else None
    return list(stored) if is_role_list(stored) else None


def role_names(site_name: str, roles: list[str] | None) -> str:
    """A role list as the audit entry and the page read it."""
    if roles is None:
        return MessagingFlag.INHERIT.value
    if not roles:
        return "No roles"
    role_config = get_role_config(site_name)
    return ", ".join(
        sorted(
            role_config[key].display_name if key in role_config else key
            for key in roles
        )
    )


def _owner_name(owner: MessagingConfigOwner) -> str:
    if isinstance(owner, Learner):
        return owner.user.display_name
    if isinstance(owner, LearnerCourseRegistration):
        return f"{owner.learner.user.display_name}'s {owner.course.title} registration"
    if isinstance(owner, CohortCourseRegistration):
        return f"{owner.cohort.name}'s {owner.course.title} registration"
    if isinstance(owner, Site):
        return owner.name
    return owner.name if isinstance(owner, Organisation | Cohort) else str(owner)


def _entry_subject(owner: MessagingConfigOwner) -> Cohort | Learner | None:
    """The record whose History tab shows the entry: a registration's change
    belongs to the cohort or learner the registration is held by."""
    if isinstance(owner, CohortCourseRegistration):
        return owner.cohort
    if isinstance(owner, LearnerCourseRegistration):
        return owner.learner
    return owner if isinstance(owner, Cohort | Learner) else None


def _entry_organisation(owner: MessagingConfigOwner) -> Organisation | None:
    subject = _entry_subject(owner)
    return organisation_of(subject if subject is not None else owner)


def record_messaging_change(
    row: Model,
    owner: MessagingConfigOwner,
    actor: User,
    changes: Mapping[str, tuple[str, str]],
) -> None:
    """Write the one `messaging_config.changed` entry for a save, naming each
    changed flag and carrying its label so the audit log needs nothing from
    this app to describe it."""
    _, owner_field = CONFIG_MODELS[type(owner)]
    labels = {**FLAG_LABELS, ROLES_FIELD: OFFERED_ROLES_LABEL}
    flags: list[JSONValue] = [
        {"flag": flag, "label": labels[flag], "old": old, "new": new}
        for flag, (old, new) in changes.items()
    ]
    record_entry(
        action="messaging_config.changed",
        actor=actor,
        target=row,
        target_label=f"Messaging settings of {_owner_name(owner)}",
        organisation=_entry_organisation(owner),
        subjects=[subject] if (subject := _entry_subject(owner)) else [],
        details={"owner": owner_field, "flags": flags},
    )


def _comparable(roles: list[str] | None) -> list[str] | None:
    return None if roles is None else sorted(roles)


def save_messaging_settings(
    owner: MessagingConfigOwner,
    new_values: Mapping[str, str],
    actor: User,
    offered_roles: list[str] | None | KeepRoles = KEEP_ROLES,
) -> None:
    """Write the flags that changed, and an organisation's offered roles when
    given, and record one audit entry.

    "Use default" stores inherit (None for the roles) and keeps the row, so later
    changes higher up still reach the owner. A row is created only when some
    value leaves its default, and a save that changes nothing writes nothing.
    """
    model, owner_field = CONFIG_MODELS[type(owner)]
    row = _stored_row(owner)
    old = stored_flags(owner, tuple(new_values))
    changed: dict[str, object] = {
        flag: value for flag, value in new_values.items() if value != old[flag]
    }
    audited = {flag: (old[flag], str(value)) for flag, value in changed.items()}
    if not isinstance(offered_roles, KeepRoles) and isinstance(owner, Organisation):
        old_roles = stored_offered_roles(owner)
        if _comparable(old_roles) != _comparable(offered_roles):
            changed[ROLES_FIELD] = offered_roles
            audited[ROLES_FIELD] = (
                role_names(owner.site.name, old_roles),
                role_names(owner.site.name, offered_roles),
            )
    if not changed:
        return
    with transaction.atomic():
        if row is None:
            row = model._default_manager.create(**{owner_field: owner}, **changed)
        else:
            for field, value in changed.items():
                setattr(row, field, value)
            row.save(update_fields=[*changed, "updated_at"])
        record_messaging_change(row, owner, actor, audited)
