"""Fixtures that give page links somewhere to lead without the apps that own them."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from pytest_django.fixtures import SettingsWrapper

from freedom_ls.base.page_links import use_page_links

# Imported here, not in the fixture: the module reads `settings.ROOT_URLCONF`,
# which after the fixture's override would name the module itself.
from freedom_ls.base.tests import stand_in_page_urls


@pytest.fixture
def stand_in_pages(settings: SettingsWrapper) -> Iterator[None]:
    """Lead every page link to a stand-in page."""
    settings.ROOT_URLCONF = stand_in_page_urls.__name__
    with use_page_links(stand_in_page_urls.STAND_IN_PAGE_LINKS):
        yield
