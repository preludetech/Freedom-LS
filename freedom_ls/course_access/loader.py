"""Loader for the active course-access backend.

get_course_access_backend() is cached. A change to COURSE_ACCESS_BACKEND clears the
cache.
"""

from __future__ import annotations

import functools
from typing import Any

from django.utils.module_loading import import_string

from freedom_ls.course_access.backends import (
    CourseAccessBackend,
    DeadlineEnforcingBackend,
    VisibilityEnforcingBackend,
)
from freedom_ls.course_access.config import config


@functools.cache
def get_course_access_backend() -> CourseAccessBackend:
    """Return the configured course-access backend (cached).

    Always wraps the configured backend in a DeadlineEnforcingBackend, inside a
    VisibilityEnforcingBackend, so that no backend (present or future) can bypass
    coming-soon / hidden enforcement or the end of access under a deadline policy.

    Resolves config.COURSE_ACCESS_BACKEND via import_string and instantiates it.

    A change to COURSE_ACCESS_BACKEND clears the cache.
    """
    inner_class: type[CourseAccessBackend] = import_string(config.COURSE_ACCESS_BACKEND)
    return VisibilityEnforcingBackend(DeadlineEnforcingBackend(inner_class()))


def validate_course_access_config(
    # Deliberate Any: access_config is a genuinely opaque JSON blob whose keys are
    # backend-owned; this delegator never inspects them.
    raw: dict[str, Any],
    *,
    file_path: str = "",
) -> dict[str, Any]:
    """Hook target for content_engine's COURSE_ACCESS_CONFIG_VALIDATOR setting.

    Delegates to the active backend's single validate_course_config() — no
    duplicate validation logic lives here. content_engine resolves this function
    via import_string(settings.COURSE_ACCESS_CONFIG_VALIDATOR) so that
    content_engine never imports course_access directly (avoiding a dependency cycle).
    """
    return get_course_access_backend().validate_course_config(raw, file_path=file_path)
