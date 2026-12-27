"""Loader for the active deadline policy."""

from __future__ import annotations

import functools

from django.utils.module_loading import import_string

from freedom_ls.deadlines.config import config
from freedom_ls.deadlines.policy import DeadlinePolicy


@functools.cache
def get_deadline_policy() -> DeadlinePolicy:
    """The configured policy, instantiated once and cached.

    A change to DEADLINE_POLICY clears the cache.
    """
    policy_class: type[DeadlinePolicy] = import_string(config.DEADLINE_POLICY)
    return policy_class()
