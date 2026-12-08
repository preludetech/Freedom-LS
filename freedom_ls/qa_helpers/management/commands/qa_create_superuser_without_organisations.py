"""Create a superuser on a site that has no organisations.

Gets or creates the ``QAEmptySite`` site, deletes every organisation on it and
creates (or resets) a login-ready superuser there, with a verified primary
email and the site's terms and privacy consents. This is the state behind the
"No organisations yet" landing, where a superuser can create the first
organisation.

The site is never saved again after the delete, because the ``Site`` post-save
receiver would recreate the default organisation.

Everything runs inside ``_pin_current_site`` and ``_site_context``, so the
site-aware manager filters to ``QAEmptySite`` and the delete cannot reach
another site's organisations.

To browse it, start the dev server with ``FORCE_SITE_NAME=QAEmptySite``.

Idempotent.

Usage:
    uv run python manage.py qa_create_superuser_without_organisations
    FORCE_SITE_NAME=QAEmptySite uv run python manage.py runserver
"""

from __future__ import annotations

from typing import cast

import djclick as click
from allauth.account.models import EmailAddress

from django.contrib.sites.models import Site
from django.db import transaction

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_create_single_org_educator import (
    PASSWORD,
    _ensure_consents,
)

SITE_NAME = "QAEmptySite"


def _ensure_superuser(
    site: Site, email: str, first: str, last: str, password: str
) -> User:
    user: User | None = User.objects.filter(email=email).first()
    if user is None:
        user = cast(
            User,
            UserFactory(
                email=email,
                first_name=first,
                last_name=last,
                password=password,
                site=site,
                is_staff=True,
                is_superuser=True,
            ),
        )
    else:
        user.first_name, user.last_name = first, last
        user.is_active = True
        user.is_staff = True
        user.is_superuser = True
        user.set_password(password)
        user.save()
    EmailAddress.objects.update_or_create(
        user=user, email=email, defaults={"verified": True, "primary": True}
    )
    return user


@click.command()
@click.option("--site", "site_name", default=SITE_NAME, show_default=True)
@click.option(
    "--email", default="qa.empty.site.superuser@example.com", show_default=True
)
@click.option("--first-name", default="Esme", show_default=True)
@click.option("--last-name", default="Vance", show_default=True)
@click.option("--password", default=PASSWORD, show_default=True)
def command(
    site_name: str, email: str, first_name: str, last_name: str, password: str
) -> None:
    site, _ = Site.objects.get_or_create(
        name=site_name, defaults={"domain": f"{site_name.lower()}.localhost"}
    )
    _pin_current_site(site)
    with _site_context(site), transaction.atomic():
        deleted, _ = Organisation.objects.all().delete()
        user = _ensure_superuser(site, email, first_name, last_name, password)
        consents = _ensure_consents(site, user)

    click.echo(f"Site: {site.name} ({site.domain})")
    click.echo(f"Organisations deleted (rows, with dependants): {deleted}")
    click.echo(f"Consents added: {consents or 'none (already present)'}")
    click.echo(f"Superuser: {email} / {password}")
    click.echo(f"Browse with: FORCE_SITE_NAME={site.name} python manage.py runserver")
