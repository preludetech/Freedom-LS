from collections.abc import Iterator
from pathlib import Path

import pytest
from pytest_django.fixtures import SettingsWrapper

from freedom_ls.icons.loader import clear_cache
from freedom_ls.icons.registry import isolated_registrations

from .helpers import FIXTURE_STATIC_DIR


@pytest.fixture(autouse=True)
def _fresh_icon_cache(settings: SettingsWrapper) -> Iterator[None]:
    """Blank the host's icon settings and empty the caches around each test.

    Each test also starts with no app-registered names and with heroicons active, so the
    main and standalone runs and a project with another active set see the same registry.
    """
    settings.SEMANTIC_ICONS_SET = "heroicons"
    settings.SEMANTIC_ICONS_NAMES = {}
    settings.SEMANTIC_ICONS_SVG = {}
    settings.SEMANTIC_ICONS_SETS = {}
    settings.SEMANTIC_ICONS_OVERRIDES = {}
    with isolated_registrations():
        clear_cache()
        yield
    clear_cache()


@pytest.fixture
def bundled_data_only(settings: SettingsWrapper) -> None:
    """Render from the bundled data alone, whatever the project configures."""
    settings.SEMANTIC_ICONS_ICONIFY_DIR = None


@pytest.fixture
def iconify_dir(settings: SettingsWrapper, tmp_path: Path) -> Path:
    """An empty directory configured as SEMANTIC_ICONS_ICONIFY_DIR."""
    settings.SEMANTIC_ICONS_ICONIFY_DIR = tmp_path
    return tmp_path


@pytest.fixture
def fixture_static(settings: SettingsWrapper) -> Path:
    """Point the staticfiles finders at the tests' own static directory."""
    settings.STATICFILES_DIRS = [FIXTURE_STATIC_DIR]
    return FIXTURE_STATIC_DIR
