from collections.abc import Callable

import pytest

from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.comms.factories import NotificationFactory
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.form_engine.models import FormProgress
from freedom_ls.learner_interface.notification_urls import (
    course_detail_url,
    quiz_result_url,
)
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.learner_progress.tests.quiz_fixtures import ScoredQuiz, SitQuiz


@pytest.mark.django_db
def test_course_detail_url_points_at_the_course_detail_page(mock_site_context):
    course = CourseFactory()

    assert course_detail_url(course) == reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )


@pytest.fixture
def sitting(
    course_with_scored_quiz: Callable[..., ScoredQuiz], sit_quiz: SitQuiz
) -> FormProgress:
    course, form, question, right_option, _wrong_option = course_with_scored_quiz()
    record = course_progress_record(course, UserFactory())
    return sit_quiz(record, form, question, right_option)


@pytest.mark.django_db
def test_quiz_result_url_points_at_the_results_page_of_the_placement(
    sitting: FormProgress,
) -> None:
    course_attempt = sitting.course_attempt
    course = course_attempt.course_progress.course

    assert quiz_result_url(sitting) == reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )


@pytest.mark.django_db
def test_quiz_result_url_falls_back_to_the_course_when_the_placement_is_gone(
    sitting: FormProgress,
) -> None:
    course_attempt = sitting.course_attempt
    course = course_attempt.course_progress.course
    ContentCollectionItem.objects.filter(pk=course_attempt.collection_item_id).delete()
    sitting.refresh_from_db()

    assert quiz_result_url(sitting) == course_detail_url(course)


COURSE_CATEGORY_URL_NAMES = {
    "course.registered": "learner_interface:course_home",
    "course.restarted": "learner_interface:course_home",
    "course.paused": "learner_interface:course_detail",
    "course.resumed": "learner_interface:course_detail",
    "deadline.extended": "learner_interface:course_detail",
    "deadline.revoked": "learner_interface:course_detail",
    "deadline.approaching": "learner_interface:course_home",
    "deadline.due_today": "learner_interface:course_home",
    "deadline.missed": "learner_interface:course_home",
}


@pytest.mark.django_db
def test_each_course_notification_links_to_its_categorys_page(
    mock_site_context,
) -> None:
    course = CourseFactory()

    links = {
        category: NotificationFactory(category=category, target=course, data={}).url
        for category in COURSE_CATEGORY_URL_NAMES
    }

    wrong = {
        category: links[category]
        for category, url_name in COURSE_CATEGORY_URL_NAMES.items()
        if links[category] != reverse(url_name, kwargs={"course_slug": course.slug})
    }
    assert wrong == {}


@pytest.mark.django_db
def test_a_mark_moderated_notification_links_to_the_quiz_result(
    sitting: FormProgress,
) -> None:
    notification = NotificationFactory(
        category="mark.moderated", target=sitting, data={}
    )
    course = sitting.course_attempt.course_progress.course

    assert notification.url == reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )
