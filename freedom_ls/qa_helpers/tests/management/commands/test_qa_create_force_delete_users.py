"""The force-delete QA seed writes to the default seed site."""

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command
from django.test import override_settings

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands import qa_create_force_delete_users

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


class _SiteRequestedError(Exception):
    def __init__(self, name: str) -> None:
        self.name = name


def test_seeds_the_forced_site_when_one_is_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def stop_at_site_lookup(name: str) -> None:
        raise _SiteRequestedError(name)

    monkeypatch.setattr(qa_create_force_delete_users, "_get_site", stop_at_site_lookup)

    with (
        override_settings(FORCE_SITE_NAME="Pinned"),
        pytest.raises(_SiteRequestedError) as raised,
    ):
        call_command("qa_create_force_delete_users")

    assert raised.value.name == "Pinned"


def _landing_site() -> tuple[Site, Organisation]:
    site = Site.objects.create(name="Landing", domain="landing.example.com")
    return site, get_default_organisation(site)


def test_landing_report_says_educator_opens_on_home_when_it_sorts_first() -> None:
    site, home = _landing_site()
    OrganisationFactory(site=site, name="Zzz Last", slug="zzz-last")

    lines = qa_create_force_delete_users._landing_lines(site, home)

    text = "\n".join(line for line, _ in lines)
    assert f"/educator/ opens on {home.name} ({home.slug})" in text
    assert f"/educator/organisations/{home.slug}/" in text
    assert all(colour != "yellow" for _, colour in lines)


def test_landing_report_warns_when_another_organisation_sorts_first() -> None:
    site, home = _landing_site()
    OrganisationFactory(site=site, name="Aaa First", slug="aaa-first")

    lines = qa_create_force_delete_users._landing_lines(site, home)

    text = "\n".join(line for line, _ in lines)
    assert "/educator/ opens on Aaa First (aaa-first)" in text
    assert f"/educator/organisations/{home.slug}/" in text
    warnings = [line for line, colour in lines if colour == "yellow"]
    assert len(warnings) == 1
    assert home.name in warnings[0]
