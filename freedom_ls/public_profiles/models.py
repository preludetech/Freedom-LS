from __future__ import annotations

from typing import TYPE_CHECKING

from django.conf import settings
from django.core.validators import MaxLengthValidator
from django.db import models
from django.db.models import Exists, F, OuterRef, Q
from django.utils.formats import date_format

from freedom_ls.accounts.models import display_name_for
from freedom_ls.site_aware_models.models import (
    SiteAwareManager,
    SiteAwareModel,
    TimestampedModel,
)

if TYPE_CHECKING:
    from freedom_ls.accounts.models import User


class SitePublicProfileConfig(SiteAwareModel, TimestampedModel):
    """Whether a site has public profiles, and what it calls them. No row means
    the field defaults."""

    enabled = models.BooleanField(default=False)
    display_name = models.CharField(max_length=100, default="Public profile")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["site"], name="unique_public_profile_config_per_site"
            ),
        ]
        verbose_name = "site public profile config"

    def __str__(self) -> str:
        return f"{self.site.domain}: {self.display_name}"


class City(models.Model):
    """A town or city from GeoNames. Reference data that every site shares, so it
    is not site-aware."""

    geonames_id = models.PositiveIntegerField(primary_key=True)
    name = models.CharField(max_length=200)
    ascii_name = models.CharField(max_length=200)
    #: The province or state. GeoNames has none for some cities.
    region = models.CharField(max_length=200, blank=True)
    country_code = models.CharField(max_length=2)
    population = models.PositiveIntegerField()

    class Meta:
        verbose_name_plural = "cities"
        indexes = [
            models.Index(
                fields=["country_code", "-population"],
                name="city_country_population_idx",
            ),
        ]

    def __str__(self) -> str:
        return self.label

    @property
    def label(self) -> str:
        """The name and region, which tells towns of the same name apart."""
        return ", ".join(part for part in (self.name, self.region) if part)


class PublicProfileQuerySet(models.QuerySet["PublicProfile"]):
    def public(self) -> PublicProfileQuerySet:
        """Profiles anyone may open."""
        # Scoped by the profile's own site, not the request's, so the answer is
        # the same wherever it is asked.
        enabled = SitePublicProfileConfig._base_manager.filter(
            site=OuterRef("site"), enabled=True
        )
        has_name = Q(user__first_name__regex=r"\S") | Q(user__last_name__regex=r"\S")
        return self.filter(has_name, Exists(enabled), is_on=True, user__is_active=True)

    def for_user(self, user: User) -> PublicProfile:
        """The user's profile, made switched off when they have none."""
        profile, _ = self.get_or_create(user=user)
        return profile


