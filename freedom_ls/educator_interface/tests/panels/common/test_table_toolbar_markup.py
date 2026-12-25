"""The controls of the cohort table's toolbar."""

from __future__ import annotations

from typing import cast
from urllib.parse import parse_qs, urlsplit

import lxml.html
import pytest

from django.contrib.sites.models import Site
from django.test import Client

from freedom_ls.educator_interface.tests.helpers import _interface_url
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation


@pytest.fixture
def toolbar_organisation(mock_site_context: Site) -> Organisation:
    organisation = OrganisationFactory()
    CohortFactory(organisation=organisation)
    return cast(Organisation, organisation)


def _toolbar(
    staff_client: Client, organisation: Organisation, query: str
) -> lxml.html.HtmlElement:
    html = staff_client.get(
        _interface_url(organisation.slug, "cohorts") + query
    ).content.decode()
    (search_form,) = lxml.html.fromstring(html).cssselect("form#cohorts-search")
    return search_form.getparent()


def _query_values(
    toolbar: lxml.html.HtmlElement, selector: str, parameter: str
) -> list[list[str]]:
    """The values of `parameter` in the address of each link matching `selector`."""
    return [
        parse_qs(urlsplit(link.get("href")).query).get(parameter, [])
        for link in toolbar.cssselect(selector)
    ]


def _offered_sorts(toolbar: lxml.html.HtmlElement) -> set[str]:
    return {
        value.lstrip("-")
        for (value,) in _query_values(
            toolbar, "[role='menu'] a[role='menuitem']", "cohorts-sort"
        )
    }


@pytest.mark.django_db
def test_the_toolbar_offers_search_the_inactive_filter_and_the_column_sorts(
    staff_client: Client, toolbar_organisation: Organisation
) -> None:
    toolbar = _toolbar(staff_client, toolbar_organisation, "")

    assert toolbar.cssselect("#cohorts-search input[name='cohorts-q']")
    assert _query_values(toolbar, "a[data-filter-option]", "cohorts-inactive") == [
        ["1"]
    ]
    (checkbox,) = toolbar.cssselect("input[type='checkbox'][name='cohorts-inactive']")
    assert checkbox.get("checked") is None
    assert toolbar.cssselect("a[data-clear-filters]") == []
    assert _offered_sorts(toolbar) == {"name", "learner_count", "created_at"}


@pytest.mark.django_db
def test_an_applied_filter_is_checked_and_can_be_removed_keeping_the_sort(
    staff_client: Client, toolbar_organisation: Organisation
) -> None:
    toolbar = _toolbar(
        staff_client, toolbar_organisation, "?cohorts-inactive=1&cohorts-sort=name"
    )

    (checkbox,) = toolbar.cssselect("input[type='checkbox'][name='cohorts-inactive']")
    assert checkbox.get("checked") is not None
    assert _query_values(toolbar, "a[data-clear-filters]", "cohorts-inactive") == [[]]
    assert _query_values(toolbar, "a[data-clear-filters]", "cohorts-sort") == [["name"]]
