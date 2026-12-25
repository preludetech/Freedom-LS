"""The learner page: educator_interface/panels/learner/instance_view.py.

Its title, header badge, tab set and where each action sits across the tabs.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import TYPE_CHECKING, cast

import lxml.html
import pytest

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.educator_interface.events import LEARNER_CHANGED
from freedom_ls.educator_interface.panels.learner.instance_view import (
    LearnerSettingsStack,
)
from freedom_ls.educator_interface.tests.helpers import (
    _add_member,
    _cohort_admin_on,
    _get_document,
    _header_of,
    _interface_url,
    _learner_page,
    _organisation_admin_on,
    _site_admin_client,
    _title_edit_triggers,
)
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_management.queries import LearnerStatus
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.panel_triggers import trigger_url

if TYPE_CHECKING:
    from pytest_django.fixtures import SettingsWrapper


def _action_names(panel: lxml.html.HtmlElement) -> list[str]:
    """The actions the panel's header triggers open."""
    return [
        trigger_url(trigger).split("/__actions/")[-1]
        for trigger in panel.cssselect("header [hx-get]")
    ]


@pytest.mark.django_db
def test_learner_detail_page_is_titled_with_the_learners_name_not_the_user_str(
    staff_client: Client,
):
    organisation = OrganisationFactory(name="Northside")
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="Ada",
        user__last_name="Lovelace",
        user__email="ada@example.com",
    )

    document = _get_document(
        staff_client, _interface_url(organisation.slug, f"learners/{learner.pk}")
    )

    (heading,) = document.cssselect("#instance-title")
    assert heading.text_content().strip() == "Ada Lovelace"
    assert str(learner) not in lxml.html.tostring(document, encoding="unicode")


@pytest.mark.django_db
def test_an_active_learner_header_has_no_badge_and_only_edit(staff_client: Client):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation, user__first_name="Ada")

    header = _header_of(
        _get_document(
            staff_client, _interface_url(organisation.slug, f"learners/{learner.pk}")
        )
    )

    assert not header.cssselect("[data-tone]")
    (button,) = header.cssselect(".btn")
    assert button.get("aria-label") == "Edit learner name"


