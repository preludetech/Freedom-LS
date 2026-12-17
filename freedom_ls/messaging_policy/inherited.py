"""What a messaging flag resolves to below an owner's own setting."""

from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple, cast

from django.contrib.sites.models import Site
from django.db.models import Model

from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import registrations_of
from freedom_ls.messaging_policy.chains import flag_of, owner_layer_values
from freedom_ls.messaging_policy.config import config
from freedom_ls.messaging_policy.models import SiteMessagingConfig
from freedom_ls.messaging_policy.resolver import resolve_flag
from freedom_ls.organisations.models import Organisation

__all__ = [
    "ORGANISATION_AND_SITE_EDUCATORS",
    "InheritedValue",
    "MessagingConfigOwner",
    "inherited_values",
]

#: The context for educators who hold their role on the learner's organisation
#: or site. The policy resolves them without any cohort layer.
ORGANISATION_AND_SITE_EDUCATORS = "Organisation and site educators"

type MessagingConfigOwner = (
    Site
    | Organisation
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
    site_id = owner.pk if isinstance(owner, Site) else owner.site_id
    site_config = SiteMessagingConfig.objects.filter(site_id=site_id).first()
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


def _learner_inherited(owner: MessagingConfigOwner, flag: str) -> list[InheritedValue]:
    """A learner has a context per cohort they belong to (educator and cohort-peer
    flags) or per active course registration (course-peer flag). Each resolves
    through its own chain, below the learner's own row: the cohort or registration,
    then the organisation, site and settings. Educators who hold their role on the
    organisation or site skip the cohort, so a learner in a cohort also gets that
    chain as a context of its own. A learner with no such context has one unnamed
    context with just the organisation chain."""
    learner = cast(Learner, owner)
    shared = {
        "organisation": flag_of(learner.organisation, flag),
        **_site_and_settings_layers(owner, flag),
    }
    organisation_name = learner.organisation.name

    def inherited(
        layers: dict[str, str | None], cohort_name: str, context: str
    ) -> InheritedValue:
        resolved = resolve_flag({**layers, **shared})
        source_name = {
            "registration": context,
            "cohort": cohort_name,
            "organisation": organisation_name,
        }.get(resolved.source, "")
        return InheritedValue(resolved.value, resolved.source, source_name, context)

    found: list[InheritedValue] = []
    if flag == "learner_to_course_peer":
        own, through_cohorts = registrations_of(learner)
        for registration in own.select_related("course", "messaging_config"):
            found.append(
                inherited(
                    owner_layer_values("registration", registration, flag),
                    "",
                    registration.course.title,
                )
            )
        for cohort_registration in through_cohorts.select_related(
            "course", "cohort", "cohort__messaging_config", "messaging_config"
        ):
            cohort_name = cohort_registration.cohort.name
            found.append(
                inherited(
                    owner_layer_values(
                        "cohort_registration", cohort_registration, flag
                    ),
                    cohort_name,
                    f"{cohort_registration.course.title} via {cohort_name}",
                )
            )
    else:
        cohorts = Cohort.objects.filter(
            site=learner.site, cohortmembership__learner=learner
        ).select_related("messaging_config")
        for cohort in cohorts:
            found.append(
                inherited(
                    owner_layer_values("cohort", cohort, flag), cohort.name, cohort.name
                )
            )
        if found and flag == "learner_to_educator":
            found.append(inherited({}, "", ORGANISATION_AND_SITE_EDUCATORS))
    return found or [inherited({}, "", "")]


def _registration_inherited(
    owner: MessagingConfigOwner, flag: str
) -> list[InheritedValue]:
    """A course registration has one context and carries only the course-peer
    flag. A cohort registration resolves through its cohort, the organisation, the
    site and the settings default; an individual registration skips the cohort. The
    learner's own row sits above both and is not read here."""
    if flag != "learner_to_course_peer":
        raise ValueError(f"A course registration has no {flag!r} setting.")
    cohort: Cohort | None = None
    if isinstance(owner, CohortCourseRegistration):
        cohort = owner.cohort
        organisation = cohort.organisation
        layers: dict[str, str | None] = {"cohort": flag_of(cohort, flag)}
    else:
        organisation = cast(LearnerCourseRegistration, owner).learner.organisation
        layers = {}
    resolved = resolve_flag(
        {
            **layers,
            "organisation": flag_of(organisation, flag),
            **_site_and_settings_layers(owner, flag),
        }
    )
    source_name = {
        "cohort": cohort.name if cohort else "",
        "organisation": organisation.name,
    }.get(resolved.source, "")
    return [InheritedValue(resolved.value, resolved.source, source_name, "")]


_INHERITED_BY_OWNER: dict[
    type[Model], Callable[[MessagingConfigOwner, str], list[InheritedValue]]
] = {
    Organisation: _organisation_inherited,
    Cohort: _cohort_inherited,
    Learner: _learner_inherited,
    LearnerCourseRegistration: _registration_inherited,
    CohortCourseRegistration: _registration_inherited,
}


def inherited_values(owner: MessagingConfigOwner, flag: str) -> list[InheritedValue]:
    """What `flag` resolves to below `owner`, ignoring the owner's own row, one entry per
    context the owner has. Resolved through resolve_flag, as the policy resolves it."""
    return _INHERITED_BY_OWNER[type(owner)](owner, flag)
