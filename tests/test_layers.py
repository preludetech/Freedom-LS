"""The apps use only the apps below them, in the order `[tool.layers]` declares."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts import check_layers

pytestmark = pytest.mark.fls_internal

ROOT = Path(__file__).resolve().parents[1]


def test_no_app_uses_an_app_above_it() -> None:
    assert check_layers.check(ROOT) == []
