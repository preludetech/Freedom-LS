"""The educator interface hides actions a request may not use.

The control itself is never rendered for a role that cannot use it ("hidden,
not disabled"). The end-to-end denial experience is covered too: a stale
action posted anyway 404s or 403s, names an organisation admin to ask, and
creates nothing.
"""

from __future__ import annotations

from typing import cast

import lxml.html
import pytest
from pytest_django.asserts import assertTemplateUsed

from django.contrib.sites.models import Site
from django.test import Client, RequestFactory
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationSectionConfig,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Cohort, StaffMember
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import (
    assign_object_role,
    assign_site_role,
    deactivate_object_role,
)


def _cohorts_list_html(client: Client, organisation: Organisation) -> str:
    response = client.get(
        reverse(
            "educator_interface:interface",
            kwargs={"organisation_slug": organisation.slug, "path_string": "cohorts"},
        )
    )
    return response.content.decode()


def _create_cohort_controls(html: str) -> list[lxml.html.HtmlElement]:
    return list(
        lxml.html.fromstring(html).cssselect("[hx-get*='__actions/create_cohort']")
    )


def _interface_url(organisation_slug: str, path_string: str) -> str:
    return reverse(
        "educator_interface:interface",
        kwargs={"organisation_slug": organisation_slug, "path_string": path_string},
    )


