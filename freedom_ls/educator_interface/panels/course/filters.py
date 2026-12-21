"""The course list's table filters."""

from __future__ import annotations

from panel_framework.filters import ChoiceFilter

from django.db.models import QuerySet, TextChoices
from django.http import HttpRequest

from freedom_ls.content_engine.models import Course

__all__ = [
    "CourseStatus",
    "CourseStatusFilter",
]


class CourseStatus(TextChoices):
    LIVE = "live", "Live"
    RETIRED = "retired", "Retired"


class CourseStatusFilter(ChoiceFilter):
    """Narrows courses to live or retired ones; live only while the parameter is
    absent."""

    def __init__(self) -> None:
        super().__init__(
            "status",
            "Status",
            choices=CourseStatus.choices,
            default=(CourseStatus.LIVE,),
            always_shown=True,
        )

    def apply(
        self, request: HttpRequest, queryset: QuerySet[Course], values: list[str]
    ) -> QuerySet[Course]:
        if {CourseStatus.LIVE, CourseStatus.RETIRED} <= set(values):
            return queryset
        # A course is live while retired_at is null.
        return queryset.filter(retired_at__isnull=values[0] == CourseStatus.LIVE)
