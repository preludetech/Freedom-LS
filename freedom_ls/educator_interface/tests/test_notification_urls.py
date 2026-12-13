"""bulk_run_table_url links a bulk run's notification to the table it ran on."""

from __future__ import annotations

import pytest
from panel_framework.models import BulkActionRun

from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.educator_interface.notification_urls import (
    bulk_run_table_url,
    missed_deadlines_url,
)
from freedom_ls.learner_management.factories import CohortCourseRegistrationFactory
from freedom_ls.organisations.factories import OrganisationFactory


@pytest.mark.django_db
def test_bulk_run_table_url_is_the_runs_table(mock_site_context) -> None:
    organisation = OrganisationFactory()
    run = BulkActionRun.objects.create(
        site=organisation.site,
        scope=organisation,
        requested_by=UserFactory(),
        table_key="cohorts",
        action_name="deactivate",
    )

    assert bulk_run_table_url(run) == reverse(
        "educator_interface:interface",
        kwargs={"organisation_slug": organisation.slug, "path_string": "cohorts"},
    )


@pytest.mark.django_db
def test_a_run_whose_organisation_was_deleted_links_nowhere(mock_site_context) -> None:
    """Nothing cascades to a run, so its scope is gone rather than the run."""
    organisation = OrganisationFactory()
    run = BulkActionRun.objects.create(
        site=organisation.site,
        scope=organisation,
        requested_by=UserFactory(),
        table_key="cohorts",
        action_name="deactivate",
    )
    organisation.delete()

    run = BulkActionRun.objects.get(pk=run.pk)
    assert bulk_run_table_url(run) is None


@pytest.mark.django_db
def test_missed_deadlines_url_for_a_cohort_registration_is_the_cohort_page(
    mock_site_context,
) -> None:
    registration = CohortCourseRegistrationFactory()
    cohort = registration.cohort

    url = missed_deadlines_url(registration)

    assert url == reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": cohort.organisation.slug,
            "path_string": f"cohorts/{cohort.pk}",
        },
    )
