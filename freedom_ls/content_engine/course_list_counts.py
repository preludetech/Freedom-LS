"""The counts the course list shows that other apps add.

Each is a count over one relation of Course, under a column header. An app built
on top of content_engine registers its count from its `AppConfig.ready()`, so
content_engine names none of its models.
"""

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from django.apps import apps
from django.db.models import Count, QuerySet

from freedom_ls.content_engine.models import Course


@dataclass(frozen=True)
class CourseListCount:
    header: str
    relation: str
    """A relation of Course to count."""
    app: str
    """The `AppConfig.name` of the app that owns the relation."""

    @property
    def attr(self) -> str:
        """The name of the count on each course of an annotated query."""
        return f"{self.relation}_count"


# Keyed by relation, so an app whose ready() runs twice keeps one entry.
_counts: dict[str, CourseListCount] = {}


def register_course_list_count(header: str, relation: str, *, app: str) -> None:
    """Show the number of `relation` rows of each course, under `header`."""
    _counts[relation] = CourseListCount(header, relation, app)


def course_list_counts() -> list[CourseListCount]:
    """The registered counts whose app is installed, in registration order."""
    return [count for count in _counts.values() if apps.is_installed(count.app)]


def annotate_course_list_counts(courses: QuerySet[Course]) -> QuerySet[Course]:
    """`courses`, each carrying every registered count under its `attr`."""
    return courses.annotate(
        **{c.attr: Count(c.relation, distinct=True) for c in course_list_counts()}
    )


@contextmanager
def use_course_list_counts(counts: Iterable[CourseListCount]) -> Iterator[None]:
    """Swap the registered counts for `counts`, and restore them afterwards."""
    global _counts
    previous = _counts
    _counts = {count.relation: count for count in counts}
    try:
        yield
    finally:
        _counts = previous
