"""Contributing a panel to the organisation settings page."""

from __future__ import annotations

from collections.abc import Iterator

import lxml.html
import pytest
from panel_framework.actions import PanelAction
from panel_framework.panels import Panel

from django.contrib.sites.models import Site
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest
from django.test import Client

from freedom_ls.base.tests.panel_triggers import trigger_url
from freedom_ls.educator_interface.contributions import (
    COHORT_REGISTRATION_ROW_ACTIONS,
    LEARNER_REGISTRATION_ROW_ACTIONS,
    contribute_panel,
)
from freedom_ls.educator_interface.panels.organisation_settings.instance_view import (
    OrganisationSettingsStack,
)
from freedom_ls.educator_interface.tests.helpers import _interface_url
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Cohort, Learner
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation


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
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    html = _page(staff_client, organisation)

    assert "Logos" in html
    assert "About" in html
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
    assert "Logos" not in settings


@pytest.mark.django_db
@pytest.mark.usefixtures("restore_children")
def test_a_contributed_panel_is_addressed_by_its_name(staff_client: Client) -> None:
    contribute_panel(OrganisationSettingsStack, "stub", _VisibleStubPanel)
    organisation = OrganisationFactory()

    response = staff_client.get(
        _interface_url(
            organisation.slug, "organisation-settings/__tabs/settings/__panels/stub"
        )
    )

    assert response.status_code == 200


@pytest.mark.django_db
@pytest.mark.usefixtures("restore_children")
def test_a_contributed_panel_hidden_by_its_own_has_permission_is_not_rendered(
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


@pytest.fixture
def row_actions() -> Iterator[None]:
    """Both row-action lists emptied, so only what a test contributes renders."""
    saved = (
        list(COHORT_REGISTRATION_ROW_ACTIONS),
        list(LEARNER_REGISTRATION_ROW_ACTIONS),
    )
    COHORT_REGISTRATION_ROW_ACTIONS.clear()
    LEARNER_REGISTRATION_ROW_ACTIONS.clear()
    yield
    COHORT_REGISTRATION_ROW_ACTIONS[:] = saved[0]
    LEARNER_REGISTRATION_ROW_ACTIONS[:] = saved[1]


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


def _learner_courses(client: Client, learner: Learner) -> str:
    organisation = learner.organisation
    response = client.get(
        _interface_url(
            organisation.slug,
            f"learners/{learner.pk}/__tabs/courses/__panels/courses",
        )
    )
    assert response.status_code == 200
    return response.content.decode()


@pytest.mark.django_db
@pytest.mark.usefixtures("row_actions")
def test_with_nothing_contributed_both_courses_tables_render_only_their_own_actions(
    staff_client: Client,
) -> None:
    cohort = CohortFactory()
    CohortCourseRegistrationFactory(cohort=cohort, course__title="Algebra")
    learner = LearnerFactory()
    LearnerCourseRegistrationFactory(learner=learner, course__title="Biology")

    cohort_html = _cohort_courses(staff_client, cohort)
    learner_html = _learner_courses(staff_client, learner)

    assert "Deactivate the Algebra registration" in cohort_html
    assert "Restart Biology" in learner_html
    assert "Stub row action" not in cohort_html + learner_html


@pytest.mark.django_db
@pytest.mark.usefixtures("row_actions")
def test_a_contributed_cohort_row_action_renders_per_active_row_naming_its_course(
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
def test_a_contributed_learner_row_action_renders_only_on_current_individual_rows(
    staff_client: Client,
) -> None:
    LEARNER_REGISTRATION_ROW_ACTIONS.append(_StubRowAction)
    learner = LearnerFactory()
    current = LearnerCourseRegistrationFactory(learner=learner, course__title="Biology")
    inactive = LearnerCourseRegistrationFactory(
        learner=learner, course__title="Dormant", is_active=False
    )
    earlier = LearnerCourseRegistrationFactory(
        learner=learner,
        course__title="Earlier",
        superseded_at=current.registered_at,
    )

    html = _learner_courses(staff_client, learner)
    triggers = [t for t in _stub_triggers(html) if t.get("aria-label")]

    assert {t.get("aria-label") for t in triggers} == {"Stub row action for Biology"}
    assert all(str(current.pk) in str(trigger_url(t)) for t in triggers)
    assert str(inactive.pk) not in html
    assert str(earlier.pk) not in html
