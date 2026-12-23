"""The fixture that lets a test send an account setup email whatever ran before."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from django.core.cache import cache


@pytest.fixture
def _clear_resend_guard() -> Iterator[None]:
    cache.clear()
    yield
    cache.clear()
