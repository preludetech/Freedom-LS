"""FLS's dev settings exercise every host route of the icons app."""

from collections.abc import Iterator

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.conf import settings as django_settings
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


def test_dev_settings_register_host_names_and_a_custom_set() -> None:
    assert set(django_settings.SEMANTIC_ICONS_NAMES) == {
        "dev_demo_badge",
        "dev_demo_marker",
    }
    assert set(django_settings.SEMANTIC_ICONS_SVG) == {"dev_demo_badge"}
    assert set(django_settings.SEMANTIC_ICONS_OVERRIDES) == {"dev_demo_marker"}
    assert set(django_settings.SEMANTIC_ICONS_SETS) == {"dev-demo"}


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
