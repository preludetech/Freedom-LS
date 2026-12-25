"""FLS's dev settings exercise every host route of the icons app."""

from collections.abc import Iterator

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.core.checks import CheckMessage, run_checks

from freedom_ls.icons.loader import clear_cache

pytestmark = pytest.mark.fls_internal


def _icon_messages() -> list[CheckMessage]:
    return [m for m in run_checks() if (m.id or "").startswith("icons.")]


@pytest.fixture
def fresh_icon_cache() -> Iterator[None]:
    clear_cache()
    yield
    clear_cache()


@pytest.mark.django_db
def test_icons_checks_report_no_errors_under_dev_settings() -> None:
    assert _icon_messages() == []


@pytest.mark.django_db
@pytest.mark.parametrize("set_name", ["heroicons", "tabler", "phosphor"])
def test_the_dev_names_pass_the_icons_checks_under_each_shipped_set(
    settings: SettingsWrapper, fresh_icon_cache: None, set_name: str
) -> None:
    settings.SEMANTIC_ICONS_SET = set_name
    settings.SEMANTIC_ICONS_OVERRIDES = {}

    assert _icon_messages() == []
