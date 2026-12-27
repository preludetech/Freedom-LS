"""Keep a cached function in step with the settings it is built from."""

from __future__ import annotations

from typing import Protocol

from django.core.signals import setting_changed


class CachedFunction(Protocol):
    __module__: str
    __qualname__: str

    def cache_clear(self) -> None: ...


def clear_on_setting_change(cached: CachedFunction, *names: str) -> None:
    """Clear `cached` whenever a setting in `names` changes, as `override_settings` does.

    Call it from the owning app's `AppConfig.ready()`. Calling it again for the same
    function has no further effect.
    """

    def clear(*, setting: str, **kwargs: object) -> None:
        if setting in names:
            cached.cache_clear()

    # weak=False: nothing else holds `clear`, so a weak reference would drop it at once.
    setting_changed.connect(
        clear, weak=False, dispatch_uid=f"{cached.__module__}.{cached.__qualname__}"
    )
