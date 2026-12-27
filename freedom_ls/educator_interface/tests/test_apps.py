"""What `educator_interface` contributes to pages other apps render."""

import pytest
from allauth.core.context import request_context

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.template.loader import render_to_string
from django.test import RequestFactory, override_settings
from django.urls import resolve, reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.base.analytics_events import ad_pixels_allowed
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_object_role


@override_settings(VISITOR_COUNTRY_HEADER="X-Visitor-Country")
def test_the_pixels_are_refused_on_an_educator_page() -> None:
    path = "/educator/organisations/some-org/cohorts"
    request = RequestFactory().get(path, HTTP_X_VISITOR_COUNTRY="ZA")
    request.resolver_match = resolve(path)

    assert ad_pixels_allowed(request) is False


@pytest.mark.django_db
def test_the_educator_interface_shows_the_bell(
    mock_site_context, logged_in_client, settings
) -> None:
    settings.NOTIFICATIONS_ENABLED = True
    organisation = OrganisationFactory()
    user = UserFactory(staff=True)
    assign_object_role(user, organisation, "organisation_admin")
    client = logged_in_client(user)

    response = client.get(
        reverse(
            "educator_interface:interface",
            kwargs={"organisation_slug": organisation.slug, "path_string": "cohorts"},
        )
    )

    assert 'aria-labelledby="notification-bell-label"' in response.content.decode()


def _render_menu(user: AbstractBaseUser) -> str:
    request = RequestFactory().get("/")
    request.user = user
    return render_to_string("partials/header_bar_user_menu.html", request=request)


def _link_to(url_name: str) -> str:
    return f'href="{reverse(url_name)}"'


@pytest.mark.django_db
class TestEducatorInterfaceLink:
    """Shown to everyone the educator interface would let in — which is no
    longer the same set as is_staff."""

    def test_a_non_staff_educator_with_an_organisation_role_gets_no_admin_link(
        self, mock_site_context
    ):
        user = UserFactory()
        assign_object_role(user, OrganisationFactory(), "organisation_admin")

        rendered = _render_menu(user)

        assert _link_to("educator_interface:root") in rendered
        assert _link_to("admin:index") not in rendered

    def test_shown_to_an_educator_with_only_a_cohort_grant(self, mock_site_context):
        user = UserFactory()
        assign_object_role(user, CohortFactory(), "cohort_admin")

        assert _link_to("educator_interface:root") in _render_menu(user)

    def test_shown_to_a_superuser(self, mock_site_context):
        OrganisationFactory()
        user = UserFactory(superuser=True)

        assert _link_to("educator_interface:root") in _render_menu(user)

    def test_hidden_from_a_user_with_neither_role_nor_grant(self, mock_site_context):
        OrganisationFactory()
        user = UserFactory()

        assert _link_to("educator_interface:root") not in _render_menu(user)

    def test_hidden_from_an_anonymous_visitor(self, mock_site_context):
        request = RequestFactory().get("/")
        request.user = AnonymousUser()

        with request_context(request):
            rendered = render_to_string("partials/header_bar.html", request=request)

        assert _link_to("educator_interface:root") not in rendered
