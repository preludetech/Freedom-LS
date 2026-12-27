from __future__ import annotations

from collections.abc import Iterator

import pytest
from pytest_django.plugin import DjangoDbBlocker

from django.contrib.contenttypes.models import ContentType
from django.db import connection

from freedom_ls.audit_log.tests.admin_hooks_stubs import StubPart, StubWidget
from freedom_ls.site_aware_models.tests.site_context import mock_site_context


@pytest.fixture(autouse=True, scope="session")
def _stub_tables(
    django_db_setup: None, django_db_blocker: DjangoDbBlocker
) -> Iterator[None]:
    """Create the stub models' tables once per session; they have no migration."""
    with django_db_blocker.unblock(), connection.schema_editor() as editor:
        editor.create_model(StubWidget)
        editor.create_model(StubPart)
    yield
    with django_db_blocker.unblock(), connection.schema_editor() as editor:
        editor.delete_model(StubPart)
        editor.delete_model(StubWidget)


@pytest.fixture(autouse=True)
def _clear_content_type_cache() -> None:
    """The stub's content type row is rolled back with each test, so a cached
    id from an earlier test would point at a row that no longer exists."""
    ContentType.objects.clear_cache()
