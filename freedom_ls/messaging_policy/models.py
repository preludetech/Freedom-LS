from __future__ import annotations

from typing import TypeGuard

from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from freedom_ls.learner_management.capabilities import roles_granting
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import VIEW_LEARNER
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.loader import get_role_config
from freedom_ls.role_based_permissions.types import SCOPE_OBJECT
from freedom_ls.site_aware_models.models import SiteAwareModel, TimestampedModel


class MessagingFlag(models.TextChoices):
    INHERIT = "inherit"
    OPEN = "open"
    CLOSED = "closed"


FLAG_NAMES: tuple[str, ...] = (
    "learner_to_educator",
    "learner_to_cohort_peer",
    "learner_to_course_peer",
)


FLAG_LABELS: dict[str, str] = {
    "learner_to_educator": "Learners can message their educators",
    "learner_to_cohort_peer": "Learners can message others in their cohort",
    "learner_to_course_peer": "Learners can message others on their course",
}


#: The label of an organisation's offered educator roles, wherever they are shown.
OFFERED_ROLES_LABEL = "Educators learners can message"


def _flag_field() -> models.CharField:
    return models.CharField(
        max_length=7,
        choices=MessagingFlag,
        default=MessagingFlag.INHERIT,
        help_text='"Inherit" uses the next level up.',
    )


class MessagingFlags(models.Model):
    """The three flags a level may set. Abstract: each level has its own table so
    a reverse OneToOne LEFT JOIN resolves the chain inside one queryset."""

    learner_to_educator = _flag_field()
    learner_to_cohort_peer = _flag_field()
    learner_to_course_peer = _flag_field()

    class Meta:
        abstract = True
        constraints = [
            models.CheckConstraint(
                condition=Q(**{f"{flag}__in": MessagingFlag.values}),
                name=f"%(class)s_{flag}_is_a_messaging_flag",
            )
            for flag in FLAG_NAMES
        ]


def is_role_list(value: object) -> TypeGuard[list[str]]:
    """Whether a stored offered_educator_roles value is a list of role keys. The
    JSONField accepts any JSON, and iterating a string would yield characters."""
    return isinstance(value, list) and all(isinstance(key, str) for key in value)


def unknown_offered_roles(value: list[str] | None, site: Site) -> set[str]:
    """Keys in `value` that are not VIEW_LEARNER-granting roles on this site."""
    if value is None:
        return set()
    return set(value) - roles_granting(VIEW_LEARNER, site)


def organisation_controllable_roles(site: Site) -> frozenset[str]:
    """The roles an organisation may choose to offer learners as educators:
    the VIEW_LEARNER-granting roles given on an organisation or a cohort.
    A site-wide role such as site admin is the site's to offer."""
    role_config = get_role_config(site.name)
    return frozenset(
        key
        for key in roles_granting(VIEW_LEARNER, site)
        if role_config[key].assignment_scope == SCOPE_OBJECT
    )


class SiteMessagingConfig(SiteAwareModel, TimestampedModel, MessagingFlags):
    # None inherits MESSAGING_OFFERED_EDUCATOR_ROLES; [] offers nobody.
    offered_educator_roles = models.JSONField(null=True, blank=True)

    class Meta(MessagingFlags.Meta):
        constraints = [
            *MessagingFlags.Meta.constraints,
            models.UniqueConstraint(
                fields=["site"], name="unique_messaging_config_per_site"
            ),
        ]

    def __str__(self) -> str:
        return f"Messaging config for {self.site.name}"

    def clean(self) -> None:
        super().clean()
        if not self.site_id:
            # clean_fields has already recorded the missing site; reading
            # self.site here would raise instead of letting that error surface.
            return
        stored = self.offered_educator_roles
        if stored is not None and not is_role_list(stored):
            raise ValidationError(
                {
                    "offered_educator_roles": ValidationError(
                        "Must be a list of role keys.", code="not_a_role_list"
                    )
                }
            )
        unknown = unknown_offered_roles(stored, self.site)
        if unknown:
            raise ValidationError(
                {
                    "offered_educator_roles": f"Unknown roles for this site: {sorted(unknown)}."
                }
            )


class OrganisationMessagingConfig(SiteAwareModel, TimestampedModel, MessagingFlags):
    organisation = models.OneToOneField(
        Organisation, on_delete=models.CASCADE, related_name="messaging_config"
    )
    # None uses the site's offered roles; a list replaces them for the
    # organisation-controllable roles ([] offers none of those).
    offered_educator_roles = models.JSONField(null=True, blank=True)

    class Meta(MessagingFlags.Meta):
        pass

    def __str__(self) -> str:
        return f"Messaging config for {self.organisation.name}"

    def clean(self) -> None:
        super().clean()
        stored = self.offered_educator_roles
        if stored is None or not self.site_id:
            return
        if not is_role_list(stored):
            raise ValidationError(
                {"offered_educator_roles": "Must be a list of role keys."}
            )
        unknown = set(stored) - organisation_controllable_roles(self.site)
        if unknown:
            raise ValidationError(
                {
                    "offered_educator_roles": (
                        f"Roles an organisation cannot offer: {sorted(unknown)}."
                    )
                }
            )


class CohortMessagingConfig(SiteAwareModel, TimestampedModel, MessagingFlags):
    cohort = models.OneToOneField(
        Cohort, on_delete=models.CASCADE, related_name="messaging_config"
    )

    class Meta(MessagingFlags.Meta):
        pass

    def __str__(self) -> str:
        return f"Messaging config for {self.cohort.name}"


class LearnerMessagingConfig(SiteAwareModel, TimestampedModel, MessagingFlags):
    learner = models.OneToOneField(
        Learner, on_delete=models.CASCADE, related_name="messaging_config"
    )

    class Meta(MessagingFlags.Meta):
        pass

    def __str__(self) -> str:
        return f"Messaging config for {self.learner}"


class LearnerCourseRegistrationMessagingConfig(SiteAwareModel, TimestampedModel):
    # A registration carries only the course-peer flag: no role is scoped to a
    # course, so no other candidate passes through it.
    registration = models.OneToOneField(
        LearnerCourseRegistration,
        on_delete=models.CASCADE,
        related_name="messaging_config",
    )
    learner_to_course_peer = _flag_field()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(learner_to_course_peer__in=MessagingFlag.values),
                name="learner_course_registration_messaging_config_flag_is_a_messaging_flag",
            )
        ]

    def __str__(self) -> str:
        return f"Messaging config for {self.registration}"


class CohortCourseRegistrationMessagingConfig(SiteAwareModel, TimestampedModel):
    registration = models.OneToOneField(
        CohortCourseRegistration,
        on_delete=models.CASCADE,
        related_name="messaging_config",
    )
    learner_to_course_peer = _flag_field()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(learner_to_course_peer__in=MessagingFlag.values),
                name="cohort_course_registration_messaging_config_flag_is_a_messaging_flag",
            )
        ]

    def __str__(self) -> str:
        return f"Messaging config for {self.registration}"
