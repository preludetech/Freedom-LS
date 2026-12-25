"""A bulk-action run opens only on the site it was started on.

`BulkActionRun.objects` filters by no site, so the request that shows a run has
to name one itself.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from panel_framework.models import BulkActionRun, RunStatus

from django.contrib.sites.models import Site
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.factories import SiteFactory


@pytest.fixture
def educator(organisation: Organisation) -> User:
    user: User = UserFactory(staff=True)
    assign_object_role(user, organisation, "organisation_admin")
    return user


def _finished_run_on(
    site: Site, organisation: Organisation, educator: User
) -> BulkActionRun:
    return BulkActionRun.objects.create(
        site=site,
        scope=organisation,
        requested_by=educator,
        table_key="learners",
        action_name="deactivate",
        status=RunStatus.DONE,
    )


def _run_url(organisation: Organisation, run: BulkActionRun) -> str:
    return reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": organisation.slug,
            "path_string": f"learners/__runs/{run.pk}",
        },
    )


@pytest.mark.django_db
def test_a_bulk_run_of_the_requests_site_opens(
    mock_site_context: Site,
    organisation: Organisation,
    educator: User,
    logged_in_client: Callable[[User], Client],
) -> None:
    run = _finished_run_on(mock_site_context, organisation, educator)

    response = logged_in_client(educator).get(_run_url(organisation, run))

    assert response.status_code == 200


@pytest.mark.django_db
def test_a_bulk_run_of_another_site_404s(
    organisation: Organisation,
    educator: User,
    logged_in_client: Callable[[User], Client],
) -> None:
    run = _finished_run_on(SiteFactory(), organisation, educator)

    response = logged_in_client(educator).get(_run_url(organisation, run))

    assert response.status_code == 404


def test_a_site_has_no_reverse_accessor_to_its_runs() -> None:
    assert not hasattr(Site, "bulkactionrun_set")
