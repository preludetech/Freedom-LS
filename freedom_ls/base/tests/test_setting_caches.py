"""Clearing a cached function when a setting changes."""

from __future__ import annotations

import functools
from collections.abc import Iterator

import pytest

from django.core.signals import setting_changed
from django.test import override_settings

from freedom_ls.base.setting_caches import CachedFunction, clear_on_setting_change


class ClearCounter:
    def __init__(self) -> None:
        self.__qualname__ = "ClearCounter.instance"
        self.clears = 0

    def cache_clear(self) -> None:
        self.clears += 1


@pytest.fixture
def connected() -> Iterator[list[CachedFunction]]:
    """Append what a test connects, so its receiver does not outlive the test."""
    cached_functions: list[CachedFunction] = []
    yield cached_functions
    for cached in cached_functions:
        setting_changed.disconnect(
            dispatch_uid=f"{cached.__module__}.{cached.__qualname__}"
        )


def test_the_named_setting_clears_the_cache_on_entry_and_exit_of_an_override(
    connected: list[CachedFunction],
) -> None:
    @functools.cache
    def build() -> object:
        return object()

    connected.append(build)
    clear_on_setting_change(build, "WATCHED_SETTING")
    before = build()

    with override_settings(WATCHED_SETTING="changed"):
        inside = build()
    after = build()

    assert inside is not before
    assert after is not inside


def test_another_setting_does_not_clear_the_cache(
    connected: list[CachedFunction],
) -> None:
    @functools.cache
    def build() -> object:
        return object()

    connected.append(build)
    clear_on_setting_change(build, "WATCHED_SETTING")
    before = build()

    with override_settings(UNWATCHED_SETTING="changed"):
        inside = build()

    assert inside is before


def test_connecting_twice_clears_once(connected: list[CachedFunction]) -> None:
    counter = ClearCounter()
    connected.append(counter)
    clear_on_setting_change(counter, "WATCHED_SETTING")
    clear_on_setting_change(counter, "WATCHED_SETTING")

    setting_changed.send(
        sender=None, setting="WATCHED_SETTING", value="changed", enter=True
    )

    assert counter.clears == 1
