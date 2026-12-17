"""The retire step stamps a course's rows with one retired_at and tells progress and
reports, and leaves rows of other courses and sites alone."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import cast
from unittest import mock

import pytest

from django.contrib.sites.models import Site
from django.db.models import Model
from django.utils import timezone

from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, CoursePart, Topic
from freedom_ls.content_engine.signals import course_retirement_changed
from freedom_ls.form_engine.factories import (
    FormContentFactory,
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormQuestion,
    QuestionOption,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    LearnerCourseRegistrationFactory,
)
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.qa_helpers.management.commands.qa_create_retired_content_scenario import (
    _sit_quiz_before_retirement,
)
from freedom_ls.qa_helpers.retirement import (
    course_rows,
    option_rows,
    question_rows,
    retire,
    topic_rows,
    written_before_retirement,
)
from freedom_ls.reports import screen_cache
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.retire import retire as stamp_row

pytestmark = pytest.mark.dev_tooling


@dataclass
class BuiltCourse:
    course: Course
    part: CoursePart
    part_topic: Topic
    form: Form
    page: FormPage
    block: FormContent
    question: FormQuestion
    other_question: FormQuestion
    option: QuestionOption
    other_option: QuestionOption

    def every_row(self) -> list[Model]:
        return [
            self.course,
            self.part,
            self.part_topic,
            self.form,
            self.page,
            self.block,
            self.question,
            self.other_question,
            self.option,
            self.other_option,
        ]


def _build_course(site: Site | None = None) -> BuiltCourse:
    extra = {} if site is None else {"site": site}
    course = cast(Course, CourseFactory(**extra))
    part = cast(CoursePart, CoursePartFactory(**extra))
    ContentCollectionItemFactory(
        collection_object=course, child_object=part, order=0, **extra
    )
    part_topic = cast(Topic, TopicFactory(**extra))
    ContentCollectionItemFactory(
        collection_object=part, child_object=part_topic, order=0, **extra
    )
    form = cast(Form, FormFactory(**extra))
    ContentCollectionItemFactory(
        collection_object=course, child_object=form, order=1, **extra
    )
    page = cast(FormPage, FormPageFactory(form=form, **extra))
    block = cast(FormContent, FormContentFactory(form_page=page, **extra))
    question = cast(FormQuestion, FormQuestionFactory(form_page=page, **extra))
    other_question = cast(FormQuestion, FormQuestionFactory(form_page=page, **extra))
    option = cast(QuestionOption, QuestionOptionFactory(question=question, **extra))
    other_option = cast(
        QuestionOption, QuestionOptionFactory(question=other_question, **extra)
    )
    return BuiltCourse(
        course,
        part,
        part_topic,
        form,
        page,
        block,
        question,
        other_question,
        option,
        other_option,
    )


def _retired_at(row: Model) -> datetime | None:
    reloaded = type(row)._base_manager.get(pk=row.pk)
    retired_at: datetime | None = reloaded.retired_at
    return retired_at


def _updated_at(row: Model) -> datetime:
    updated_at: datetime = type(row)._base_manager.get(pk=row.pk).updated_at
    return updated_at


def _retired_ats(rows: list[Model]) -> set[datetime | None]:
    return {_retired_at(row) for row in rows}


def _registered_record(course: Course) -> CourseProgress:
    """The record registering a learner creates on commit, as the app makes it."""
    registration = LearnerCourseRegistrationFactory(course=course)
    return CourseProgress._base_manager.get(learner_registration=registration)


@pytest.fixture
def announced() -> Iterator[list[Course]]:
    courses: list[Course] = []

    def receiver(sender: object, course: Course, **kwargs: object) -> None:
        courses.append(course)

    course_retirement_changed.connect(receiver, weak=False, dispatch_uid="test")
    yield courses
    course_retirement_changed.disconnect(dispatch_uid="test")


@pytest.mark.django_db(transaction=True)
def test_retiring_a_course_stamps_every_row_under_it_with_one_time(
    mock_site_context: Site,
) -> None:
    built = _build_course()

    stamp = retire([course_rows(built.course)])

    assert _retired_ats(built.every_row()) == {stamp}
    assert {_updated_at(row) for row in built.every_row()} == {stamp}


@pytest.mark.django_db(transaction=True)
def test_a_row_retired_earlier_keeps_its_stamp(mock_site_context: Site) -> None:
    built = _build_course()
    earlier = timezone.now() - timedelta(days=3)
    stamp_row(built.part_topic, earlier)

    stamp = retire([course_rows(built.course)])

    assert _retired_at(built.part_topic) == earlier
    assert _retired_at(built.course) == stamp


@pytest.mark.django_db(transaction=True)
def test_retiring_again_returns_the_stamp_the_rows_carry(
    mock_site_context: Site,
) -> None:
    """A second retire used to return the current time, a stamp no row carried."""
    built = _build_course()
    first = retire([course_rows(built.course)])

    second = retire([course_rows(built.course)])

    assert second == first
    assert _retired_ats(built.every_row()) == {second}


@pytest.mark.django_db(transaction=True)
def test_a_course_retired_whole_already_is_not_announced(
    mock_site_context: Site, announced: list[Course]
) -> None:
    built = _build_course()
    retire([course_rows(built.course)])
    announced.clear()

    retire([course_rows(built.course)])

    assert announced == []


@pytest.mark.django_db(transaction=True)
def test_a_retired_course_is_announced_once(
    mock_site_context: Site, announced: list[Course]
) -> None:
    built = _build_course()

    retire([course_rows(built.course), topic_rows(built.course, built.part_topic)])

    assert announced == [built.course]


@pytest.mark.django_db(transaction=True)
def test_retiring_a_question_stamps_it_and_its_options_only(
    mock_site_context: Site,
) -> None:
    built = _build_course()

    stamp = retire([question_rows(built.course, built.question)])

    assert _retired_ats([built.question, built.option]) == {stamp}
    assert _retired_ats([built.other_question, built.other_option, built.form]) == {
        None
    }


@pytest.mark.django_db(transaction=True)
def test_retiring_an_option_stamps_that_option_only(mock_site_context: Site) -> None:
    built = _build_course()

    stamp = retire([option_rows(built.course, built.option)])

    assert _retired_at(built.option) == stamp
    assert _retired_at(built.question) is None


@pytest.mark.django_db(transaction=True)
def test_a_cohorts_cached_report_is_gathered_afresh_after_a_retirement(
    mock_site_context: Site,
) -> None:
    built = _build_course()
    cohort = CohortFactory()
    CohortCourseRegistrationFactory(cohort=cohort, course=built.course)
    with mock.patch.object(
        screen_cache,
        "gather_cohort_report_data",
        wraps=screen_cache.gather_cohort_report_data,
    ) as gather:
        screen_cache.cached_cohort_report(cohort)
        retire([course_rows(built.course)])

        screen_cache.cached_cohort_report(cohort)

    assert gather.call_count == 2


@pytest.mark.django_db(transaction=True)
def test_a_course_on_another_site_is_neither_stamped_nor_announced(
    mock_site_context: Site, announced: list[Course]
) -> None:
    built = _build_course()
    other_site = cast(Site, SiteFactory(name="Other", domain="other.test"))
    elsewhere = _build_course(other_site)
    organisation = OrganisationFactory(site=other_site)
    cohort = CohortFactory(site=other_site, organisation=organisation)
    CohortCourseRegistrationFactory(
        cohort=cohort, course=elsewhere.course, site=other_site
    )

    retire([course_rows(built.course)])

    assert _retired_ats(elsewhere.every_row()) == {None}
    assert announced == [built.course]


@pytest.mark.django_db(transaction=True)
def test_every_row_gets_its_own_stamp_back_after_the_block(
    mock_site_context: Site,
) -> None:
    built = _build_course()
    first = timezone.now() - timedelta(days=5)
    second = timezone.now() - timedelta(days=2)
    stamp_row(built.part_topic, first)
    stamp_row(built.question, second)

    with written_before_retirement([built.course]):
        inside = _retired_ats([built.part_topic, built.question])

    assert inside == {None}
    assert _retired_at(built.part_topic) == first
    assert _retired_at(built.question) == second
    assert _retired_at(built.course) is None


@pytest.mark.django_db(transaction=True)
def test_a_completion_inside_the_block_is_recalculated_when_the_stamps_return(
    mock_site_context: Site,
) -> None:
    course = cast(Course, CourseFactory())
    first = cast(Topic, TopicFactory())
    second = cast(Topic, TopicFactory())
    ContentCollectionItemFactory(collection_object=course, child_object=first, order=0)
    second_item = ContentCollectionItemFactory(
        collection_object=course, child_object=second, order=1
    )
    record = _registered_record(course)
    stamp_row(second)

    with written_before_retirement([course]):
        completion = TopicProgress._base_manager.create(
            course_progress=record,
            collection_item=second_item,
            topic=second,
            site_id=record.site_id,
        )
        completion.complete_time = timezone.now()
        completion.save()
        inside = CourseProgress._base_manager.get(pk=record.pk).progress_percentage

    after = CourseProgress._base_manager.get(pk=record.pk).progress_percentage
    assert inside == 50
    assert after == 0


@pytest.mark.django_db(transaction=True)
def test_a_sitting_completed_inside_the_block_was_asked_the_retired_question(
    mock_site_context: Site,
) -> None:
    built = _build_course()
    QuestionOption._base_manager.filter(
        pk__in=[built.option.pk, built.other_option.pk]
    ).update(correct=True)
    record = _registered_record(built.course)
    stamp_row(built.question)
    stamp_row(built.option)

    with written_before_retirement([built.course]):
        sitting = _sit_quiz_before_retirement(
            record.learner.user, built.course, built.form, {}, mock_site_context
        )

    assert str(built.question.pk) in json.dumps(sitting.asked)
    assert _retired_at(built.question) is not None


@pytest.mark.django_db(transaction=True)
def test_an_error_inside_the_block_leaves_the_stamps_as_they_were(
    mock_site_context: Site,
) -> None:
    built = _build_course()
    earlier = timezone.now() - timedelta(days=3)
    stamp_row(built.part_topic, earlier)

    with pytest.raises(RuntimeError), written_before_retirement([built.course]):
        raise RuntimeError("seed failed")

    assert _retired_at(built.part_topic) == earlier
