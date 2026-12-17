"""Retire content the way a content save does, for seeds that need retired rows.

A seed runs outside a request, so there is no site context, and it must reach rows the
default managers hide once they are retired. Every lookup here goes through
``_base_manager`` and is scoped by pk or course and by the course's site, so a row with
the same uuid on another site is never read or stamped.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Model, QuerySet
from django.utils import timezone

from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    Topic,
)
from freedom_ls.content_engine.signals import course_retirement_changed
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormQuestion,
    QuestionOption,
)
from freedom_ls.learner_management.models import CohortCourseRegistration
from freedom_ls.reports.screen_cache import forget_cohort


@dataclass(frozen=True)
class RetirementSet:
    """Rows retired together, and the course whose learners' progress they change."""

    course: Course
    rows: tuple[QuerySet[Model], ...]


def _placed_child_ids(collection_ids: Iterable[UUID], site_id: int) -> list[UUID]:
    return list(
        ContentCollectionItem._base_manager.filter(
            collection_id__in=list(collection_ids), site_id=site_id
        ).values_list("child_id", flat=True)
    )


def course_rows(course: Course) -> RetirementSet:
    """The course and everything under it: its parts, every topic and form it places
    (directly or through a part), and each form's pages, content blocks, questions
    and options."""
    site_id = course.site_id
    part_type = ContentType.objects.get_for_model(CoursePart)
    part_ids = list(
        ContentCollectionItem._base_manager.filter(
            collection_id=course.pk, child_type=part_type, site_id=site_id
        ).values_list("child_id", flat=True)
    )
    child_ids = _placed_child_ids([course.pk, *part_ids], site_id)
    form_ids = list(
        Form._base_manager.filter(pk__in=child_ids, site_id=site_id).values_list(
            "pk", flat=True
        )
    )
    return RetirementSet(
        course,
        (
            Course._base_manager.filter(pk=course.pk, site_id=site_id),
            CoursePart._base_manager.filter(pk__in=part_ids, site_id=site_id),
            Topic._base_manager.filter(pk__in=child_ids, site_id=site_id),
            Form._base_manager.filter(pk__in=form_ids),
            FormPage._base_manager.filter(form_id__in=form_ids),
            FormContent._base_manager.filter(form_page__form_id__in=form_ids),
            FormQuestion._base_manager.filter(form_page__form_id__in=form_ids),
            QuestionOption._base_manager.filter(
                question__form_page__form_id__in=form_ids
            ),
        ),
    )


def topic_rows(course: Course, topic: Topic) -> RetirementSet:
    """The topic alone."""
    return RetirementSet(
        course, (Topic._base_manager.filter(pk=topic.pk, site_id=course.site_id),)
    )


def question_rows(course: Course, question: FormQuestion) -> RetirementSet:
    """The question and its options."""
    return RetirementSet(
        course,
        (
            FormQuestion._base_manager.filter(pk=question.pk, site_id=course.site_id),
            QuestionOption._base_manager.filter(
                question_id=question.pk, site_id=course.site_id
            ),
        ),
    )


def option_rows(course: Course, option: QuestionOption) -> RetirementSet:
    """The option alone."""
    return RetirementSet(
        course,
        (QuestionOption._base_manager.filter(pk=option.pk, site_id=course.site_id),),
    )


def _announce(courses: Iterable[Course]) -> None:
    """Tell progress that each course's learning path changed, so every record of it is
    recalculated against the live items."""
    for course in courses:
        course_retirement_changed.send(sender=Course, site=course.site, course=course)


def retire(sets: Sequence[RetirementSet]) -> datetime:
    """Stamp every live row in `sets` with one retired_at, as a content save does.

    One stamp for everything: a retired course's report counts an item out only when
    its stamp is earlier than the course's, so a course and its rows must match.
    Rows already retired keep the stamp they have. When no row needed stamping, returns
    the latest stamp the rows carry, so a caller reports a time the database holds.
    """
    stamp = timezone.now()
    changed: dict[UUID, Course] = {}
    carried: list[datetime] = []
    with transaction.atomic():
        for retirement_set in sets:
            for rows in retirement_set.rows:
                # update() skips auto_now, and readers find changed rows by updated_at.
                if rows.filter(retired_at__isnull=True).update(
                    retired_at=stamp, updated_at=stamp
                ):
                    changed[retirement_set.course.pk] = retirement_set.course
                carried.extend(
                    rows.filter(retired_at__isnull=False).values_list(
                        "retired_at", flat=True
                    )
                )
        _announce(changed.values())
        cohorts = set(
            CohortCourseRegistration._base_manager.filter(
                course_id__in=changed.keys()
            ).values_list("site_id", "cohort_id")
        )

        def forget_reports() -> None:
            for site_id, cohort_id in cohorts:
                forget_cohort(site_id, cohort_id)

        # After commit, so no reader caches the report from the rows before the stamp.
        transaction.on_commit(forget_reports)
    if not changed and carried:
        return max(carried)
    return stamp


@contextmanager
def written_before_retirement(courses: Sequence[Course]) -> Iterator[None]:
    """Clear the courses' retire stamps while the caller writes learner work, then put
    each row's own stamp back by pk before the transaction commits.

    A new sitting is never served retired questions and only live items count towards
    progress, so work recorded on retired content has to be written against the
    content as it stood. No other connection sees the rows un-retired.

    On exit each course whose stamps were restored is announced, so the records
    written inside end where records written before the retirement end once the
    retirement recalculates them. A course with nothing completable left keeps its
    records as they are.

    Rows the caller already holds still carry their old ``retired_at``, so re-fetch
    them after entering.
    """
    with transaction.atomic():
        stamps: list[tuple[Course, type[Model], list[tuple[UUID, datetime]]]] = []
        for course in courses:
            for rows in course_rows(course).rows:
                retired = rows.filter(retired_at__isnull=False)
                stamps.append(
                    (course, rows.model, list(retired.values_list("pk", "retired_at")))
                )
                # updated_at untouched: the row is back as it was before commit.
                retired.update(retired_at=None)
        yield
        for _course, model, pairs in stamps:
            for pk, retired_at in pairs:
                model._base_manager.filter(pk=pk).update(retired_at=retired_at)
        _announce(
            {course.pk: course for course, _model, pairs in stamps if pairs}.values()
        )
