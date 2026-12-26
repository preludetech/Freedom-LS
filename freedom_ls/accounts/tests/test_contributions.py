"""A section another app adds to the account area."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from panel_framework.views import ObjectViewConfig

from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest
from django.test import RequestFactory
from django.urls import ResolverMatch, reverse

from freedom_ls.accounts.contributions import contribute_section
from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.sidebar import (
    SIDEBAR_ENTRIES,
    CurrentSidebarEntry,
    SidebarEntry,
    sidebar_entries,
)
from freedom_ls.accounts.views import ACCOUNT_AREA_NAV


class StandInSection(ObjectViewConfig):
    url_name = "stand-in"
    menu_label = "Stand-in"


class UnavailableSection(StandInSection):
    url_name = "unavailable"

    @classmethod
    def is_available(cls, request: HttpRequest) -> bool:
        return False


def _label(request: HttpRequest) -> str:
    return f"Stand-in for {request.GET.get('who', 'nobody')}"


@pytest.fixture(autouse=True)
def restored_lists() -> Iterator[None]:
    sections = list(ACCOUNT_AREA_NAV[0].sections)
    entries = list(SIDEBAR_ENTRIES)
    yield
    ACCOUNT_AREA_NAV[0].sections[:] = sections
    SIDEBAR_ENTRIES[:] = entries


def _request_at(
    rf: RequestFactory, path_string: str, query: dict[str, str] | None = None
) -> HttpRequest:
    request = rf.get("/", query or {})
    request.resolver_match = ResolverMatch(
        lambda request: None,
        (),
        {"path_string": path_string},
        url_name="account_profile",
        app_names=["accounts"],
        namespaces=["accounts"],
    )
    return request


def _url(path_string: str) -> str:
    return reverse("accounts:account_profile", kwargs={"path_string": path_string})


def test_a_contributed_section_joins_the_nav_and_the_sidebar_before_other_pages(rf):
    SIDEBAR_ENTRIES.append(SidebarEntry("Log in", "account_login"))

    contribute_section(StandInSection, label=_label)

    assert ACCOUNT_AREA_NAV[0].sections[-1] is StandInSection
    urls = [entry.url for entry in sidebar_entries(_request_at(rf, ""))]
    assert urls[-2:] == [_url("stand-in"), reverse("account_login")]


def test_another_section_with_a_url_name_already_there_is_refused():
    class Clash(StandInSection):
        pass

    contribute_section(StandInSection, label=_label)

    with pytest.raises(ImproperlyConfigured):
        contribute_section(Clash, label=_label)


def test_contributing_a_section_again_adds_nothing(rf):
    contribute_section(StandInSection, label=_label)
    entries = sidebar_entries(_request_at(rf, ""))

    contribute_section(StandInSection, label=_label)

    assert ACCOUNT_AREA_NAV[0].sections.count(StandInSection) == 1
    assert sidebar_entries(_request_at(rf, "")) == entries


def test_the_label_is_worked_out_for_each_request(rf):
    contribute_section(StandInSection, label=_label)

    labels = [
        sidebar_entries(_request_at(rf, "", {"who": who}))[-1].label
        for who in ("ada", "grace")
    ]

    assert labels == ["Stand-in for ada", "Stand-in for grace"]


def test_only_the_open_section_is_current(rf):
    contribute_section(StandInSection, label=_label)

    entries = sidebar_entries(_request_at(rf, "stand-in/__panels/about"))

    assert [entry for entry in entries if entry.is_current] == [
        CurrentSidebarEntry("Stand-in for nobody", _url("stand-in"), True)
    ]


@pytest.mark.django_db
def test_an_unavailable_section_has_no_entry_and_its_path_is_a_404(
    mock_site_context, rf, client
):
    contribute_section(UnavailableSection, label=_label)
    client.force_login(UserFactory())

    urls = [entry.url for entry in sidebar_entries(_request_at(rf, ""))]
    response = client.get(_url("unavailable"))

    assert _url("unavailable") not in urls
    assert response.status_code == 404
