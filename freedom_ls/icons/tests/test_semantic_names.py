from collections.abc import Iterator

import pytest
from pytest_django.fixtures import SettingsWrapper

from freedom_ls.icons.backend import get_icon_backend
from freedom_ls.icons.mappings import ICON_SETS
from freedom_ls.icons.semantic_names import SEMANTIC_ICON_NAMES


@pytest.fixture(autouse=True)
def _clear_backend_cache() -> Iterator[None]:
    # get_icon_backend caches per process.
    get_icon_backend.cache_clear()
    yield
    get_icon_backend.cache_clear()


def _draws(name: str) -> bool:
    try:
        html = get_icon_backend().render(name)
    except LookupError:
        return False
    return "<svg" in html and f'data-icon="{name}"' in html


def _names_not_drawn(settings: SettingsWrapper, set_name: str) -> list[tuple[str, str]]:
    settings.SEMANTIC_ICONS_SET = set_name
    return [
        (set_name, name) for name in sorted(SEMANTIC_ICON_NAMES) if not _draws(name)
    ]


def test_every_semantic_name_renders_in_every_set(
    settings: SettingsWrapper, bundled_data_only: None
) -> None:
    not_drawn = [
        item for set_name in ICON_SETS for item in _names_not_drawn(settings, set_name)
    ]

    assert not_drawn == []
