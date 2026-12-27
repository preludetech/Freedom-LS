"""Contributing a panel to the organisation settings page."""

from __future__ import annotations

from collections.abc import Iterator

import lxml.html
import pytest
from panel_framework.actions import ModalPanelAction, PanelAction
from panel_framework.panels import Panel

from django.contrib.sites.models import Site
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest
from django.test import Client

from freedom_ls.educator_interface.contributions import (
    COHORT_REGISTRATION_ROW_ACTIONS,
    LEARNER_COURSE_REGISTRATION_ACTIONS,
    contribute_panel,
)
from freedom_ls.educator_interface.panels.organisation_settings.instance_view import (
    OrganisationSettingsStack,
)
from freedom_ls.educator_interface.tests.helpers import _interface_url
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
)
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.panel_triggers import trigger_url


class _VisibleStubPanel(Panel):
    title = "Stub contribution"


class _HiddenStubPanel(_VisibleStubPanel):
    title = "Hidden contribution"

    def has_permission(self, request: HttpRequest) -> bool:
        return False


@pytest.fixture
def restore_children() -> Iterator[None]:
    saved = dict(OrganisationSettingsStack.children)
    yield
    OrganisationSettingsStack.children.clear()
    OrganisationSettingsStack.children.update(saved)


def _panel_names(html: str) -> set[str]:
    document = lxml.html.fromstring(html)
    return {e.get("data-panel") for e in document.cssselect("[data-panel]")}


def _page(client: Client, organisation: Organisation, suffix: str = "") -> str:
    response = client.get(
        _interface_url(organisation.slug, f"organisation-settings{suffix}")
    )
    assert response.status_code == 200
    return response.content.decode()


@pytest.fixture
def nothing_contributed(restore_children: None) -> None:
    OrganisationSettingsStack.children.clear()


