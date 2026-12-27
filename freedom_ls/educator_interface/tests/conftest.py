"""Fixtures shared across the educator interface tests."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, cast

import pytest

from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.tests._resend_guard_fixtures import (
    _clear_resend_guard,
)
from freedom_ls.base.tests.analytics_fixtures import stand_in_analytics
from freedom_ls.base.tests.page_link_fixtures import stand_in_pages
from freedom_ls.content_engine.tests.fixtures import course_with_topic
from freedom_ls.educator_interface.tests.helpers import RoleHolderClient
from freedom_ls.educator_interface.tests.stand_in_roles import (
    educator_role_definitions,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.learner_progress.tests.quiz_fixtures import (
    course_with_scored_quiz,
    sit_quiz,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.tests.role_fixtures import use_stand_in_roles
from freedom_ls.site_aware_models.tests.site_context import (
    mock_site_context,
    site_aware_request,
)

if TYPE_CHECKING:
    from pytest_django.fixtures import SettingsWrapper

    from django.contrib.auth.models import AbstractBaseUser
    from django.contrib.sites.models import Site

    from freedom_ls.accounts.models import User
    from freedom_ls.learner_management.models import Cohort
    from freedom_ls.role_based_permissions.types import RoleDefinitions


@pytest.fixture
def role_definitions() -> RoleDefinitions:
    return educator_role_definitions()


@pytest.fixture
def panel_request(site_aware_request):  # noqa: F811
    """A request carrying panel_url_kwargs for a real organisation.

    Tables and panels rendered standalone still build links into
    educator_interface:interface, which takes an organisation_slug. The
    interface() view sets these kwargs before dispatch; a test rendering the
    component on its own has to supply them.
    """

    def _make(path: str = "/"):
        organisation = OrganisationFactory()
        request = site_aware_request.get(path)
        request.panel_url_kwargs = {"organisation_slug": organisation.slug}
        request.organisation = organisation
        return request

    return _make


@pytest.fixture
def _site_context(mock_site_context: Site) -> None:  # noqa: F811
    """Opt-in site context for tests that build site-aware objects.

    Use it through pytest.mark.usefixtures("_site_context").
    """


@pytest.fixture
def role_holder_client(
    mock_site_context: Site,  # noqa: F811
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> RoleHolderClient:
    """Factory: a logged-in staff user holding `role` on `target`."""

    def _make(
        target: Organisation | Cohort, role: str = "organisation_admin"
    ) -> Client:
        user = UserFactory(staff=True)
        assign_role(UserFactory(superuser=True), user, role, target)
        return logged_in_client(user)

    return _make


@pytest.fixture
def organisation(mock_site_context: Site) -> Organisation:  # noqa: F811
    return cast(Organisation, OrganisationFactory())


@pytest.fixture
def _messaging_on(settings: SettingsWrapper) -> None:
    settings.MESSAGING_ENABLED = True


@pytest.fixture
def msg_client_for(
    logged_in_client: Callable[[User], Client],
) -> Callable[[User], Client]:
    return lambda user: cast(Client, logged_in_client(user))
