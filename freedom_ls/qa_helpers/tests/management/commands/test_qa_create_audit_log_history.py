"""A named organisation slug is looked up on the default seed site only."""

import djclick as click
import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command
from django.test import override_settings

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.qa_helpers.management.commands import qa_create_audit_log_history

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


def test_slug_shared_with_another_site_names_the_seed_sites_organisation() -> None:
    pinned = Site.objects.create(name="Pinned", domain="pinned.example.com")
    elsewhere = Site.objects.create(name="Elsewhere", domain="elsewhere.example.com")
    OrganisationFactory(site=elsewhere, slug="shared")
    seeded = OrganisationFactory(site=pinned, slug="shared")
    # An existing cohort makes the command stop right after picking the organisation.
    CohortFactory(
        site=pinned, organisation=seeded, name=qa_create_audit_log_history.COHORT_NAME
    )

    with (
        override_settings(FORCE_SITE_NAME="Pinned"),
        pytest.raises(click.ClickException, match="already exists in shared"),
    ):
        call_command("qa_create_audit_log_history", organisation_slug="shared")
