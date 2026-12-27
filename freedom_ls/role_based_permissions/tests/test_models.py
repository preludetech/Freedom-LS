"""Tests for role assignment models."""

from collections.abc import Generator

import pytest

from django.contrib.sites.models import Site
from django.db import IntegrityError

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.factories import (
    ObjectRoleAssignmentFactory,
    SiteRoleAssignmentFactory,
    SystemRoleAssignmentFactory,
)
from freedom_ls.role_based_permissions.loader import clear_caches
from freedom_ls.tests.factories import SiteFactory


@pytest.fixture(autouse=True)
def _clear_caches() -> Generator[None]:
    clear_caches()
    yield
    clear_caches()


@pytest.fixture(autouse=True)
def _site_context(mock_site_context: Site) -> None:
    """Every test here builds site-aware objects and assigns roles."""


class TestSystemRoleAssignment:
    """Tests for SystemRoleAssignment model."""

    @pytest.mark.django_db
    def test_unique_constraint_user_role(self) -> None:
        """Cannot assign the same role to the same user twice."""
        user = UserFactory()
        SystemRoleAssignmentFactory(user=user, role="system_admin")
        with pytest.raises(IntegrityError):
            SystemRoleAssignmentFactory(user=user, role="system_admin")

    @pytest.mark.django_db
    def test_different_roles_allowed(self) -> None:
        """Same user can have different roles."""
        user = UserFactory()
        SystemRoleAssignmentFactory(user=user, role="system_admin")
        a2 = SystemRoleAssignmentFactory(user=user, role="observer")
        assert a2.pk is not None


class TestSiteRoleAssignment:
    """Tests for SiteRoleAssignment model."""

    @pytest.mark.django_db
    def test_unique_constraint_user_site_role(self) -> None:
        """Cannot assign the same role to the same user on the same site twice."""
        user = UserFactory()
        site = Site.objects.get_current()
        SiteRoleAssignmentFactory(user=user, role="cohort_admin", site=site)
        with pytest.raises(IntegrityError):
            SiteRoleAssignmentFactory(user=user, role="cohort_admin", site=site)

    @pytest.mark.django_db
    def test_same_role_different_sites(self) -> None:
        """Same user can have the same role on different sites."""
        user = UserFactory()
        site1 = Site.objects.get_current()
        site2 = SiteFactory(name="Other", domain="other.example.com")
        SiteRoleAssignmentFactory(user=user, role="cohort_admin", site=site1)
        a2 = SiteRoleAssignmentFactory(user=user, role="cohort_admin", site=site2)
        assert a2.pk is not None

    @pytest.mark.django_db
    def test_str_names_the_role_as_people_read_it(self) -> None:
        assignment = SiteRoleAssignmentFactory(role="content_maintainer")
        assert str(assignment) == f"{assignment.user} - Content maintainer"

    @pytest.mark.django_db
    def test_str_falls_back_to_the_key_of_a_role_no_longer_defined(self) -> None:
        assignment = SiteRoleAssignmentFactory(role="retired_role")
        assert str(assignment) == f"{assignment.user} - retired_role"


class TestObjectRoleAssignment:
    """Tests for ObjectRoleAssignment model."""

    @pytest.mark.django_db
    def test_unique_constraint_user_ct_object_role(self) -> None:
        """Cannot assign the same role on the same object to the same user twice."""
        user = UserFactory()
        organisation = OrganisationFactory()
        ObjectRoleAssignmentFactory(
            user=user, target_object=organisation, role="cohort_admin"
        )
        with pytest.raises(IntegrityError):
            ObjectRoleAssignmentFactory(
                user=user, target_object=organisation, role="cohort_admin"
            )

    @pytest.mark.django_db
    def test_same_role_different_objects(self) -> None:
        """Same user can have the same role on different objects."""
        user = UserFactory()
        organisation1 = OrganisationFactory()
        organisation2 = OrganisationFactory()
        ObjectRoleAssignmentFactory(
            user=user, target_object=organisation1, role="cohort_admin"
        )
        a2 = ObjectRoleAssignmentFactory(
            user=user, target_object=organisation2, role="cohort_admin"
        )
        assert a2.pk is not None