@pytest.mark.django_db
@pytest.mark.usefixtures("nothing_contributed")
def test_with_nothing_contributed_the_page_has_only_the_profile_tab(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    html = _page(staff_client, organisation)

    assert {"logos", "about"} <= _panel_names(html)
    assert "__tabs/settings" not in html
    response = staff_client.get(
        _interface_url(organisation.slug, "organisation-settings/__tabs/settings")
    )
    assert response.status_code == 404


@pytest.mark.django_db
@pytest.mark.usefixtures("nothing_contributed")
def test_a_contributed_panel_renders_on_the_settings_tab(
    mock_site_context: Site, staff_client: Client
) -> None:
    contribute_panel(OrganisationSettingsStack, "stub", _VisibleStubPanel)
    organisation = OrganisationFactory()

    profile = _page(staff_client, organisation)
    settings = _page(staff_client, organisation, "/__tabs/settings")

    assert "Stub contribution" not in profile
    assert "Stub contribution" in settings
    assert "logos" in _panel_names(profile)
    assert "logos" not in _panel_names(settings)


@pytest.mark.django_db
@pytest.mark.usefixtures("restore_children")
def test_a_contributed_panel_is_addressed_by_its_name(
    mock_site_context: Site, staff_client: Client
) -> None:
    contribute_panel(OrganisationSettingsStack, "stub", _VisibleStubPanel)
    organisation = OrganisationFactory()

    response = staff_client.get(
        _interface_url(
            organisation.slug, "organisation-settings/__tabs/settings/__panels/stub"
        )
    )

    assert response.status_code == 200
    assert "stub" in _panel_names(response.content.decode())


@pytest.mark.django_db
@pytest.mark.usefixtures("restore_children")
def test_a_contributed_panel_hidden_by_its_own_has_permission_is_not_rendered(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    contribute_panel(OrganisationSettingsStack, "hidden", _HiddenStubPanel)
    organisation = OrganisationFactory()

    response = staff_client.get(
        _interface_url(
            organisation.slug, "organisation-settings/__tabs/settings/__panels/hidden"
        )
    )

    assert response.status_code == 404
    assert "Hidden contribution" not in _page(staff_client, organisation)


@pytest.mark.usefixtures("restore_children")
def test_a_clashing_name_raises_improperly_configured() -> None:
    contribute_panel(OrganisationSettingsStack, "stub", _VisibleStubPanel)
    with pytest.raises(ImproperlyConfigured):
        contribute_panel(OrganisationSettingsStack, "stub", _VisibleStubPanel)


class _StubRowAction(PanelAction):
    label = "Stub row action"
    action_name = "stub_row_action"
    renders_in_footer = False
    row_param = "registration"


class _StubPageAction(ModalPanelAction):
    label = "Stub page action"
    action_name = "stub_page_action"


@pytest.fixture
def row_actions() -> Iterator[None]:
    """Both contribution lists emptied, so only what a test contributes renders."""
    saved = (
        list(COHORT_REGISTRATION_ROW_ACTIONS),
        list(LEARNER_COURSE_REGISTRATION_ACTIONS),
    )
    COHORT_REGISTRATION_ROW_ACTIONS.clear()
    LEARNER_COURSE_REGISTRATION_ACTIONS.clear()
    yield
    COHORT_REGISTRATION_ROW_ACTIONS[:] = saved[0]
    LEARNER_COURSE_REGISTRATION_ACTIONS[:] = saved[1]


def _stub_triggers(html: str) -> list[lxml.html.HtmlElement]:
    return [
        button
        for button in lxml.html.fromstring(html).cssselect(
            "a[aria-haspopup='dialog'][hx-get]"
        )
        if "stub_row_action" in (trigger_url(button))
    ]


def _cohort_courses(client: Client, cohort: Cohort) -> str:
    organisation = cohort.organisation
    response = client.get(
        _interface_url(organisation.slug, f"cohorts/{cohort.pk}/__tabs/courses")
    )
    assert response.status_code == 200
    return response.content.decode()


def _course_page(client: Client, record: CourseProgress) -> str:
    response = client.get(
        _interface_url(record.learner.organisation.slug, f"learner-courses/{record.pk}")
    )
    assert response.status_code == 200
    return response.content.decode()


@pytest.mark.django_db
@pytest.mark.usefixtures("row_actions")
def test_with_nothing_contributed_only_the_hosts_own_actions_render(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    cohort = CohortFactory()
    CohortCourseRegistrationFactory(cohort=cohort, course__title="Algebra")
    record = CourseProgressFactory()

    cohort_html = _cohort_courses(staff_client, cohort)
    page_html = _course_page(staff_client, record)

    assert "Deactivate the Algebra registration" in cohort_html
    assert "__actions/restart_course" in page_html
    assert "Stub" not in cohort_html + page_html


@pytest.mark.django_db
@pytest.mark.usefixtures("row_actions")
def test_a_contributed_cohort_row_action_renders_per_active_row_naming_its_course(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    COHORT_REGISTRATION_ROW_ACTIONS.append(_StubRowAction)
    cohort = CohortFactory()
    first = CohortCourseRegistrationFactory(cohort=cohort, course__title="Algebra")
    second = CohortCourseRegistrationFactory(cohort=cohort, course__title="Biology")
    CohortCourseRegistrationFactory(
        cohort=cohort, course__title="Dormant", is_active=False
    )

    triggers = _stub_triggers(_cohort_courses(staff_client, cohort))

    assert {
        (str(t.get("aria-label")), str(trigger_url(t)).split("=")[-1])
        for t in triggers
        if t.get("aria-label")
    } == {
        ("Stub row action for Algebra", str(first.pk)),
        ("Stub row action for Biology", str(second.pk)),
    }


@pytest.mark.django_db
@pytest.mark.usefixtures("row_actions")
def test_a_contributed_action_renders_in_the_course_pages_registration_panel(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    LEARNER_COURSE_REGISTRATION_ACTIONS.append(_StubPageAction)
    record = CourseProgressFactory()

    document = lxml.html.fromstring(_course_page(staff_client, record))

    (panel,) = document.cssselect("section[data-panel='registration']")
    assert [
        str(trigger_url(t)).rsplit("/", 1)[-1]
        for t in panel.cssselect("a[aria-haspopup='dialog'][hx-get]")
    ] == ["restart_course", "stub_page_action", "deactivate_registration"]
