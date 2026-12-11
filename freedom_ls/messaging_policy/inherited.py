"""What a messaging flag resolves to below an owner's own setting."""

from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple, cast

from django.db.models import Model

from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.messaging_policy.chains import flag_of
from freedom_ls.messaging_policy.config import config
from freedom_ls.messaging_policy.models import SiteMessagingConfig
from freedom_ls.messaging_policy.resolver import resolve_flag
from freedom_ls.organisations.models import Organisation

__all__ = ["InheritedValue", "MessagingConfigOwner", "inherited_values"]

type MessagingConfigOwner = (
    Organisation
    | Cohort
    | Learner
    | LearnerCourseRegistration
    | CohortCourseRegistration
)


class InheritedValue(NamedTuple):
    value: str  # MessagingFlag.OPEN or MessagingFlag.CLOSED
    source: str  # the layer that supplied it, as in LAYER_ORDER
    source_name: str  # the record's name; "" for the site and settings layers
    context: (
        str  # the cohort or course it applies to; "" when the owner has one context
    )


def _site_and_settings_layers(
    owner: MessagingConfigOwner, flag: str
) -> dict[str, str | None]:
    site_config = SiteMessagingConfig.objects.filter(site_id=owner.site_id).first()
    return {
        "site": getattr(site_config, flag) if site_config else None,
        "settings": config.MESSAGING_DEFAULT_FLAGS[flag],
    }


def _organisation_inherited(
    owner: MessagingConfigOwner, flag: str
) -> list[InheritedValue]:
    """An organisation has one context, and nothing above it but the site row and
    the settings default."""
    resolved = resolve_flag(_site_and_settings_layers(owner, flag))
    return [InheritedValue(resolved.value, resolved.source, "", "")]


def _cohort_inherited(owner: MessagingConfigOwner, flag: str) -> list[InheritedValue]:
    """A cohort has one context. Above it sit its organisation's row, the site row
    and the settings default."""
    cohort = cast(Cohort, owner)
    resolved = resolve_flag(
        {
            "organisation": flag_of(cohort.organisation, flag),
            **_site_and_settings_layers(owner, flag),
        }
    )
    source_name = cohort.organisation.name if resolved.source == "organisation" else ""
    return [InheritedValue(resolved.value, resolved.source, source_name, "")]


_INHERITED_BY_OWNER: dict[
    type[Model], Callable[[MessagingConfigOwner, str], list[InheritedValue]]
] = {
    Organisation: _organisation_inherited,
    Cohort: _cohort_inherited,
}


def inherited_values(owner: MessagingConfigOwner, flag: str) -> list[InheritedValue]:
    """What `flag` resolves to below `owner`, ignoring the owner's own row, one entry per
    context the owner has. Resolved through resolve_flag, as the policy resolves it."""
    return _INHERITED_BY_OWNER[type(owner)](owner, flag)
