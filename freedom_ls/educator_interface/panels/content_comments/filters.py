"""The Content comments list's filters."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import cast

from panel_framework.filters import ChoiceFilter, RelatedChoiceFilter

from django.db.models import Q, QuerySet
from django.http import HttpRequest

from freedom_ls.base.viewer_zone import viewer_zone
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)

__all__ = [
    "STATUS_FILTER",
    "CommentAgeFilter",
    "CommentCourseFilter",
    "CommentTagFilter",
]


class CommentCourseFilter(RelatedChoiceFilter):
    """Courses with at least one comment on the site, labelled as every
    course filter is, with the owner of a shared course."""

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        organisation = cast(OrganisationScopedRequest, request).organisation
        return (
            Course.objects.filter(content_comments__site=organisation.site)
            .distinct()
            .order_by("title")
            .prefetch_related("organisations")
        )

    def get_choices(self, request: HttpRequest) -> list[tuple[str, str]]:
        organisation = cast(OrganisationScopedRequest, request).organisation
        return [
            (str(course.pk), course.label_for(organisation))
            for course in self.get_queryset(request)
        ]


class CommentTagFilter(ChoiceFilter):
    """A comment matches when any chosen tag is on it; "none" matches an
    untagged comment."""

    NO_TAGS = "none"

    def __init__(self, key: str, label: str) -> None:
        super().__init__(
            key,
            label,
            choices=[
                *(
                    (str(value), str(name))
                    for value, name in ContentComment.Tag.choices
                ),
                (self.NO_TAGS, "No tags"),
            ],
        )

    def apply(
        self, request: HttpRequest, queryset: QuerySet, values: list[str]
    ) -> QuerySet:
        match = Q()
        for value in values:
            match |= Q(tags=[]) if value == self.NO_TAGS else Q(tags__contains=[value])
        return queryset.filter(match)


STATUS_FILTER = ChoiceFilter(
    "status",
    "Status",
    lookup="status",
    choices=[(str(value), str(name)) for value, name in ContentComment.Status.choices],
    default=(ContentComment.Status.OPEN.value,),
)


class CommentAgeFilter(ChoiceFilter):
    """Age bands in whole days, counted from the viewer's midnight so the
    bands agree with the dates in the rows."""

    #: Each band's youngest and oldest age in days; the oldest is exclusive,
    #: and None for a band with no upper end.
    BANDS: dict[str, tuple[int, int | None]] = {
        "under-7": (0, 7),
        "7-29": (7, 30),
        "30-89": (30, 90),
        "90-plus": (90, None),
    }

    def __init__(self, key: str, label: str) -> None:
        super().__init__(
            key,
            label,
            choices=[
                ("under-7", "Under 7 days"),
                ("7-29", "7 to 29 days"),
                ("30-89", "30 to 89 days"),
                ("90-plus", "90 days or more"),
            ],
        )

    def apply(
        self, request: HttpRequest, queryset: QuerySet, values: list[str]
    ) -> QuerySet:
        zone = viewer_zone(request)
        tomorrow = datetime.now(zone).date() + timedelta(days=1)

        def start_of(day: date) -> datetime:
            return datetime.combine(day, time.min, tzinfo=zone)

        match = Q()
        for value in values:
            youngest, oldest = self.BANDS[value]
            band = Q(created_at__lt=start_of(tomorrow - timedelta(days=youngest)))
            if oldest is not None:
                band &= Q(created_at__gte=start_of(tomorrow - timedelta(days=oldest)))
            match |= band
        return queryset.filter(match)
