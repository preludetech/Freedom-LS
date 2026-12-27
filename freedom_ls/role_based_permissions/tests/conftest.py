"""Stub role definitions for this app's tests.

Every test here runs on them. A module that needs other permissions overrides
the `role_definitions` fixture.
"""

from collections.abc import Iterator

import pytest
from pytest_django.plugin import DjangoDbBlocker

from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.db import connection

from freedom_ls.role_based_permissions.tests.role_fixtures import use_stand_in_roles
from freedom_ls.role_based_permissions.tests.stub_models import StubTarget
from freedom_ls.role_based_permissions.tests.stub_roles import stub_definitions
from freedom_ls.role_based_permissions.types import RoleDefinitions
from freedom_ls.site_aware_models.tests.site_context import mock_site_context


@pytest.fixture
def role_definitions() -> RoleDefinitions:
    return stub_definitions()


@pytest.fixture(autouse=True, scope="session")
def _stub_tables(
    django_db_setup: None, django_db_blocker: DjangoDbBlocker
) -> Iterator[None]:
    """Create the stub model's table once per session; it has no migration."""
    with django_db_blocker.unblock(), connection.schema_editor() as editor:
        editor.create_model(StubTarget)
    yield
    with django_db_blocker.unblock(), connection.schema_editor() as editor:
        editor.delete_model(StubTarget)


@pytest.fixture
def stub_permissions(db: None) -> None:
    """The stub's content type and permissions, which guardian grants against.

    Made per test: a transaction=True test elsewhere flushes session-scoped
    rows, and the ContentType cache can hold a PK from a rolled-back transaction.
    """
    ContentType.objects.clear_cache()
    content_type, _ = ContentType.objects.get_or_create(
        app_label=StubTarget._meta.app_label, model=StubTarget._meta.model_name
    )
    for action in ("add", "change", "view"):
        Permission.objects.get_or_create(
            content_type=content_type,
            codename=f"{action}_stubtarget",
            defaults={"name": f"Can {action} stub target"},
        )
