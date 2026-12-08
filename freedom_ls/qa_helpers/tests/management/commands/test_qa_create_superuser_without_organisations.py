"""The empty-site seed deletes organisations, so it must stay inside its own site."""

from __future__ import annotations

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.accounts.models import User
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation

pytestmark = [pytest.mark.fls_internal, pytest.mark.dev_tooling]

EMPTY_SITE_NAME = "QAEmptySite"
EMAIL = "qa.empty.site.superuser@example.com"


@pytest.mark.django_db
def test_empty_site_holds_no_organisation_and_other_sites_keep_theirs(
    mock_site_context: Site,
) -> None:
    other = OrganisationFactory(name="Elsewhere")

    call_command("qa_create_superuser_without_organisations")

    empty_site = Site.objects.get(name=EMPTY_SITE_NAME)
    assert not Organisation._base_manager.filter(site=empty_site).exists()
    assert Organisation._base_manager.filter(pk=other.pk).exists()


@pytest.mark.django_db
def test_rerun_resets_a_superuser_on_the_empty_site(
    mock_site_context: Site,
) -> None:
    call_command("qa_create_superuser_without_organisations")
    user = User._base_manager.get(email=EMAIL)
    user.is_superuser = False
    user.save()

    call_command("qa_create_superuser_without_organisations")

    user.refresh_from_db()
    assert user.is_superuser
    assert user.site.name == EMPTY_SITE_NAME
    assert not Organisation._base_manager.filter(site=user.site).exists()