class PublicProfile(SiteAwareModel, TimestampedModel):
    """What one user publishes about themselves on one site."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="public_profile",
    )
    is_on = models.BooleanField(default=False)
    blurb = models.TextField(blank=True, validators=[MaxLengthValidator(1000)])
    open_to_work = models.BooleanField(default=False)
    #: A two-letter code from the bundled country list.
    country = models.CharField(max_length=2, blank=True)
    #: The province or state, by the name `City.region` gives it.
    region = models.CharField(max_length=200, blank=True)
    #: A city of `country`, and of `region` when both are set.
    city = models.ForeignKey(
        City,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="public_profiles",
    )
    willing_to_move = models.BooleanField(default=False)
    linkedin_url = models.URLField(max_length=500, blank=True)
    github_url = models.URLField(max_length=500, blank=True)
    x_url = models.URLField(max_length=500, blank=True)
    facebook_url = models.URLField(max_length=500, blank=True)
    instagram_url = models.URLField(max_length=500, blank=True)
    website_url = models.URLField(max_length=500, blank=True)

    objects = SiteAwareManager.from_queryset(PublicProfileQuerySet)()

    def __str__(self) -> str:
        return f"Public profile of user {self.user_id}"

    @property
    def public_name(self) -> str:
        """The name the public page shows, empty when the user has none."""
        # No email is passed, so the name can never fall back to the address.
        return display_name_for(self.user.first_name, self.user.last_name, "")


class ProfileHandle(SiteAwareModel):
    """The end of a public profile's address. A handle that is no longer current
    stays reserved for its profile."""

    profile = models.ForeignKey(
        PublicProfile, on_delete=models.CASCADE, related_name="handles"
    )
    #: Stored in lower case.
    handle = models.CharField(max_length=30)
    is_current = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["site", "handle"], name="unique_profile_handle_per_site"
            ),
            models.UniqueConstraint(
                fields=["profile"],
                condition=Q(is_current=True),
                name="unique_current_handle_per_profile",
            ),
        ]

    def __str__(self) -> str:
        return self.handle


_CONSENT_APPEND_ONLY_MESSAGE = (
    "PublicProfileConsent is append-only: an accepted consent cannot be changed"
)


class PublicProfileConsentQuerySet(models.QuerySet["PublicProfileConsent"]):
    """`delete()` stays so the cascade from the user works; every call that
    would change a stored row raises."""

    def update(self, **kwargs: object) -> int:
        raise ValueError(_CONSENT_APPEND_ONLY_MESSAGE)

    def bulk_update(self, *args: object, **kwargs: object) -> int:
        raise ValueError(_CONSENT_APPEND_ONLY_MESSAGE)


class PublicProfileConsent(SiteAwareModel):
    """What a learner accepted when they switched their page on."""

    profile = models.ForeignKey(
        PublicProfile, on_delete=models.CASCADE, related_name="consents"
    )
    #: Exactly as shown, the site's name for the feature included.
    text = models.TextField()
    consented_at = models.DateTimeField(auto_now_add=True)

    objects = SiteAwareManager.from_queryset(PublicProfileConsentQuerySet)()

    def save(self, *args: object, **kwargs: object) -> None:
        # The UUID pk is set before the first save, so `_state.adding` is what
        # tells a first save from a second.
        if self.pk is not None and self._state.adding is False:
            raise ValueError(_CONSENT_APPEND_ONLY_MESSAGE)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"Consent of profile {self.profile_id} at {self.consented_at}"


class WorkExperienceQuerySet(models.QuerySet["WorkExperience"]):
    def in_order(self) -> WorkExperienceQuerySet:
        """Current jobs first, latest start first, then ended ones by latest end
        and latest start."""
        return self.order_by(
            F("ended_on").desc(nulls_first=True), "-started_on", "-created_at"
        )


class WorkExperience(SiteAwareModel, TimestampedModel):
    """A job, internship or volunteer role listed on a public profile."""

    profile = models.ForeignKey(
        PublicProfile, on_delete=models.CASCADE, related_name="work_experience"
    )
    job_title = models.CharField(max_length=200)
    #: Empty for self-employed work.
    organisation_name = models.CharField(max_length=200, blank=True)
    #: Only the month and year mean anything: both dates are the first of a month.
    started_on = models.DateField()
    #: Empty while the person still works there.
    ended_on = models.DateField(null=True, blank=True)
    description = models.TextField(blank=True, validators=[MaxLengthValidator(1000)])

    objects = SiteAwareManager.from_queryset(WorkExperienceQuerySet)()

    class Meta:
        verbose_name_plural = "work experience"

    def __str__(self) -> str:
        return f"{self.job_title}, {self.organisation_label}"

    @property
    def organisation_label(self) -> str:
        """What shows where the organisation's name goes."""
        return self.organisation_name or "Self-employed"

    @property
    def period(self) -> str:
        """The months worked, such as "Mar 2025 to now"."""
        end = date_format(self.ended_on, "M Y") if self.ended_on else "now"
        return f"{date_format(self.started_on, 'M Y')} to {end}"


class ProfileLinkQuerySet(models.QuerySet["ProfileLink"]):
    def in_order(self) -> ProfileLinkQuerySet:
        """Oldest first, the order they were added."""
        return self.order_by("created_at", "pk")


class ProfileLink(SiteAwareModel, TimestampedModel):
    """A link on a public profile with a label and address the person makes up."""

    profile = models.ForeignKey(
        PublicProfile, on_delete=models.CASCADE, related_name="other_links"
    )
    label = models.CharField(max_length=50)
    url = models.URLField(max_length=500)

    objects = SiteAwareManager.from_queryset(ProfileLinkQuerySet)()

    def __str__(self) -> str:
        return self.label
