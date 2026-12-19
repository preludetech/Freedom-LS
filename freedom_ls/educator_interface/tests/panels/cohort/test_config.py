"""Tests for CreateCohortAction — cohort creation carries the organisation.

CohortForm stays fields = ["name"]; the organisation is never a user choice.
CreateCohortAction attaches request.organisation to the instance before the
form validates, so the per-organisation uniqueness constraint is checked while
cleaning instead of blowing up as an IntegrityError at the database.

Most of these are unit tests of the action, so they hand-build the request.
That the view actually sets request.organisation is covered end to end in
test_config_authorisation.py. The one true end-to-end test here proves that
an organisation admin with no superuser flag can create a cohort through the
interface.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable

import lxml.html
import pytest
from panel_framework.context import PanelContext
from panel_framework.events import build_hx_trigger

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.core.exceptions import NON_FIELD_ERRORS
from django.http import HttpRequest
from django.test import Client, RequestFactory
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.educator_interface.events import COHORT_CHANGED
from freedom_ls.educator_interface.forms import CohortForm
from freedom_ls.educator_interface.panels.cohort.config import (
    CohortConfig,
    CreateCohortAction,
)
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.learner_management.models import Cohort
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.audit_assertions import assert_entry


def _ctx(request: HttpRequest) -> PanelContext:
    return PanelContext(
        request=request,
        instance=None,
        base_url="/cohorts",
        name="",
        config=CohortConfig,
    )


@pytest.mark.django_db
def test_creating_a_cohort_lands_it_in_request_organisation(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    request = RequestFactory().post("/", {"name": "New Cohort"})
    request.user = UserFactory(staff=True)
    request.organisation = organisation

    response = CreateCohortAction().handle_submit(_ctx(request))

    assert response.status_code == 204
    cohort = Cohort.objects.get(name="New Cohort")
    assert cohort.organisation == organisation


@pytest.mark.django_db
def test_success_url_carries_the_organisation_slug(mock_site_context: Site) -> None:
    organisation = OrganisationFactory()
    request = RequestFactory().post("/", {"name": "Redirect Cohort"})
    request.user = UserFactory(staff=True)
    request.organisation = organisation

    response = CreateCohortAction().handle_submit(_ctx(request))

    cohort = Cohort.objects.get(name="Redirect Cohort")
    assert json.loads(response["HX-Location"]) == {
        "path": reverse(
            "educator_interface:interface",
            kwargs={
                "organisation_slug": organisation.slug,
                "path_string": f"cohorts/{cohort.pk}",
            },
        ),
        "target": "#main-content",
        "swap": "outerHTML",
    }
    assert response["HX-Trigger"] == build_hx_trigger(
        {COHORT_CHANGED: [str(cohort.pk)]}, close_modal=True
    )
    assert "HX-Redirect" not in response


@pytest.mark.django_db
def test_duplicate_cohort_name_in_same_organisation_is_rejected_with_a_visible_error(
    mock_site_context: Site,
) -> None:
    """422 so HTMX swaps the form fragment back in rather than redirecting,
    with the clash named in that fragment."""
    organisation = OrganisationFactory()
    CohortFactory(organisation=organisation, name="Year 10 Science")
    request = RequestFactory().post("/", {"name": "Year 10 Science"})
    request.user = UserFactory(staff=True)
    request.organisation = organisation

    response = CreateCohortAction().handle_submit(_ctx(request))

    assert response.status_code == 422
    assert "Another cohort already has this name." in response.content.decode()


@pytest.mark.django_db
def test_duplicate_cohort_name_error_is_attached_to_the_name_field(
    mock_site_context: Site,
) -> None:
    """The Name input is marked invalid and the summary counts one field."""
    organisation = OrganisationFactory()
    CohortFactory(organisation=organisation, name="Year 10 Science")
    request = RequestFactory().post("/", {"name": "Year 10 Science"})
    request.user = UserFactory(staff=True)
    request.organisation = organisation

    response = CreateCohortAction().handle_submit(_ctx(request))

    html = response.content.decode()
    name_input = re.search(r'<input[^>]*name="name"[^>]*>', html)
    assert name_input is not None
    assert 'aria-invalid="true"' in name_input.group(0)
    assert "1 field to fix." in html


@pytest.mark.django_db
def test_duplicate_cohort_name_in_same_organisation_creates_no_second_row(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    CohortFactory(organisation=organisation, name="Year 10 Science")
    request = RequestFactory().post("/", {"name": "Year 10 Science"})
    request.user = UserFactory(staff=True)
    request.organisation = organisation

    CreateCohortAction().handle_submit(_ctx(request))

    assert (
        Cohort.objects.filter(organisation=organisation, name="Year 10 Science").count()
        == 1
    )


@pytest.mark.django_db
def test_creating_a_cohort_named_after_one_in_another_organisation_succeeds(
    mock_site_context: Site,
) -> None:
    other_organisation = OrganisationFactory()
    organisation = OrganisationFactory()
    CohortFactory(organisation=other_organisation, name="Year 10 Science")
    request = RequestFactory().post("/", {"name": "Year 10 Science"})
    request.user = UserFactory(staff=True)
    request.organisation = organisation

    response = CreateCohortAction().handle_submit(_ctx(request))

    assert response.status_code == 204
    assert Cohort.objects.filter(name="Year 10 Science").count() == 2


@pytest.mark.django_db
def test_resaving_a_cohort_under_its_own_name_is_accepted(
    mock_site_context: Site,
) -> None:
    cohort = CohortFactory(organisation=OrganisationFactory(), name="Year 10 Science")

    form = CohortForm({"name": "Year 10 Science"}, instance=cohort)

    assert form.is_valid()


@pytest.mark.django_db
def test_renaming_a_cohort_onto_a_sibling_name_is_rejected(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    CohortFactory(organisation=organisation, name="Year 10 Science")
    cohort = CohortFactory(organisation=organisation, name="Year 11 Science")

    form = CohortForm({"name": "Year 10 Science"}, instance=cohort)

    assert not form.is_valid()
    assert form.errors["name"] == ["Another cohort already has this name."]
    assert NON_FIELD_ERRORS not in form.errors


@pytest.mark.django_db
def test_an_organisation_admin_with_no_superuser_flag_creates_a_cohort(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    """Creating a cohort needs organisation admin rights, not the superuser flag."""
    organisation = OrganisationFactory()
    user = UserFactory()
    assign_object_role(user, organisation, "organisation_admin")
    client = logged_in_client(user)

    list_response = client.get(
        reverse(
            "educator_interface:interface",
            kwargs={"organisation_slug": organisation.slug, "path_string": "cohorts"},
        )
    )
    assert "Create cohort" in list_response.content.decode()

    create_response = client.post(
        reverse(
            "educator_interface:interface",
            kwargs={
                "organisation_slug": organisation.slug,
                "path_string": "cohorts/__actions/create_cohort",
            },
        ),
        {"name": "New Cohort"},
        HTTP_HX_REQUEST="true",
    )

    assert create_response.status_code == 204
    assert Cohort.objects.filter(organisation=organisation, name="New Cohort").exists()


@pytest.mark.django_db
def test_the_create_form_fragment_lists_cancel_before_submit_inside_the_form(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    client = logged_in_client(UserFactory(superuser=True))
    url = reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": organisation.slug,
            "path_string": "cohorts/__actions/create_cohort",
        },
    )

    response = client.get(url, HTTP_HX_REQUEST="true")

    document = lxml.html.fromstring(response.content.decode())
    (form,) = document.cssselect("form")
    buttons = [b for b in form.cssselect("button") if b.get("hidden") is None]
    assert buttons[0].text_content().strip() == "Cancel"
    assert buttons[-1].get("type") == "submit"


def _create_url(organisation: Organisation) -> str:
    return reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": organisation.slug,
            "path_string": "cohorts/__actions/create_cohort",
        },
    )


@pytest.mark.django_db
def test_the_create_form_footer_offers_cancel_then_add_and_add_another_then_add(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    client = logged_in_client(UserFactory(superuser=True))

    response = client.get(_create_url(organisation), HTTP_HX_REQUEST="true")

    document = lxml.html.fromstring(response.content.decode())
    (form,) = document.cssselect("form")
    # A submit button's text runs its label and its hidden loading label
    # together; the first span is the label.
    labels = [
        (button.cssselect("span") or [button])[0].text_content().strip()
        for button in form.cssselect("button")
        if button.text_content().strip()
    ]
    assert labels == ["Cancel", "Add and add another", "Add"]


@pytest.mark.django_db
def test_add_and_add_another_answers_200_with_an_empty_form_and_the_cohort_changed_trigger(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    client = logged_in_client(UserFactory(superuser=True))

    response = client.post(
        _create_url(organisation),
        {"name": "First Cohort", "action": "add_another"},
        HTTP_HX_REQUEST="true",
    )

    cohort = Cohort.objects.get(name="First Cohort")
    document = lxml.html.fromstring(response.content.decode())
    assert response.status_code == 200
    assert document.cssselect("input[name=name]")[0].get("value") in (None, "")
    assert response["HX-Trigger"] == build_hx_trigger(
        {COHORT_CHANGED: [str(cohort.pk)]}
    )


@pytest.mark.django_db
def test_add_and_add_another_creates_the_cohort(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    client = logged_in_client(UserFactory(superuser=True))

    client.post(
        _create_url(organisation),
        {"name": "First Cohort", "action": "add_another"},
        HTTP_HX_REQUEST="true",
    )

    assert Cohort.objects.filter(
        organisation=organisation, name="First Cohort"
    ).exists()


@pytest.mark.django_db
def test_plain_save_answers_204_with_hx_location_to_the_new_cohort(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    client = logged_in_client(UserFactory(superuser=True))

    response = client.post(
        _create_url(organisation), {"name": "Only Cohort"}, HTTP_HX_REQUEST="true"
    )

    cohort = Cohort.objects.get(name="Only Cohort")
    assert response.status_code == 204
    assert json.loads(response["HX-Location"])["path"] == reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": organisation.slug,
            "path_string": f"cohorts/{cohort.pk}",
        },
    )


@pytest.mark.django_db
def test_creating_a_cohort_named_after_an_inactive_sibling_answers_422_with_the_clash_message(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    CohortFactory(organisation=organisation, name="Year 10 Science", is_active=False)
    client = logged_in_client(UserFactory(superuser=True))

    response = client.post(
        _create_url(organisation), {"name": "Year 10 Science"}, HTTP_HX_REQUEST="true"
    )

    assert response.status_code == 422
    assert "Another cohort already has this name." in response.content.decode()


@pytest.mark.django_db
def test_creating_a_cohort_writes_an_entry_by_the_logged_in_user(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    actor = UserFactory(superuser=True)

    logged_in_client(actor).post(
        _create_url(organisation), {"name": "Fresh"}, HTTP_HX_REQUEST="true"
    )

    assert_entry(
        action="cohort.created",
        actor=actor,
        target=Cohort.objects.get(name="Fresh"),
        target_label="Fresh",
        organisation=organisation,
    )


@pytest.mark.django_db
def test_a_rejected_cohort_name_writes_no_entry(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    CohortFactory(organisation=organisation, name="Taken")

    response = logged_in_client(UserFactory(superuser=True)).post(
        _create_url(organisation), {"name": "Taken"}, HTTP_HX_REQUEST="true"
    )

    assert response.status_code == 422
    assert not AuditLogEntry.unscoped.exists()
