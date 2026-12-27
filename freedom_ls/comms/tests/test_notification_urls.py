"""Which builder gives a notification category its link."""

from __future__ import annotations

import pytest

from freedom_ls.base.notification_categories import NotificationCategory
from freedom_ls.comms.notification_urls import (
    notification_url_builder,
    register_notification_url,
    use_notification_urls,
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


def test_use_notification_urls_swaps_the_registry_and_restores_it() -> None:
    before = _category("test.before_swap", None)
    swapped_in = _category("test.swapped_in", None)
    register_notification_url(before.key, REGISTERED_BUILDER)

    with use_notification_urls({swapped_in.key: OWN_BUILDER}):
        assert notification_url_builder(before) is None
        assert notification_url_builder(swapped_in) == OWN_BUILDER

    assert notification_url_builder(before) == REGISTERED_BUILDER
    assert notification_url_builder(swapped_in) is None


def test_use_notification_urls_restores_the_registry_when_its_body_raises() -> None:
    category = _category("test.before_failure", None)
    register_notification_url(category.key, REGISTERED_BUILDER)

    with pytest.raises(RuntimeError), use_notification_urls({}):
        raise RuntimeError("body failed")

    assert notification_url_builder(category) == REGISTERED_BUILDER
