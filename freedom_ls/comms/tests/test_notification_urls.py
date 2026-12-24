"""Which builder gives a notification category its link."""

from __future__ import annotations

from freedom_ls.base.notification_categories import NotificationCategory
from freedom_ls.comms.notification_urls import (
    notification_url_builder,
    register_notification_url,
)

OWN_BUILDER = "freedom_ls.comms.tests.helpers.stub_course_url"
REGISTERED_BUILDER = "freedom_ls.comms.tests.helpers.other_stub_course_url"


def _category(key: str, url_builder: str | None) -> NotificationCategory:
    return NotificationCategory(
        key=key,
        label="Linked",
        icon="course",
        message="Linked",
        url_builder=url_builder,
    )


def test_the_categorys_own_builder_wins_over_a_registered_one() -> None:
    category = _category("test.own_builder", OWN_BUILDER)
    register_notification_url(category.key, REGISTERED_BUILDER)

    assert notification_url_builder(category) == OWN_BUILDER


def test_the_registered_builder_is_used_when_the_category_has_none() -> None:
    category = _category("test.registered_builder", None)
    register_notification_url(category.key, REGISTERED_BUILDER)

    assert notification_url_builder(category) == REGISTERED_BUILDER


def test_a_registered_builder_in_an_app_that_is_not_installed_is_skipped() -> None:
    category = _category("test.absent_builder", None)
    register_notification_url(category.key, "freedom_ls.absent_app.urls.page_url")

    assert notification_url_builder(category) is None


def test_a_registered_builder_outside_fls_is_used() -> None:
    category = _category("test.project_builder", None)
    register_notification_url(category.key, "myproject.notification_urls.page_url")

    assert notification_url_builder(category) == (
        "myproject.notification_urls.page_url"
    )


def test_a_category_with_no_builder_anywhere_has_none() -> None:
    category = _category("test.no_builder", None)

    assert notification_url_builder(category) is None
