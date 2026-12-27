"""The cohort page: its tab set, header and overview: educator_interface/panels/cohort/instance_view.py."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

import lxml.html
import pytest

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.test import Client

from freedom_ls.educator_interface.events import COHORT_CHANGED
from freedom_ls.educator_interface.tests.helpers import (
    _add_member,
    _cohort_page,
    _get_document,
    _header_of,
    _interface_url,
    _organisation_admin_on,
    _site_admin_client,
    _title_edit_triggers,
)
from freedom_ls.educator_interface.tests.interface_walk import (
    WalkedPanel,
    walk_interface,
)
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.panel_triggers import trigger_url


@pytest.mark.django_db
def test_the_cohort_page_opens_on_its_overview_tab_under_a_bare_header(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    """Active is the default, the tabs already count learners and courses, and
    the state actions live in Settings, so the header is the name, Edit and
    the tabs."""
    cohort = CohortFactory(organisation=OrganisationFactory(), name="Evening group")
    _add_member(cohort)
    _add_member(cohort)

    document = _cohort_page(staff_client, cohort)

    (nav,) = document.cssselect("nav[aria-label='Cohort sections']")
    links = nav.cssselect("a")
    assert [link.get("href").rsplit("/", 1)[-1] for link in links] == [
        "overview",
        "learners",
        "courses",
        "report",
        "settings",
        "history",
    ]
    assert links[0].get("aria-current") == "page"
    assert links[1].get("aria-current") is None
    assert links[1].text_content().split()[-1] == "2"
    header = _header_of(document)
    assert not header.cssselect("[data-tone]")
    assert not header.cssselect("a[href*='/__tabs/learners'], dl")
    (button,) = header.cssselect(".btn")
    assert button.get("aria-label") == "Edit cohort name"
    # The header stats and tab counts stayed stale after a membership change
    # because nothing re-fetched them when the cohort-changed event fired.
    (refresher,) = document.cssselect("#instance-header [data-refresh-events]")
    assert refresher.get("data-refresh-events") == COHORT_CHANGED
    panels = [
        s.get("data-panel")
        for s in document.cssselect("[data-tab-set] section[data-panel]")
    ]
    assert panels[:3] == ["details", "completion", "attention"]
    refreshing = [
        section
        for section in document.cssselect("section[data-panel]")
        if f"{COHORT_CHANGED} from:body" in (section.get("hx-trigger") or "")
    ]
    assert len(refreshing) >= 2
    (details,) = document.cssselect("section[data-panel='details']")
    (detail_list,) = details.cssselect("dl")
    assert "Evening group" not in detail_list.text_content()
    assert not details.cssselect("footer")
    assert not details.cssselect("a[aria-haspopup='dialog'][hx-get]")


@pytest.mark.django_db
def test_the_learners_tab_count_excludes_a_removed_member(
    mock_site_context: Site, staff_client: Client
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    CohortMembershipFactory(
        cohort=cohort, learner=LearnerFactory(organisation=organisation)
    )
    CohortMembershipFactory(
        cohort=cohort,
        learner=LearnerFactory(organisation=organisation, is_active=False),
    )

    document = _get_document(
        staff_client, _interface_url(organisation.slug, f"cohorts/{cohort.pk}")
    )

    (nav,) = document.cssselect("nav[aria-label='Cohort sections']")
    assert nav.cssselect("a")[1].text_content().split()[-1] == "1"


@pytest.mark.django_db
@pytest.mark.parametrize("tab", ["", "/__tabs/settings"])
@pytest.mark.parametrize("role", ["site_admin", "organisation_admin"])
def test_the_header_offers_edit_beside_the_cohort_name_on_every_tab(
    mock_site_context: Site,
    logged_in_client: Callable[[AbstractBaseUser], Client],
    role: str,
    tab: str,
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    client = (
        _site_admin_client(mock_site_context, logged_in_client)
        if role == "site_admin"
        else logged_in_client(_organisation_admin_on(organisation))
    )
    page_url = _interface_url(organisation.slug, f"cohorts/{cohort.pk}")

    document = _get_document(client, f"{page_url}{tab}")

    (trigger,) = _title_edit_triggers(_header_of(document))
    assert trigger.get("aria-label") == "Edit cohort name"
    assert trigger_url(trigger) == f"{page_url}/__actions/edit"
    (nav,) = document.cssselect("nav[aria-label='Cohort sections']")
    assert any(a.get("href").endswith("/__tabs/settings") for a in nav.cssselect("a"))


@pytest.mark.django_db
def test_the_header_offers_a_cohort_viewer_no_edit(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    grantor = LearnerFactory(user__superuser=True).user
    educator = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(grantor, educator, "cohort_viewer", cohort)

    document = _cohort_page(logged_in_client(educator), cohort)

    assert _title_edit_triggers(_header_of(document)) == []


@pytest.mark.django_db
def test_an_inactive_cohorts_header_shows_the_inactive_badge_and_no_edit(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    cohort = CohortFactory(organisation=OrganisationFactory(), is_active=False)

    document = _cohort_page(staff_client, cohort)

    assert _title_edit_triggers(_header_of(document)) == []
    (heading,) = document.cssselect("#instance-title")
    header = heading.xpath("ancestor::*[contains(@class, 'justify-between')]")[0]
    assert header.cssselect("[data-tone='muted']")


@pytest.mark.django_db
def test_settings_tab_answers_404_for_a_cohort_viewer(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    grantor = LearnerFactory(user__superuser=True).user
    educator = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(grantor, educator, "cohort_viewer", cohort)

    response = logged_in_client(educator).get(
        _interface_url(organisation.slug, f"cohorts/{cohort.pk}/__tabs/settings")
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_a_header_refresh_gets_the_header_alone(
    mock_site_context: Site, staff_client: Client
) -> None:
    cohort = CohortFactory(organisation=OrganisationFactory())
    _add_member(cohort)

    response = staff_client.get(
        _interface_url(cohort.organisation.slug, f"cohorts/{cohort.pk}"),
        headers={"HX-Request": "true", "HX-Target": "instance-header"},
    )

    document = lxml.html.fromstring(response.content.decode())
    assert (
        document.get("id"),
        len(document.cssselect("[data-panel]")),
    ) == ("instance-header", 0)


@pytest.mark.django_db
def test_every_panel_under_the_cohort_page_refreshes_on_cohort_changed(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    cohort_paths = [
        item
        for item in walk_interface(organisation)
        if isinstance(item, WalkedPanel)
        and item.path.startswith("cohorts/")
        and "/__" in item.path
        and "/__actions/" not in item.path
    ]

    missing = [
        item.path
        for item in cohort_paths
        if COHORT_CHANGED not in item.panel.refresh_events
    ]

    assert cohort_paths
    assert missing == []
