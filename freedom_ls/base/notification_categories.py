"""The notification category registry: importable from settings without loading apps.

Mirrors freedom_ls/base/webhook_event_types.py so config/settings_base.py can build
NOTIFICATION_CATEGORIES before the app registry exists.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from django.utils.translation import gettext_lazy as _

if TYPE_CHECKING:
    from django_stubs_ext import StrPromise


class NotificationColour(StrEnum):
    PRIMARY = "primary"
    SUCCESS = "success"
    WARNING = "warning"
    INFO = "info"
    ERROR = "error"


@dataclass(frozen=True)
class NotificationCategory:
    key: str
    label: StrPromise
    icon: str
    message: StrPromise
    url_builder: str | None
    colour: NotificationColour | None = None
    # A rollup category keeps one unread notification per user and target: further
    # events update that row instead of adding another.
    rollup: bool = False


FLS_NOTIFICATION_CATEGORIES: list[NotificationCategory] = [
    NotificationCategory(
        key="course.registered",
        label=_("Course registration"),
        icon="course",
        message=_("You've been registered for %(course_title)s"),
        url_builder="freedom_ls.learner_interface.notification_urls.course_home_url",
    ),
    NotificationCategory(
        key="course.restarted",
        label=_("Course restarted"),
        icon="retry",
        message=_(
            "Your course %(course_title)s has been restarted. "
            "You start again from the beginning."
        ),
        url_builder="freedom_ls.learner_interface.notification_urls.course_home_url",
    ),
    NotificationCategory(
        key="course.paused",
        label=_("Course paused"),
        icon="paused",
        message=_(
            "Your educator paused %(course_title)s. %(resume_text)s Your progress is saved."
        ),
        url_builder="freedom_ls.learner_interface.notification_urls.course_detail_url",
        colour=NotificationColour.INFO,
    ),
    NotificationCategory(
        key="course.resumed",
        label=_("Course resumed"),
        icon="course",
        message=_("%(summary)s"),
        url_builder="freedom_ls.learner_interface.notification_urls.course_detail_url",
        colour=NotificationColour.SUCCESS,
    ),
    NotificationCategory(
        key="deadline.extended",
        label=_("Deadline extended"),
        icon="deadline",
        message=_("%(summary)s"),
        url_builder="freedom_ls.learner_interface.notification_urls.course_detail_url",
        colour=NotificationColour.INFO,
        rollup=False,
    ),
    NotificationCategory(
        key="deadline.revoked",
        label=_("Deadline extension revoked"),
        icon="deadline",
        message=_("%(summary)s"),
        url_builder="freedom_ls.learner_interface.notification_urls.course_detail_url",
        colour=NotificationColour.WARNING,
        rollup=False,
    ),
    NotificationCategory(
        key="deadline.approaching",
        label=_("Deadline approaching"),
        icon="deadline",
        message=_("%(summary)s"),
        url_builder="freedom_ls.learner_interface.notification_urls.course_home_url",
        colour=NotificationColour.INFO,
        rollup=False,
    ),
    NotificationCategory(
        key="deadline.due_today",
        label=_("Deadline today"),
        icon="deadline",
        message=_("%(summary)s"),
        url_builder="freedom_ls.learner_interface.notification_urls.course_home_url",
        colour=NotificationColour.WARNING,
        rollup=False,
    ),
    NotificationCategory(
        key="deadline.missed",
        label=_("Missed deadline"),
        icon="deadline",
        message=_("%(summary)s"),
        url_builder="freedom_ls.learner_interface.notification_urls.course_home_url",
        colour=NotificationColour.WARNING,
        rollup=False,
    ),
    NotificationCategory(
        key="deadline.learners_missed",
        label=_("Missed deadlines"),
        icon="deadline",
        message=_("%(summary)s"),
        url_builder="freedom_ls.educator_interface.notification_urls.missed_deadlines_url",
        colour=NotificationColour.WARNING,
        rollup=True,
    ),
    NotificationCategory(
        key="mark.moderated",
        label=_("Quiz result changed"),
        icon="form",
        message=_("%(summary)s"),
        url_builder="freedom_ls.learner_interface.notification_urls.quiz_result_url",
        rollup=True,
    ),
    NotificationCategory(
        key="bulk_action.finished",
        label=_("Bulk action"),
        icon="check_all",
        message=_("%(summary)s"),
        url_builder="freedom_ls.educator_interface.notification_urls.bulk_run_table_url",
    ),
    NotificationCategory(
        key="content_repo_save.finished",
        label=_("Content repo save"),
        icon="check_all",
        message=_("%(summary)s"),
        url_builder="freedom_ls.content_engine_integration.notification_urls.content_repo_page_url",
    ),
]
