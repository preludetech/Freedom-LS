"""The course section's configuration."""

from __future__ import annotations

from typing import cast

from panel_framework.scoping import ScopeDenied
from panel_framework.views import ListViewConfig

from django.db.models import Model
from django.http import HttpRequest

from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.panels.common.content_comment_access import (
    may_triage_content_comments,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
    OrganisationSectionConfig,
)
from freedom_ls.educator_interface.panels.course.data_tables import CourseDataTable
from freedom_ls.educator_interface.panels.course.instance_view import (
    CourseInstanceView,
)
from freedom_ls.learner_management.queries import courses_visible_to

__all__ = ["CourseConfig"]


class CourseConfig(OrganisationSectionConfig, ListViewConfig):
    url_name = "courses"
    menu_label = "Courses"
    icon = "course"
    model = Course
    list_view = CourseDataTable
    table_key = "courses"
    instance_view = CourseInstanceView

    @classmethod
    def is_visible(cls, request: HttpRequest) -> bool:
        return super().is_visible(request) or may_triage_content_comments(request)

    @classmethod
    def authorise_instance(cls, request: HttpRequest, instance: Model) -> None:
        # Triage reads comments on every course on the site, so it opens the
        # course whose comments it reads, whichever organisation owns it.
        organisation = cast(OrganisationScopedRequest, request).organisation
        if may_triage_content_comments(request) and (
            cast(Course, instance).site_id == organisation.site_id
        ):
            return
        if (
            not courses_visible_to(request.user, organisation)
            .filter(pk=instance.pk)
            .exists()
        ):
            raise ScopeDenied
