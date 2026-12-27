"""The registration-rules switch on the organisation's Settings tab."""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import patch

import pytest

from django.contrib import messages
from django.contrib.messages import get_messages
from django.contrib.sites.models import Site
from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.educator_interface.tests.helpers import _interface_url, _post
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.hr_attributes"):
    pytest.skip("hr_attributes not installed", allow_module_level=True)

from freedom_ls.hr_attributes.educator_panels import (
    SaveRegistrationRulesSwitchAction,
)
from freedom_ls.hr_attributes.factories import OrganisationHRSettingsFactory
from freedom_ls.hr_attributes.forms import RegistrationRulesSwitchForm
from freedom_ls.hr_attributes.models import OrganisationHRSettings

SETTINGS_TAB = "organisation-settings/__tabs/settings"
ACTION = f"{SETTINGS_TAB}/__panels/registration_rules/__actions/save_registration_rules"
EVALUATION_TASK = "freedom_ls.registration_rules.signals.evaluate_organisation_task"


def _url(organisation: Organisation, path: str) -> str:
    return _interface_url(organisation.slug, path)


def _changed_entries() -> list[AuditLogEntry]:
    return list(AuditLogEntry.unscoped.filter(action="organisation.changed"))


@pytest.mark.django_db
def test_an_educator_with_the_capability_sees_registration_rules(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    response = staff_client.get(_url(organisation, SETTINGS_TAB))

    assert response.status_code == 200
    assert _url(organisation, ACTION) in response.content.decode()


@pytest.mark.django_db
def test_switching_on_creates_the_row_records_the_change_and_queues_an_evaluation(
    mock_site_context: Site, staff_client: Client, django_capture_on_commit_callbacks
) -> None:
    organisation = OrganisationFactory()

    with (
        patch(EVALUATION_TASK) as task,
        django_capture_on_commit_callbacks(execute=True),
    ):
        response = _post(
            staff_client,
            _url(organisation, ACTION),
            {"registration_rules_enabled": "on"},
        )

    assert response.status_code == 200
    assert [message.level for message in get_messages(response.wsgi_request)] == [
        messages.SUCCESS
    ]
    row = OrganisationHRSettings.objects.get(organisation=organisation)
    assert row.registration_rules_enabled is True
    [entry] = _changed_entries()
    assert entry.organisation == organisation
    assert [field["field"] for field in entry.details["fields"]] == [
        "registration_rules_enabled"
    ]
    task.enqueue.assert_called_once_with(str(organisation.pk), organisation.site_id)


@pytest.mark.django_db
def test_posting_the_same_value_again_writes_no_entry(
    mock_site_context: Site, staff_client: Client
) -> None:
    organisation = OrganisationFactory()
    url = _url(organisation, ACTION)
    _post(staff_client, url, {"registration_rules_enabled": "on"})

    response = _post(staff_client, url, {"registration_rules_enabled": "on"})

    assert response.status_code == 200
    assert len(_changed_entries()) == 1


@pytest.mark.django_db
def test_a_first_save_updates_the_row_another_first_save_just_made(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    class RowMadeMeanwhileForm(RegistrationRulesSwitchForm):
        def clean(self) -> dict[str, object] | None:
            OrganisationHRSettingsFactory(
                organisation=organisation, registration_rules_enabled=False
            )
            return super().clean()

    with patch.object(
        SaveRegistrationRulesSwitchAction, "form_class", RowMadeMeanwhileForm
    ):
        response = _post(
            staff_client,
            _url(organisation, ACTION),
            {"registration_rules_enabled": "on"},
        )

    assert response.status_code == 200
    row = OrganisationHRSettings.objects.get(organisation=organisation)
    assert row.registration_rules_enabled is True


@pytest.mark.django_db
def test_an_educator_without_the_capability_has_no_panel_and_a_post_is_refused(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    user = UserFactory(staff=True)
    assign_role(UserFactory(superuser=True), user, "cohort_admin", cohort)
    client = logged_in_client(user)

    page = client.get(_url(organisation, "organisation-settings"))
    response = _post(
        client, _url(organisation, ACTION), {"registration_rules_enabled": "on"}
    )

    # The settings page itself answers 404 to anyone without the capability.
    assert page.status_code == 404
    assert response.status_code == 404
    assert not OrganisationHRSettings.objects.exists()


@pytest.mark.django_db
def test_another_organisations_settings_page_is_404(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    user = UserFactory(staff=True)
    assign_role(
        UserFactory(superuser=True), user, "organisation_admin", OrganisationFactory()
    )
    client = logged_in_client(user)

    assert client.get(_url(organisation, SETTINGS_TAB)).status_code == 404
    assert (
        _post(
            client, _url(organisation, ACTION), {"registration_rules_enabled": "on"}
        ).status_code
        == 404
    )
