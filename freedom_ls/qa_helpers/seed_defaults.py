from collections.abc import Callable
from typing import TypeVar

import djclick as click

from django.contrib.sites.models import Site

from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.site_aware_models.config import config

F = TypeVar("F", bound=Callable[..., object])

FALLBACK_SEED_SITE_NAME = "DemoDev"
# What --help prints for a site default: the value is only known when the command runs.
SEED_SITE_DEFAULT_LABEL = "FORCE_SITE_NAME, else DemoDev"
SEED_ORGANISATION_DEFAULT_LABEL = "the site's default organisation"


def default_seed_site_name() -> str:
    """The site a seed writes to when none is named.

    A concrete project pins its dev site with FORCE_SITE_NAME; following it lets an
    inherited seed run on that site with no argument. Read on every call, so a
    command picks up the setting it runs under.
    """
    return config.FORCE_SITE_NAME or FALLBACK_SEED_SITE_NAME


def seed_site_name_option(
    *param_decls: str, help: str = "Site to seed."
) -> Callable[[F], F]:
    """A site-name option whose default is read when the command runs."""
    decorator: Callable[[F], F] = click.option(
        *(param_decls or ("--site-name",)),
        default=default_seed_site_name,
        show_default=SEED_SITE_DEFAULT_LABEL,
        help=help,
    )
    return decorator


def seed_site_name_argument() -> Callable[[F], F]:
    """The positional SITE_NAME argument, defaulting the same way."""
    decorator: Callable[[F], F] = click.argument(
        "site_name", default=default_seed_site_name
    )
    return decorator


def seed_organisation(site: Site, slug: str | None) -> Organisation:
    """The organisation a seed writes to: the named one, else the site's default.

    A project's dev site has its own default organisation, so a fixed slug would
    miss it. _base_manager because the caller has already resolved the site.
    """
    if slug is None:
        return get_default_organisation(site)
    return Organisation._base_manager.get(site=site, slug=slug)


def default_seed_site() -> Site:
    """The Site default_seed_site_name() names, for a seed with no site option."""
    return Site.objects.get(name=default_seed_site_name())
