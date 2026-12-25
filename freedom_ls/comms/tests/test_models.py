# Notification.message/label/icon/url read the category registry and the
# row's own captured data, not a live re-render of the target on every access.


from __future__ import annotations

import pytest

from django.utils.translation import gettext_lazy as _

from freedom_ls.base.notification_categories import (
    NotificationCategory,
    NotificationColour,
)
from freedom_ls.comms.factories import CourseFactory, NotificationFactory
from freedom_ls.comms.models import Notification
from freedom_ls.comms.tests.helpers import STUB_LINK_CATEGORY


def _coloured_category(colour: NotificationColour | None) -> NotificationCategory:
    return NotificationCategory(
        key="test.coloured",
        label=_("Coloured"),
        icon="course",
        message=_("About %(course_title)s"),
        url_builder=None,
        colour=colour,
    )


@pytest.mark.django_db
class TestNotificationRendering:
    def test_message_uses_the_stored_title_after_the_course_is_renamed(
        self, mock_site_context, settings
    ) -> None:
        settings.NOTIFICATION_CATEGORIES = [_coloured_category(None)]
        course = CourseFactory(title="Original Title")
        notification = NotificationFactory(
            category="test.coloured",
            target=course,
            data={"course_title": course.title},
        )

        course.title = "New Title"
        course.save(update_fields=["title"])

        assert "Original Title" in notification.message
        assert "New Title" not in notification.message

    def test_url_follows_the_courses_new_slug(
        self, mock_site_context, settings
    ) -> None:
        settings.NOTIFICATION_CATEGORIES = [STUB_LINK_CATEGORY]
        course = CourseFactory(slug="old-slug")
        notification = NotificationFactory(
            category=STUB_LINK_CATEGORY.key,
            target=course,
            data={"course_title": course.title},
        )

        course.slug = "new-slug"
        course.save(update_fields=["slug"])

        assert notification.url == "/stub-courses/new-slug/"

    def test_url_is_none_when_the_data_turns_the_link_off(
        self, mock_site_context
    ) -> None:
        course = CourseFactory()
        notification = NotificationFactory(
            target=course, data={"course_title": course.title, "link": "off"}
        )

        assert notification.url is None

    def test_url_is_none_when_the_target_has_been_deleted(
        self, mock_site_context
    ) -> None:
        course = CourseFactory()
        notification = NotificationFactory(
            target=course, data={"course_title": course.title}
        )
        course.delete()

        assert notification.url is None

    def test_label_and_icon_come_from_the_category(
        self, mock_site_context, settings
    ) -> None:
        settings.NOTIFICATION_CATEGORIES = [_coloured_category(None)]
        notification = NotificationFactory(category="test.coloured")

        assert notification.label == "Coloured"
        assert notification.icon == "course"

    def test_colour_comes_from_the_category(self, mock_site_context, settings) -> None:
        settings.NOTIFICATION_CATEGORIES = [
            _coloured_category(NotificationColour.SUCCESS)
        ]
        notification = NotificationFactory(category="test.coloured")

        assert notification.colour == NotificationColour.SUCCESS

    def test_a_category_with_no_colour_gives_a_notification_with_no_colour(
        self, mock_site_context
    ) -> None:
        notification = NotificationFactory(category="course.registered")

        assert notification.colour is None


@pytest.mark.django_db
class TestUnregisteredCategoryExclusion:
    def test_a_row_whose_category_is_not_registered_is_excluded_from_the_manager(
        self, mock_site_context
    ) -> None:
        NotificationFactory(category="nonexistent.category")

        assert not Notification.objects.exists()
        assert Notification._base_manager.exists()
