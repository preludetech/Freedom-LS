from __future__ import annotations

from collections.abc import Iterator

import pytest
from pytest_django.plugin import DjangoDbBlocker

from django.contrib.contenttypes.models import ContentType
from django.db import connection

from freedom_ls.site_aware_models.audited_admin import use_admin_recorder
from freedom_ls.site_aware_models.tests.admin_export_stubs import (
    StubExportRow,
    StubNamedRow,
    StubSluggedRow,
    StubTimedRow,
)
from freedom_ls.site_aware_models.tests.stub_recorder import StubRecorder

STUB_MODELS = (StubExportRow, StubTimedRow, StubNamedRow, StubSluggedRow)


@pytest.fixture(autouse=True, scope="session")
def _stub_tables(
    django_db_setup: None, django_db_blocker: DjangoDbBlocker
) -> Iterator[None]:
    """Create the stub models' tables once per session; they have no migration."""
    with django_db_blocker.unblock(), connection.schema_editor() as editor:
        for model in STUB_MODELS:
            editor.create_model(model)
    yield
    with django_db_blocker.unblock(), connection.schema_editor() as editor:
        for model in STUB_MODELS:
            editor.delete_model(model)


@pytest.fixture(autouse=True)
def _clear_content_type_cache() -> None:
    """A stub's content type row is rolled back with each test, so a cached
    id from an earlier test would point at a row that no longer exists."""
    ContentType.objects.clear_cache()


@pytest.fixture
def recorder() -> Iterator[StubRecorder]:
    stub = StubRecorder()
    with use_admin_recorder(stub):
        yield stub
