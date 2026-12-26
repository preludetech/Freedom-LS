"""Give a learner the public profile section as it is on a first visit.

For the user manual's flow on publishing a public profile. Enables the feature
on the site under its default name, which the flow on turning it on changes, makes
sure the town the flow picks is in the city list, and deletes the learner's public
profile, which takes its links, work experience and consent records with it. The section makes a new, empty profile when the learner opens it.

Run it after the seed that creates the learner. Safe to re-run: every run ends
with no profile, so its links are free to take again.

Usage:
    uv run python manage.py qa_create_manual_public_profile DemoDev \
        --email refilwe.maseko@yourbrand.test
"""

import djclick as click

from django.db import transaction

from freedom_ls.accounts.models import User
from freedom_ls.public_profiles.models import PublicProfile, SitePublicProfileConfig
from freedom_ls.qa_helpers.management.commands.qa_create_clean_applicant import (
    _get_site,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_create_public_profile_scenario import (
    _ensure_city,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_argument


@click.command()
@seed_site_name_argument()
@click.option("--email", required=True, help="An existing learner on the site.")
def command(site_name: str, email: str) -> None:
    """Enable public profiles and clear one learner's profile."""
    site = _get_site(site_name)
    user = User._base_manager.filter(site=site, email=email).first()
    if user is None:
        raise click.ClickException(f"No user '{email}' on '{site.name}'.")

    with _site_context(site), transaction.atomic():
        SitePublicProfileConfig._base_manager.update_or_create(
            site=site,
            defaults={
                "enabled": True,
                "display_name": SitePublicProfileConfig().display_name,
            },
        )
        city = _ensure_city()
        deleted, _ = PublicProfile._base_manager.filter(user=user).delete()

    click.secho(f"Site: {site.name} ({site.domain})", fg="cyan", bold=True)
    click.echo(f"{email}: {deleted} public profile row(s) deleted")
    click.echo(f"City to search for: {city.label}")