@pytest.mark.django_db
@pytest.mark.parametrize("tab", ["", "/__tabs/courses", "/__tabs/settings"])
@pytest.mark.parametrize("role", ["site_admin", "organisation_admin"])
def test_the_header_offers_edit_beside_the_learner_name_on_every_tab(
    mock_site_context: Site,
    logged_in_client: Callable[[AbstractBaseUser], Client],
    role: str,
    tab: str,
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    client = (
        _site_admin_client(mock_site_context, logged_in_client)
        if role == "site_admin"
        else logged_in_client(_organisation_admin_on(organisation))
    )
    page_url = _interface_url(organisation.slug, f"learners/{learner.pk}")

    document = _get_document(client, f"{page_url}{tab}")

    (trigger,) = _title_edit_triggers(_header_of(document))
    assert trigger.get("aria-label") == "Edit learner name"
    assert trigger_url(trigger) == f"{page_url}/__actions/edit_name"


@pytest.mark.django_db
def test_an_organisation_admin_gets_no_edit_for_an_account_used_elsewhere(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation, user__first_name="Ada")
    LearnerFactory(user=learner.user, organisation=OrganisationFactory())
    client = logged_in_client(_organisation_admin_on(organisation))

    header = _header_of(
        _get_document(
            client, _interface_url(organisation.slug, f"learners/{learner.pk}")
        )
    )

    assert not header.cssselect(".btn")


@pytest.mark.django_db
def test_the_header_offers_a_cohort_admin_no_edit(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = _add_member(cohort)
    client = logged_in_client(_cohort_admin_on(organisation, cohort))

    header = _header_of(
        _get_document(
            client, _interface_url(organisation.slug, f"learners/{learner.pk}")
        )
    )

    assert not _title_edit_triggers(header)


@pytest.mark.django_db
def test_learner_settings_holds_the_account_panel_and_no_name_form(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    page_url = _interface_url(organisation.slug, f"learners/{learner.pk}")

    settings = _get_document(staff_client, f"{page_url}/__tabs/settings")

    panels = [
        section.get("data-panel")
        for section in settings.cssselect("[data-tab-set] section[data-panel]")
    ]
    assert panels == list(LearnerSettingsStack.children)
    assert panels[0] == "account"
    assert not settings.cssselect("form[hx-post$='/__actions/edit_name']")


@pytest.mark.django_db
def test_an_inactive_learner_header_shows_the_inactive_badge(staff_client: Client):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation, is_active=False)

    header = _header_of(
        _get_document(
            staff_client, _interface_url(organisation.slug, f"learners/{learner.pk}")
        )
    )

    (badge,) = header.cssselect("[data-tone]")
    assert badge.text_content().strip() == LearnerStatus.INACTIVE.label


@pytest.mark.django_db
def test_add_to_cohort_sits_in_the_learners_cohorts_panel_header(staff_client: Client):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    page_url = _interface_url(organisation.slug, f"learners/{learner.pk}")

    document = _get_document(staff_client, page_url)

    (panel,) = document.cssselect("section[data-panel='cohorts']")
    assert _action_names(panel) == ["add_to_cohort"]
    assert panel.cssselect("footer .btn") == []


@pytest.mark.django_db
def test_the_learners_cohorts_table_shows_as_cards_when_its_panel_is_narrow(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(
        cohort=CohortFactory(organisation=organisation), learner=learner
    )
    page_url = _interface_url(organisation.slug, f"learners/{learner.pk}")

    document = _get_document(staff_client, page_url)

    (panel,) = document.cssselect("section[data-panel='cohorts']")
    (wrapper,) = panel.cssselect("[data-table-layout]")
    (region,) = wrapper.cssselect("[role='region']")
    (cards,) = wrapper.xpath("./ul")
    assert "@container" in wrapper.get("class", "").split()
    assert "@min-[58rem]:block" in region.get("class", "").split()
    assert "@min-[58rem]:hidden" in cards.get("class", "").split()


@pytest.mark.django_db
def test_a_cohort_admin_gets_the_cohort_and_course_actions_but_no_settings_tab(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = _add_member(cohort)
    grantor = LearnerFactory(user__superuser=True).user
    educator = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(grantor, educator, "cohort_admin", cohort)
    client = logged_in_client(educator)
    page_url = _interface_url(organisation.slug, f"learners/{learner.pk}")

    overview = _get_document(client, page_url)
    courses = _get_document(client, f"{page_url}/__tabs/courses")

    (cohorts_panel,) = overview.cssselect("section[data-panel='cohorts']")
    assert _action_names(cohorts_panel) == ["add_to_cohort"]
    (courses_panel,) = courses.cssselect("section[data-panel='courses']")
    assert _action_names(courses_panel) == ["register_for_course"]
    assert not overview.cssselect("a[href$='/__tabs/settings']")


@pytest.mark.django_db
def test_the_learner_settings_tab_is_hidden_from_a_cohort_viewer(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = _add_member(cohort)
    grantor = LearnerFactory(user__superuser=True).user
    educator = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(grantor, educator, "cohort_viewer", cohort)
    page_url = _interface_url(organisation.slug, f"learners/{learner.pk}")
    client = logged_in_client(educator)

    document = _get_document(client, page_url)

    (nav,) = document.cssselect("nav[aria-label='Learner sections']")
    assert not nav.cssselect("a[href$='/__tabs/settings']")
    assert client.get(f"{page_url}/__tabs/settings").status_code == 404


@pytest.mark.django_db
def test_the_learner_header_refreshes_on_learner_changed(staff_client: Client):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)

    document = _get_document(
        staff_client, _interface_url(organisation.slug, f"learners/{learner.pk}")
    )

    (refresher,) = document.cssselect("#instance-header [data-refresh-events]")
    assert refresher.get("data-refresh-events") == LEARNER_CHANGED


@pytest.mark.django_db
@pytest.mark.usefixtures("_messaging_on")
def test_the_learner_page_has_overview_courses_messages_and_history_tabs(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())

    document = _learner_page(staff_client, learner)

    (nav,) = document.cssselect("nav[aria-label='Learner sections']")
    links = nav.cssselect("a")
    assert [link.get("href").rsplit("/", 1)[-1] for link in links] == [
        "overview",
        "courses",
        "messages",
        "settings",
        "history",
    ]


@pytest.mark.django_db
def test_the_learner_page_has_no_messages_tab_when_messaging_is_off(
    staff_client: Client, settings: SettingsWrapper
):
    settings.MESSAGING_ENABLED = False
    learner = LearnerFactory(organisation=OrganisationFactory())

    document = _learner_page(staff_client, learner)

    (nav,) = document.cssselect("nav[aria-label='Learner sections']")
    links = nav.cssselect("a")
    assert [link.get("href").rsplit("/", 1)[-1] for link in links] == [
        "overview",
        "courses",
        "settings",
        "history",
    ]


@pytest.mark.django_db
def test_the_learner_page_opens_on_the_overview_tab(staff_client: Client):
    learner = LearnerFactory(organisation=OrganisationFactory())

    document = _learner_page(staff_client, learner)

    (nav,) = document.cssselect("nav[aria-label='Learner sections']")
    (active,) = [a for a in nav.cssselect("a") if a.get("aria-current") == "page"]
    assert active.get("href").endswith("/__tabs/overview")


@pytest.mark.django_db
def test_the_learner_header_carries_the_email_subtitle_and_no_active_badge(
    staff_client: Client,
):
    learner = LearnerFactory(
        organisation=OrganisationFactory(), user__email="ada@example.com"
    )

    document = _learner_page(staff_client, learner)

    (title,) = document.cssselect("#instance-title")
    header = title.xpath("ancestor::div[contains(@class, 'justify-between')][1]")[0]
    assert not header.cssselect("[data-tone]")
    assert "ada@example.com" in header.text_content()


@pytest.mark.django_db
def test_the_learner_details_card_leaves_the_name_and_email_to_the_header(
    staff_client: Client,
) -> None:
    learner = LearnerFactory(
        organisation=OrganisationFactory(),
        user__first_name="Ada",
        user__email="ada@example.com",
    )

    document = _learner_page(staff_client, learner, "overview")

    (details,) = document.cssselect("section[data-panel='details'] dl")
    assert "Ada" not in details.text_content()
    assert "ada@example.com" not in details.text_content()


@pytest.mark.django_db
def test_the_learner_overview_last_active_row_shows_the_date(
    staff_client: Client,
) -> None:
    learner = LearnerFactory(
        organisation=OrganisationFactory(),
        user=UserFactory(last_active=datetime(2026, 3, 4, 15, 30, tzinfo=UTC)),
    )

    document = _learner_page(staff_client, learner, "overview")

    (value,) = document.xpath(
        "//dt[normalize-space()='Last active']/following-sibling::dd[1]"
    )
    assert value.text_content().strip() == "4 Mar 2026"


@pytest.mark.django_db
def test_the_learner_overview_last_active_row_reads_never_without_activity(
    staff_client: Client,
) -> None:
    learner = LearnerFactory(
        organisation=OrganisationFactory(), user=UserFactory(last_active=None)
    )

    document = _learner_page(staff_client, learner, "overview")

    (value,) = document.xpath(
        "//dt[normalize-space()='Last active']/following-sibling::dd[1]"
    )
    assert value.text_content().strip() == "Never"
