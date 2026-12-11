"""Saving the messaging flags an owner sets, with the audit entry for the change."""

from __future__ import annotations

from collections.abc import Mapping

from django.db import transaction
from django.db.models import Model

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.types import JSONValue
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.messaging_policy.inherited import MessagingConfigOwner
from freedom_ls.messaging_policy.models import (
    FLAG_LABELS,
    CohortCourseRegistrationMessagingConfig,
    CohortMessagingConfig,
    LearnerCourseRegistrationMessagingConfig,
    LearnerMessagingConfig,
    MessagingFlag,
    OrganisationMessagingConfig,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import organisation_of

__all__ = ["CONFIG_MODELS", "save_messaging_settings", "stored_flags"]

#: The row model for each kind of owner, and the field that points at the owner,
#: which is also the noun the audit entry names the owner by.
CONFIG_MODELS: dict[type[Model], tuple[type[Model], str]] = {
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


def _owner_name(owner: MessagingConfigOwner) -> str:
    if isinstance(owner, Learner):
        return owner.user.display_name
    if isinstance(owner, LearnerCourseRegistration):
        return f"{owner.learner.user.display_name}'s {owner.course.title} registration"
    if isinstance(owner, CohortCourseRegistration):
        return f"{owner.cohort.name}'s {owner.course.title} registration"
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
    flags: list[JSONValue] = [
        {"flag": flag, "label": FLAG_LABELS[flag], "old": old, "new": new}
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


def save_messaging_settings(
    owner: MessagingConfigOwner, new_values: Mapping[str, str], actor: User
) -> None:
    """Write the flags that changed and record one audit entry.

    "Use default" stores inherit and keeps the row, so later changes higher up still reach
    the owner. A row is created only when some flag leaves inherit, and a save that changes
    nothing writes nothing.
    """
    model, owner_field = CONFIG_MODELS[type(owner)]
    row = _stored_row(owner)
    old = stored_flags(owner, tuple(new_values))
    changed = {flag: value for flag, value in new_values.items() if value != old[flag]}
    if not changed:
        return
    with transaction.atomic():
        if row is None:
            row = model._default_manager.create(**{owner_field: owner}, **changed)
        else:
            for flag, value in changed.items():
                setattr(row, flag, value)
            row.save(update_fields=[*changed, "updated_at"])
        record_messaging_change(
            row,
            owner,
            actor,
            {flag: (old[flag], value) for flag, value in changed.items()},
        )
