"""Shared test helpers for `comms`."""

from __future__ import annotations

from typing import Protocol

from freedom_ls.base.notification_categories import NotificationCategory

ROLLUP_TEST_CATEGORY = NotificationCategory(
    key="test.rolled_up",
    label="Rolled up",
    icon="message",
    message="Rolled up from %(sender_name)s",
    url_builder=None,
    rollup=True,
)


class _Slugged(Protocol):
    slug: str


def stub_course_url(course: _Slugged) -> str:
    return f"/stub-courses/{course.slug}/"


STUB_LINK_CATEGORY = NotificationCategory(
    key="test.linked",
    label="Linked",
    icon="course",
    message="Linked to %(course_title)s",
    url_builder="freedom_ls.comms.tests.helpers.stub_course_url",
)
