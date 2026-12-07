"""URL builders for notification categories that target learner_interface objects.

Kept beside the URL each builder reverses, so freedom_ls.comms never needs to know
which app owns which route.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.urls import reverse

from freedom_ls.learner_interface.utils import index_for_collection_item
from freedom_ls.learner_progress.models import CourseFormAttempt

if TYPE_CHECKING:
    from freedom_ls.content_engine.models import Course
    from freedom_ls.form_engine.models import FormProgress


def course_home_url(course: Course) -> str:
    return reverse("learner_interface:course_home", kwargs={"course_slug": course.slug})


def course_detail_url(course: Course) -> str:
    return reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )


def quiz_result_url(sitting: FormProgress) -> str:
    """The results page of the placement `sitting` was sat at, or the course
    page when the placement has been removed from the course."""
    course_attempt = CourseFormAttempt.objects.select_related(
        "course_progress__course", "collection_item"
    ).get(form_progress=sitting)
    course = course_attempt.course_progress.course
    collection_item = course_attempt.collection_item
    index = (
        index_for_collection_item(course, collection_item)
        if collection_item is not None
        else None
    )
    if index is None:
        return course_detail_url(course)
    return reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": index},
    )
