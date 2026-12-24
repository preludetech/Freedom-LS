"""Which messaging policy is active, and the loader for it.

The app that provides a policy registers it from its `AppConfig.ready()`, so
comms names no app above it. A project's MESSAGING_POLICY wins over that.
"""

from __future__ import annotations

import functools
from collections.abc import Iterator
from contextlib import contextmanager

from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string

from freedom_ls.comms.config import config
from freedom_ls.comms.installed_paths import dotted_path_is_installed
from freedom_ls.comms.messaging_policy import MessagingPolicy

_registered_path: str | None = None


def register_messaging_policy(path: str) -> None:
    """Use the policy class at `path` unless the project's setting names one."""
    global _registered_path
    _registered_path = path


@contextmanager
def use_messaging_policy(path: str | None) -> Iterator[None]:
    """Swap the registered path for `path`, and restore it afterwards."""
    global _registered_path
    previous = _registered_path
    _registered_path = path
    get_messaging_policy.cache_clear()
    try:
        yield
    finally:
        _registered_path = previous
        get_messaging_policy.cache_clear()


def messaging_policy_path() -> str | None:
    """MESSAGING_POLICY, else the registered path when its app is installed, else
    None."""
    if config.MESSAGING_POLICY is not None:
        return config.MESSAGING_POLICY
    if _registered_path is None or not dotted_path_is_installed(_registered_path):
        return None
    return _registered_path


@functools.cache
def get_messaging_policy() -> MessagingPolicy:
    """The active policy, instantiated once per process.

    Tests that override MESSAGING_POLICY rely on the autouse fixture in
    freedom_ls/conftest.py clearing this cache before and after each test.
    """
    path = messaging_policy_path()
    if path is None:
        raise ImproperlyConfigured(
            "There is no messaging policy. Set MESSAGING_POLICY, or install "
            "an app that registers one."
        )
    policy_class: type[MessagingPolicy] = import_string(path)
    return policy_class()
