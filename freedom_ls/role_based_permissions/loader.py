from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache
from importlib import import_module

from django.contrib.sites.models import Site
from django.core.exceptions import ImproperlyConfigured

from freedom_ls.role_based_permissions.config import config
from freedom_ls.role_based_permissions.types import (
    RoleDefinitions,
    SiteRolesConfig,
)

# The base roles name permissions of apps above this one, so the app that holds
# them registers them here.
_definitions: RoleDefinitions | None = None


def _load_module_config(module_path: str) -> SiteRolesConfig:
    """Load a SiteRolesConfig from the given module path."""
    module = import_module(module_path)
    if hasattr(module, "ROLES"):
        role_config: SiteRolesConfig = module.ROLES
    elif hasattr(module, "BASE_ROLES"):
        role_config = module.BASE_ROLES
    else:
        raise ImportError(
            f"Module '{module_path}' has neither 'ROLES' nor 'BASE_ROLES' attribute"
        )
    return role_config


def register_role_definitions(
    roles: SiteRolesConfig, permissions: dict[str, str]
) -> None:
    """Make these the base roles and permissions, replacing any others."""
    global _definitions
    _definitions = RoleDefinitions(roles=roles, permissions=permissions)
    clear_caches()


def has_role_definitions() -> bool:
    return _definitions is not None


def _registered_definitions() -> RoleDefinitions:
    if _definitions is None:
        raise ImproperlyConfigured(
            "no role definitions are registered. Add 'freedom_ls.base_roles' to "
            "INSTALLED_APPS, or register your own with register_role_definitions()."
        )
    return _definitions


def load_base_config() -> SiteRolesConfig:
    """The registered base role config (no site required)."""
    return _registered_definitions().roles


def registered_permissions() -> dict[str, str]:
    """Every permission a role may name, with its description."""
    return _registered_definitions().permissions


@contextmanager
def use_role_definitions(definitions: RoleDefinitions | None) -> Iterator[None]:
    """Swap the registered definitions, or remove them with None, and restore
    them afterwards."""
    global _definitions
    previous = _definitions
    _definitions = definitions
    clear_caches()
    try:
        yield
    finally:
        _definitions = previous
        clear_caches()


def clear_caches() -> None:
    """Clear all role permission caches. Intended for use in tests."""
    from freedom_ls.role_based_permissions.utils import clear_permission_cache

    _get_role_config_cached.cache_clear()
    clear_permission_cache()


def get_role_config(site_name: str | None = None) -> SiteRolesConfig:
    """
    Load the role config for the given site name.

    Uses FREEDOMLS_PERMISSIONS_MODULES (a dict mapping site names to module paths).
    Falls back to the registered base roles if no site-specific config exists.
    """
    if site_name is None:
        site_name = Site.objects.get_current().name

    return _get_role_config_cached(site_name)


@cache
def _get_role_config_cached(site_name: str) -> SiteRolesConfig:
    """Cached inner function — site_name is always a concrete string."""
    modules: dict[str, str] = config.FREEDOMLS_PERMISSIONS_MODULES
    module_path = modules.get(site_name)
    if module_path is None:
        return load_base_config()
    return _load_module_config(module_path)
