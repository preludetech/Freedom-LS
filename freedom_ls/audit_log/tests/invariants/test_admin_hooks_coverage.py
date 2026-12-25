"""Every registered admin on an audited base has the audit mixin ahead of the
admin base, a read-only admin denies writes, and an audit allowlist names real,
non-secret fields."""

from __future__ import annotations

import pytest

from django.contrib import admin
from django.contrib.admin import ModelAdmin
from django.test import RequestFactory

from freedom_ls.accounts.admin import SiteAwareEmailAddressAdmin
from freedom_ls.accounts.models import User
from freedom_ls.site_aware_models.admin import (
    GuardedSiteAwareModelAdmin,
    ReadOnlyAdminMixin,
    SiteAwareExportModelAdmin,
    SiteAwareModelAdmin,
)
from freedom_ls.site_aware_models.audited_admin import AuditedAdminMixin

AUDITED_BASES = (
    SiteAwareModelAdmin,
    SiteAwareExportModelAdmin,
    GuardedSiteAwareModelAdmin,
    SiteAwareEmailAddressAdmin,
)


def _registered_admins() -> list[ModelAdmin]:
    return sorted(
        admin.site._registry.values(),
        key=lambda model_admin: type(model_admin).__qualname__,
    )


def _superuser_request() -> object:
    request = RequestFactory().get("/")
    request.user = User(is_active=True, is_staff=True, is_superuser=True)
    return request


def _permissions(model_admin: ModelAdmin) -> tuple[bool, bool, bool]:
    request = _superuser_request()
    return (
        model_admin.has_add_permission(request),
        model_admin.has_change_permission(request),
        model_admin.has_delete_permission(request),
    )


def _audited_and_writable() -> list[ModelAdmin]:
    return [
        model_admin
        for model_admin in _registered_admins()
        if isinstance(model_admin, AUDITED_BASES) and any(_permissions(model_admin))
    ]


def _ids(model_admins: list[ModelAdmin]) -> list[str]:
    return [type(model_admin).__qualname__ for model_admin in model_admins]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "model_admin", _audited_and_writable(), ids=_ids(_audited_and_writable())
)
def test_the_mixin_sits_ahead_of_the_admin_base(
    mock_site_context: object, model_admin: ModelAdmin
) -> None:
    mro = type(model_admin).__mro__

    assert mro.index(AuditedAdminMixin) < mro.index(ModelAdmin)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "model_admin",
    [
        model_admin
        for model_admin in _registered_admins()
        if isinstance(model_admin, ReadOnlyAdminMixin)
    ],
    ids=lambda model_admin: type(model_admin).__qualname__,
)
def test_a_read_only_admin_denies_add_change_and_delete(
    mock_site_context: object, model_admin: ModelAdmin
) -> None:
    assert _permissions(model_admin) == (False, False, False)


FORBIDDEN_NAME_PARTS = frozenset(
    {"password", "token", "secret", "key", "hash", "template", "ip"}
)


def _allowlisted() -> list[tuple[ModelAdmin, str]]:
    return [
        (model_admin, name)
        for model_admin in _registered_admins()
        if isinstance(model_admin, AuditedAdminMixin)
        for name in model_admin.audit_value_fields
    ]


def _allowlist_ids() -> list[str]:
    return [
        f"{type(model_admin).__qualname__}.{name}"
        for model_admin, name in _allowlisted()
    ]


@pytest.mark.parametrize(("model_admin", "name"), _allowlisted(), ids=_allowlist_ids())
def test_an_allowlisted_name_has_no_secret_looking_part(
    model_admin: ModelAdmin, name: str
) -> None:
    assert not FORBIDDEN_NAME_PARTS.intersection(name.split("_"))


@pytest.mark.parametrize(("model_admin", "name"), _allowlisted(), ids=_allowlist_ids())
def test_an_allowlisted_name_is_a_concrete_field_of_the_model(
    model_admin: ModelAdmin, name: str
) -> None:
    field = model_admin.model._meta.get_field(name)

    assert field.concrete
