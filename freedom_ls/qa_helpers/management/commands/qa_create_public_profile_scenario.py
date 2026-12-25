"""Seed the users a public profile QA run signs in as, and enable the feature.

Every user is plain, active, has a verified primary email and the site's terms
and privacy consents, and logs in with its own email as the password.

* ``pp.learner@demodev.test``: an active learner with a name and no profile.
* ``pp.published@demodev.test``: a learner whose filled-in page is on at
  ``/p/pp-published/``, holding the old link ``pp-old-link``.
* ``pp.noname@demodev.test``: an active learner with no name.
* ``pp.former@demodev.test``: no ``Learner`` row; a page that was on and is off.
* ``pp.deactivated@demodev.test``: a deactivated learner with no profile.
* ``pp.outsider@demodev.test``: no ``Learner`` row and no profile.

Idempotent and additive: a row that already exists is reused and nothing is
deleted. Names, flags, passwords, the published page and whether each page is on
are written back on every run.

Usage:
    uv run python manage.py qa_create_public_profile_scenario
"""

from datetime import date
from typing import cast

import djclick as click
from allauth.account.models import EmailAddress

from django.contrib.sites.models import Site
from django.db import transaction

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.public_profiles import site_config
from freedom_ls.public_profiles.factories import (
    CityFactory,
    ProfileLinkFactory,
    SitePublicProfileConfigFactory,
    WorkExperienceFactory,
)
from freedom_ls.public_profiles.models import (
    City,
    ProfileLink,
    PublicProfile,
    SitePublicProfileConfig,
    WorkExperience,
)
from freedom_ls.public_profiles.publishing import (
    change_handle,
    consent_text,
    switch_off,
    switch_on,
)
from freedom_ls.qa_helpers.management.commands.qa_create_clean_applicant import (
    _get_site,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_create_single_org_educator import (
    _ensure_consents,
)
from freedom_ls.qa_helpers.seed_defaults import (
    default_seed_site_name,
    seed_organisation,
)

LEARNER_EMAIL = "pp.learner@demodev.test"
PUBLISHED_EMAIL = "pp.published@demodev.test"
NONAME_EMAIL = "pp.noname@demodev.test"
FORMER_EMAIL = "pp.former@demodev.test"
DEACTIVATED_EMAIL = "pp.deactivated@demodev.test"
OUTSIDER_EMAIL = "pp.outsider@demodev.test"

#: (first name, last name) of every user the seed makes.
PEOPLE_NAMES: dict[str, tuple[str, str]] = {
    LEARNER_EMAIL: ("Lerato", "Learner"),
    PUBLISHED_EMAIL: ("Pumla", "Published"),
    NONAME_EMAIL: ("", ""),
    FORMER_EMAIL: ("Farah", "Former"),
    DEACTIVATED_EMAIL: ("Dineo", "Deactivated"),
    OUTSIDER_EMAIL: ("Oscar", "Outsider"),
}

PUBLISHED_HANDLE = "pp-published"
OLD_HANDLE = "pp-old-link"
FORMER_HANDLE = "pp-former"

#: Stellenbosch's GeoNames id, so loading the city list updates this row and
#: adds no second one.
CITY_ID = 3361025

PUBLISHED_FIELDS: dict[str, object] = {
    "blurb": "I map water points for rural councils.\nLooking for survey work.",
    "open_to_work": True,
    "country": "ZA",
    "region": "Western Cape",
    "willing_to_move": True,
    "linkedin_url": "https://linkedin.com/in/pp-published",
    "github_url": "https://github.com/pp-published",
    "website_url": "https://example.com",
}

#: (job title, organisation, start, end, description); no organisation means
#: self-employed, and no end means current.
PUBLISHED_JOBS: tuple[tuple[str, str, date, date | None, str], ...] = (
    (
        "Survey assistant",
        "Karoo Mapping",
        date(2024, 3, 1),
        None,
        "Field surveys and data capture.",
    ),
    (
        "Volunteer tutor",
        "Town Library",
        date(2022, 1, 1),
        date(2023, 11, 1),
        "Maths help after school.",
    ),
    (
        "Freelance drafter",
        "",
        date(2020, 2, 1),
        date(2021, 12, 1),
        "Site plans for local builders.",
    ),
)


#: (label, address) of the published page's own links.
PUBLISHED_OTHER_LINKS: tuple[tuple[str, str], ...] = (
    ("Portfolio", "https://example.com/portfolio"),
    ("Flight videos", "https://example.com/videos"),
)


def _ensure_user(email: str, site: Site) -> User:
    """Get or create the user, then set name, flags, password, email and consents."""
    first_name, last_name = PEOPLE_NAMES[email]
    user = User._base_manager.filter(email=email).first()
    if user is None:
        user = cast(
            User,
            UserFactory(
                email=email, site=site, first_name=first_name, last_name=last_name
            ),
        )
    else:
        user.site = site
        user.first_name = first_name
        user.last_name = last_name
        user.is_active = True
        user.is_staff = False
        user.is_superuser = False
        user.set_password(email)
        user.save()
    EmailAddress.objects.update_or_create(
        user=user, email=email, defaults={"verified": True, "primary": True}
    )
    _ensure_consents(site, user)
    return user


def _ensure_enabled(site: Site) -> None:
    config = SitePublicProfileConfig._base_manager.filter(site=site).first()
    if config is None:
        SitePublicProfileConfigFactory(site=site, enabled=True)
    elif not config.enabled:
        config.enabled = True
        config.save(update_fields=["enabled", "updated_at"])


def _ensure_city() -> City:
    """The published page's city. A loaded row is never rewritten."""
    city = City.objects.filter(pk=CITY_ID).first()
    if city is None:
        city = cast(
            City,
            CityFactory(
                geonames_id=CITY_ID,
                name="Stellenbosch",
                region="Western Cape",
                country_code="ZA",
                population=96228,
            ),
        )
    return city


def _ensure_published_page(user: User, site: Site) -> None:
    profile = PublicProfile.objects.for_user(user)
    for field, value in PUBLISHED_FIELDS.items():
        setattr(profile, field, value)
    profile.city = _ensure_city()
    profile.save()
    for job_title, organisation_name, started_on, ended_on, text in PUBLISHED_JOBS:
        job = WorkExperience.objects.filter(
            profile=profile,
            job_title=job_title,
            organisation_name=organisation_name,
        ).first()
        if job is None:
            WorkExperienceFactory(
                site=site,
                profile=profile,
                job_title=job_title,
                organisation_name=organisation_name,
                started_on=started_on,
                ended_on=ended_on,
                description=text,
            )
        elif job.description != text:
            job.description = text
            job.save(update_fields=["description", "updated_at"])
    for label, url in PUBLISHED_OTHER_LINKS:
        if not ProfileLink.objects.filter(profile=profile, label=label).exists():
            ProfileLinkFactory(site=site, profile=profile, label=label, url=url)
    consent = consent_text(site_config.display_name(site))
    # Switching on at the old link and then changing it leaves that link held,
    # as it is for a learner who changes theirs.
    holds_old_link = profile.handles.filter(handle=OLD_HANDLE).exists()
    if not holds_old_link and not switch_on(profile, OLD_HANDLE, consent):
        change_handle(profile, OLD_HANDLE)
    switch_on(profile, PUBLISHED_HANDLE, consent)
    if not profile.handles.filter(handle=PUBLISHED_HANDLE, is_current=True).exists():
        change_handle(profile, PUBLISHED_HANDLE)


def _ensure_former_page(user: User, site: Site) -> None:
    profile = PublicProfile.objects.for_user(user)
    if not profile.consents.exists():
        switch_on(profile, FORMER_HANDLE, consent_text(site_config.display_name(site)))
        switch_off(profile)
    elif profile.is_on:
        switch_off(profile)


@click.command()
def command() -> None:
    """Create or top up the public profile users on the default seed site."""
    site = _get_site(default_seed_site_name())

    with _site_context(site), transaction.atomic():
        _ensure_enabled(site)
        organisation = seed_organisation(site, None)
        users = {email: _ensure_user(email, site) for email in PEOPLE_NAMES}
        for email, is_active in (
            (LEARNER_EMAIL, True),
            (PUBLISHED_EMAIL, True),
            (NONAME_EMAIL, True),
            (DEACTIVATED_EMAIL, False),
        ):
            LearnerFactory(
                user=users[email],
                organisation=organisation,
                site=organisation.site,
                is_active=is_active,
            )
        _ensure_published_page(users[PUBLISHED_EMAIL], site)
        _ensure_former_page(users[FORMER_EMAIL], site)

    click.secho(f"\nSite: {site.name} ({site.domain}) [id {site.pk}]", fg="cyan")
    click.secho("Password for every user = its email address", fg="cyan")
    for email, user in users.items():
        click.echo(f"  {email} (user pk {user.pk})")
    click.echo(f"Public page: /p/{PUBLISHED_HANDLE}/")
