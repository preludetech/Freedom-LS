"""Tests for the role configuration loader."""

from collections.abc import Generator
from types import ModuleType
from unittest.mock import patch

import pytest

from django.core.exceptions import ImproperlyConfigured

from freedom_ls.role_based_permissions.loader import (
    clear_caches,
    get_role_config,
    load_base_config,
    register_role_definitions,
    registered_permissions,
    use_role_definitions,
)
from freedom_ls.role_based_permissions.types import (
    SCOPE_SITE,
    Role,
    RoleDefinitions,
    SiteRolesConfig,
)


@pytest.fixture(autouse=True)
def clear_loader_cache() -> Generator[None]:
    """Clear role permission caches between every test."""
    clear_caches()
    yield
    clear_caches()


class TestGetRoleConfig:
    """Tests for the get_role_config function."""

    @pytest.mark.django_db
    def test_returns_base_roles_when_site_not_in_modules(
        self, settings, mock_site_context, role_definitions
    ) -> None:
        """Returns the registered roles when site name is not found in modules dict."""
        settings.FREEDOMLS_PERMISSIONS_MODULES = {"OtherSite": "some.module"}
        result = get_role_config(site_name="TestSite")
        assert result is role_definitions.roles

    @pytest.mark.django_db
    def test_returns_site_specific_config(self, settings, mock_site_context) -> None:
        """Returns site-specific config when site name is in modules dict."""
        site_module = _site_module()
        settings.FREEDOMLS_PERMISSIONS_MODULES = {"TestSite": site_module.__name__}

        with patch(
            "freedom_ls.role_based_permissions.loader.import_module",
            return_value=site_module,
        ):
            result = get_role_config(site_name="TestSite")

        assert result is site_module.ROLES

    @pytest.mark.django_db
    def test_falls_back_to_base_roles_attribute(
        self, settings, mock_site_context, role_definitions
    ) -> None:
        """Falls back to module.BASE_ROLES when module has no ROLES attribute."""
        fake_module = ModuleType("fake_site_roles_no_roles")
        fake_module.BASE_ROLES = role_definitions.roles

        settings.FREEDOMLS_PERMISSIONS_MODULES = {
            "TestSite": "fake_site_roles_no_roles",
        }

        with patch(
            "freedom_ls.role_based_permissions.loader.import_module",
            return_value=fake_module,
        ):
            result = get_role_config(site_name="TestSite")

        assert result is role_definitions.roles

    @pytest.mark.django_db
    def test_uses_current_site_when_site_name_is_none(
        self, settings, mock_site_context
    ) -> None:
        """Falls back to current site name when site_name=None."""
        site_module = _site_module()
        settings.FREEDOMLS_PERMISSIONS_MODULES = {
            mock_site_context.name: site_module.__name__
        }

        with patch(
            "freedom_ls.role_based_permissions.loader.import_module",
            return_value=site_module,
        ):
            result = get_role_config(site_name=None)

        assert result is site_module.ROLES

    @pytest.mark.django_db
    def test_a_sites_module_is_loaded_once(self, settings, mock_site_context) -> None:
        site_module = _site_module()
        settings.FREEDOMLS_PERMISSIONS_MODULES = {"TestSite": site_module.__name__}

        with patch(
            "freedom_ls.role_based_permissions.loader.import_module",
            return_value=site_module,
        ) as import_module:
            get_role_config(site_name="TestSite")
            get_role_config(site_name="TestSite")

        import_module.assert_called_once_with(site_module.__name__)


def _site_module() -> ModuleType:
    """A per-site permissions module with a role config of its own."""
    module = ModuleType("fake_site_roles")
    module.ROLES = _definitions("custom_role").roles
    return module


def _definitions(role_name: str) -> RoleDefinitions:
    roles = SiteRolesConfig(
        {
            role_name: Role(
                display_name=role_name,
                permissions=frozenset(),
                assignment_scope=SCOPE_SITE,
            ),
        }
    )
    return RoleDefinitions(roles=roles, permissions={})


class TestRoleDefinitions:
    def test_registering_replaces_the_definitions_and_the_cached_config(self) -> None:
        replacement = _definitions("replacement")
        with use_role_definitions(_definitions("original")):
            get_role_config(site_name="TestSite")

            register_role_definitions(replacement.roles, replacement.permissions)

            assert get_role_config(site_name="TestSite") is replacement.roles
            assert load_base_config() is replacement.roles
            assert registered_permissions() is replacement.permissions

    def test_swapping_restores_the_previous_definitions(self, role_definitions) -> None:
        with use_role_definitions(_definitions("swapped")):
            get_role_config(site_name="TestSite")

        assert get_role_config(site_name="TestSite") is role_definitions.roles

    @pytest.mark.parametrize("load", [load_base_config, registered_permissions])
    def test_loading_with_nothing_registered_raises(self, load) -> None:
        with (
            use_role_definitions(None),
            pytest.raises(ImproperlyConfigured, match=r"freedom_ls\.base_roles"),
        ):
            load()