@pytest.mark.django_db
@pytest.mark.parametrize("role", ["cohort_admin", "cohort_viewer"])
def test_create_cohort_control_is_absent_for_a_role_that_may_not_create_cohorts(
    mock_site_context: Site, logged_in_client, role: str
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    user = UserFactory()
    assign_object_role(user, cohort, role)
    client = logged_in_client(user)

    html = _cohorts_list_html(client, organisation)

    assert _create_cohort_controls(html) == []


@pytest.mark.django_db
def test_cohort_admin_gets_404_for_a_cohort_in_their_organisation_they_hold_no_grant_on(
    mock_site_context: Site, logged_in_client
) -> None:
    organisation = OrganisationFactory()
    granted_cohort = CohortFactory(organisation=organisation)
    ungranted_cohort = CohortFactory(organisation=organisation)
    user = UserFactory()
    assign_object_role(user, granted_cohort, "cohort_admin")
    client = logged_in_client(user)

    response = client.get(
        _interface_url(organisation.slug, f"cohorts/{ungranted_cohort.pk}")
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_organisation_admin_with_an_inactive_staff_member_gets_403(
    mock_site_context: Site, logged_in_client
) -> None:
    organisation = OrganisationFactory()
    user = UserFactory()
    assign_object_role(user, organisation, "organisation_admin")
    StaffMember.objects.filter(user=user, organisation=organisation).update(
        is_active=False
    )
    client = logged_in_client(user)

    response = client.get(_interface_url(organisation.slug, "dashboard"))

    assert response.status_code == 403
    assert "403_role_without_staff_member.html" in [
        template.name for template in response.templates
    ]


@pytest.mark.django_db
def test_denied_create_cohort_action_answers_403_naming_an_organisation_admin(
    mock_site_context: Site, logged_in_client
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    user = UserFactory()
    # cohort_viewer keeps the organisation reachable once organisation_admin
    # is removed below.
    assign_object_role(user, organisation, "organisation_admin")
    assign_object_role(user, cohort, "cohort_viewer")
    client = logged_in_client(user)

    list_response = client.get(_interface_url(organisation.slug, "cohorts"))
    assert list_response.status_code == 200
    assert _create_cohort_controls(list_response.content.decode())

    deactivate_object_role(user, organisation, "organisation_admin")

    create_response = client.post(
        _interface_url(organisation.slug, "cohorts/__actions/create_cohort"),
        {"name": "Should not be created"},
        HTTP_HX_REQUEST="true",
    )

    assert create_response.status_code == 403
    assertTemplateUsed(create_response, "panel_framework/partials/action_denied.html")
    assert organisation.name in create_response.context["who_to_ask"]
    assert not Cohort.objects.filter(
        organisation=organisation, name="Should not be created"
    ).exists()


@pytest.mark.django_db
def test_denied_context_names_organisation_admins_for_a_viewer_of_staffmember(
    mock_site_context: Site,
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    admin = UserFactory(first_name="Ada", last_name="Admin")
    assign_object_role(admin, organisation, "organisation_admin")
    # A site_admin holds view_staffmember on every organisation on
    # its site without itself being an organisation_admin, so the asker
    # never appears among the names it is asking for.
    asker = UserFactory()
    assign_site_role(asker, "site_admin", site=mock_site_context)
    request = RequestFactory().get("/")
    request.user = asker
    request.organisation = organisation

    context = OrganisationSectionConfig.get_denied_context(request, None, organisation)

    assert organisation.name in context["who_to_ask"]
    assert "Ada Admin" in context["who_to_ask"]


@pytest.mark.django_db
def test_denied_context_names_organisation_admins_for_a_holder_of_view_organisation_staff(
    mock_site_context: Site,
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    admin = UserFactory(first_name="Ada", last_name="Admin")
    assign_object_role(admin, organisation, "organisation_admin")
    asker = UserFactory()
    assign_object_role(asker, organisation, "organisation_staff_viewer")
    request = RequestFactory().get("/")
    request.user = asker
    request.organisation = organisation

    context = OrganisationSectionConfig.get_denied_context(request, None, organisation)

    assert organisation.name in context["who_to_ask"]
    assert "Ada Admin" in context["who_to_ask"]


@pytest.mark.django_db
def test_denied_context_omits_names_for_an_asker_who_may_not_view_staffmember(
    mock_site_context: Site,
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    cohort = CohortFactory(organisation=organisation)
    admin = UserFactory(first_name="Ada", last_name="Admin")
    assign_object_role(admin, organisation, "organisation_admin")
    asker = UserFactory()
    assign_object_role(asker, cohort, "cohort_viewer")
    request = RequestFactory().get("/")
    request.user = asker
    request.organisation = organisation

    context = OrganisationSectionConfig.get_denied_context(request, None, organisation)

    assert organisation.name in context["who_to_ask"]
    assert "Ada Admin" not in context["who_to_ask"]


@pytest.mark.django_db
def test_stale_delete_on_a_cohort_that_left_scope_answers_the_unavailable_fragment(
    mock_site_context: Site, logged_in_client
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    other_cohort = CohortFactory(organisation=organisation)
    user = UserFactory()
    # cohort_viewer on another cohort keeps the organisation reachable, while
    # the cohort being deleted leaves scope with organisation_admin.
    assign_object_role(user, organisation, "organisation_admin")
    assign_object_role(user, other_cohort, "cohort_viewer")
    client = logged_in_client(user)
    delete_url = _interface_url(
        organisation.slug,
        f"cohorts/{cohort.pk}/__tabs/settings/__panels/status/__actions/delete",
    )
    assert client.get(delete_url, HTTP_HX_REQUEST="true").status_code == 200

    deactivate_object_role(user, organisation, "organisation_admin")

    response = client.delete(delete_url, HTTP_HX_REQUEST="true")

    assert response.status_code == 404
    html = response.content.decode()
    assertTemplateUsed(response, "panel_framework/partials/action_unavailable.html")
    assert "data-htmx-swap-error" in html
    assert cohort.name not in html
    assert Cohort.objects.filter(pk=cohort.pk).exists()


@pytest.mark.django_db
def test_a_cohort_viewers_pasted_cohort_deactivate_url_answers_403(
    mock_site_context: Site, logged_in_client
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    user = UserFactory()
    assign_object_role(user, cohort, "cohort_viewer")
    client = logged_in_client(user)

    response = client.get(
        _interface_url(organisation.slug, f"cohorts/{cohort.pk}/__actions/deactivate"),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_a_cohort_viewers_pasted_register_url_answers_403(
    mock_site_context: Site, logged_in_client
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    user = UserFactory()
    assign_object_role(user, cohort, "cohort_viewer")
    client = logged_in_client(user)

    response = client.get(
        _interface_url(
            organisation.slug, f"cohorts/{cohort.pk}/__tabs/courses/__actions/register"
        ),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_a_cohort_viewers_pasted_deactivate_registration_url_answers_403(
    mock_site_context: Site, logged_in_client
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    registration = CohortCourseRegistrationFactory(cohort=cohort)
    user = UserFactory()
    assign_object_role(user, cohort, "cohort_viewer")
    client = logged_in_client(user)

    response = client.get(
        _interface_url(
            organisation.slug,
            f"cohorts/{cohort.pk}/__tabs/courses/__actions/deactivate_cohort_registration",
        ),
        {"registration": str(registration.pk)},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_a_pasted_rename_of_an_account_used_elsewhere_answers_403_and_keeps_the_name(
    mock_site_context: Site, logged_in_client
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(
        organisation=organisation,
        user=UserFactory(first_name="Ada", last_name="Lovelace"),
    )
    LearnerFactory(user=learner.user, organisation=OrganisationFactory())
    user = UserFactory(staff=True)
    assign_object_role(user, organisation, "organisation_admin")
    client = logged_in_client(user)

    response = client.post(
        _interface_url(organisation.slug, f"learners/{learner.pk}/__actions/edit_name"),
        {"first_name": "Grace", "last_name": "Hopper"},
        HTTP_HX_REQUEST="true",
    )

    learner.user.refresh_from_db()
    assert (response.status_code, learner.user.first_name) == (403, "Ada")


@pytest.mark.django_db
def test_a_cohort_admins_pasted_deactivate_learner_post_answers_403_and_keeps_the_learner_active(
    mock_site_context: Site, logged_in_client
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation, is_active=True)
    cohort = CohortFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    user = UserFactory(staff=True)
    assign_object_role(user, cohort, "cohort_admin")
    client = logged_in_client(user)

    response = client.post(
        _interface_url(
            organisation.slug, f"learners/{learner.pk}/__actions/deactivate"
        ),
        HTTP_HX_REQUEST="true",
    )

    learner.refresh_from_db()
    assert (response.status_code, learner.is_active) == (403, True)


@pytest.mark.django_db
def test_a_cohort_admins_pasted_add_learners_post_answers_403_and_creates_nothing(
    mock_site_context: Site, logged_in_client
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    user = UserFactory(staff=True)
    assign_object_role(user, cohort, "cohort_admin")
    client = logged_in_client(user)

    response = client.post(
        _interface_url(organisation.slug, "learners/__actions/add_learner"),
        {"email": "new@example.com", "cohort": str(cohort.pk)},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 403
    assert not User.objects.filter(email="new@example.com").exists()


@pytest.mark.django_db
def test_a_member_who_lost_every_role_gets_404_on_members_and_the_unavailable_fragment_on_a_stale_action(
    mock_site_context: Site, logged_in_client
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    user = UserFactory(staff=True)
    target = UserFactory()
    assign_object_role(user, organisation, "organisation_admin")
    assign_object_role(user, cohort, "cohort_viewer")
    assign_object_role(target, cohort, "cohort_viewer")
    client = logged_in_client(user)
    staff_url = _interface_url(organisation.slug, "staff")
    action_url = _interface_url(organisation.slug, "members/__actions/deactivate")
    assert client.get(staff_url).status_code == 200

    deactivate_object_role(user, organisation, "organisation_admin")

    stale = client.post(
        action_url,
        {"user": str(target.pk), "role": "cohort_viewer"},
        HTTP_HX_REQUEST="true",
    )
    assert client.get(staff_url).status_code == 404
    assert stale.status_code == 404
    assert "data-htmx-swap-error" in stale.content.decode()
    assert target.object_role_assignments.filter(is_active=True).exists()
