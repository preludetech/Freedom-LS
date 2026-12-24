"""Fixtures for base's browser tests."""

from __future__ import annotations

from collections.abc import Callable
from functools import cache

import pytest

from freedom_ls.base.tests.tailwind_build import build_fls_css_with_theme


@pytest.fixture(scope="session")
def theme_css(tmp_path_factory: pytest.TempPathFactory) -> Callable[[str], str]:
    """A theme's compiled CSS, built on first use and then reused."""

    @cache
    def build(theme_slug: str) -> str:
        build_dir = tmp_path_factory.mktemp(f"{theme_slug}_build")
        return build_fls_css_with_theme(build_dir, theme_slug)

    return build
