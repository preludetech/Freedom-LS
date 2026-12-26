"""Factories for public_profiles models."""

from datetime import date

import factory

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.public_profiles.models import (
    City,
    ProfileHandle,
    ProfileLink,
    PublicProfile,
    PublicProfileConsent,
    SitePublicProfileConfig,
    WorkExperience,
)
from freedom_ls.site_aware_models.factories import SiteAwareFactory


class SitePublicProfileConfigFactory(SiteAwareFactory):
    class Meta:
        model = SitePublicProfileConfig


class CityFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = City

    geonames_id = factory.Sequence(lambda n: n + 1)
    name = factory.Faker("city")
    ascii_name = factory.SelfAttribute("name")
    region = factory.Faker("state")
    country_code = "ZA"
    population = 1000


class PublicProfileFactory(SiteAwareFactory):
    """A switched-off profile of a named user on the profile's own site."""

    class Meta:
        model = PublicProfile

    user = factory.SubFactory(
        UserFactory,
        site=factory.SelfAttribute("..site"),
        first_name=factory.Faker("first_name"),
        last_name=factory.Faker("last_name"),
    )


class ProfileHandleFactory(SiteAwareFactory):
    class Meta:
        model = ProfileHandle

    profile = factory.SubFactory(
        PublicProfileFactory, site=factory.SelfAttribute("..site")
    )
    handle = factory.Sequence(lambda n: f"handle-{n}")
    is_current = True


class PublicProfileConsentFactory(SiteAwareFactory):
    class Meta:
        model = PublicProfileConsent

    profile = factory.SubFactory(
        PublicProfileFactory, site=factory.SelfAttribute("..site")
    )
    text = factory.Faker("paragraph")


class WorkExperienceFactory(SiteAwareFactory):
    """A job that has ended."""

    class Meta:
        model = WorkExperience

    profile = factory.SubFactory(
        PublicProfileFactory, site=factory.SelfAttribute("..site")
    )
    job_title = factory.Faker("job")
    organisation_name = factory.Faker("company")
    started_on = date(2022, 1, 1)
    ended_on = date(2024, 6, 1)
    description = factory.Faker("paragraph")


class ProfileLinkFactory(SiteAwareFactory):
    class Meta:
        model = ProfileLink

    profile = factory.SubFactory(
        PublicProfileFactory, site=factory.SelfAttribute("..site")
    )
    label = factory.Faker("word")
    url = factory.Faker("url")
