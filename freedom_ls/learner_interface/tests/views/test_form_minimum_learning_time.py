"""A quiz that asks for learning time on the course refuses a new sitting until the
course total reaches it, and its start page says how much is left."""

from __future__ import annotations

from typing import cast

import lxml.html
import pytest

from django.http import HttpResponse
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.form_engine.declarations import declaration_text_hash
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormDeclaration,
    FormProgress,
    FormStrategy,
)
from freedom_ls.learner_interface.tests.helpers import form_attempt
from freedom_ls.learner_progress.factories import TopicProgressFactory
from freedom_ls.learner_progress.models import CourseFormAttempt, TopicProgress
from freedom_ls.learner_progress.tests.helpers import course_progress_record

MINIMUM_MINUTES = 10


def _quiz(**fields: object) -> Form:
    """A one-question quiz."""
    form: Form = FormFactory(
        strategy=FormStrategy.QUIZ, quiz_pass_percentage=70, **fields
    )
    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(form_page=page, type="multiple_choice", order=0)
    QuestionOptionFactory(question=question, correct=True)
    QuestionOptionFactory(question=question, correct=False)
    return form


def _url(name: str, course: Course, index: int = 1, **extra: object) -> str:
    return reverse(
        f"learner_interface:{name}",
        kwargs={"course_slug": course.slug, "index": index, **extra},
    )


def _start_page(course: Course) -> str:
    return _url("view_course_item", course)


def _location(response: HttpResponse) -> str:
    return cast("str", response["Location"])


def _written() -> tuple[int, int, int]:
    return (
        FormProgress.objects.count(),
        CourseFormAttempt.objects.count(),
        FormDeclaration.objects.count(),
    )


def _testids(response: HttpResponse) -> set[str]:
    tree = lxml.html.fromstring(response.content)
    return {str(element) for element in tree.xpath("//@data-testid")}


class Scene:
    """A learner of a course whose quiz asks for ten minutes on the course."""

    def __init__(self, **form_fields: object) -> None:
        self.course: Course = CourseFactory()
        self.form = _quiz(
            minimum_course_learning_minutes=MINIMUM_MINUTES, **form_fields
        )
        self.topic = TopicFactory()
        self.topic_placement: ContentCollectionItem = self.course.items.create(
            child=self.topic, order=0
        )
        self.quiz_placement: ContentCollectionItem = self.course.items.create(
            child=self.form, order=1
        )
        self.user: User = UserFactory()
        self.record = course_progress_record(self.course, self.user)
        self.client = Client()
        self.client.force_login(self.user)

    @property
    def index(self) -> int:
        return 2

    def spend(self, seconds: int | None, *, complete: bool = True) -> None:
        TopicProgressFactory(
            course_progress=self.record,
            collection_item=self.topic_placement,
            topic=self.topic,
            learning_seconds=seconds,
            complete_time="2030-01-01T00:00:00Z" if complete else None,
        )

    def url(self, name: str, **extra: object) -> str:
        return _url(name, self.course, self.index, **extra)


@pytest.fixture
def scene(mock_site_context: object) -> Scene:
    learner = Scene()
    learner.spend(60)
    return learner


@pytest.mark.django_db
def test_form_start_with_a_course_shortfall_redirects_to_the_start_page_and_writes_nothing(
    scene: Scene,
) -> None:
    written = _written()

    response = scene.client.get(scene.url("form_start"))

    assert _location(response) == scene.url("view_course_item")
    assert _written() == written


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["get", "post"])
def test_form_declaration_with_a_course_shortfall_redirects_to_the_start_page(
    mock_site_context: object, method: str
) -> None:
    scene = Scene(requires_declaration=True)
    scene.spend(60)
    written = _written()

    response = getattr(scene.client, method)(
        scene.url("form_declaration"),
        *(
            [
                {
                    "agreed": "on",
                    "typed_name": "Thandi Nkosi",
                    "text_hash": declaration_text_hash(
                        scene.form.effective_declaration_text()
                    ),
                }
            ]
            if method == "post"
            else []
        ),
    )

    assert _location(response) == scene.url("view_course_item")
    assert _written() == written


@pytest.mark.django_db
def test_form_start_with_a_part_shortfall_redirects_to_the_start_page_and_writes_nothing(
    mock_site_context: object,
) -> None:
    course = CourseFactory()
    part = CoursePartFactory(minimum_learning_minutes=MINIMUM_MINUTES)
    course.items.create(child=part, order=0)
    part.items.create(child=_quiz(), order=0)
    user = UserFactory()
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    written = _written()

    response = client.get(_url("form_start", course))

    assert _location(response) == _start_page(course)
    assert _written() == written


@pytest.mark.django_db
def test_form_start_with_the_minimum_met_starts_a_sitting(scene: Scene) -> None:
    scene.record.topic_progress.update(learning_seconds=MINIMUM_MINUTES * 60)

    response = scene.client.get(scene.url("form_start"))

    assert _location(response) != scene.url("view_course_item")
    assert FormProgress.objects.count() == 1


@pytest.mark.django_db
def test_form_start_with_an_open_sitting_resumes_it_despite_the_shortfall(
    scene: Scene,
) -> None:
    form_attempt(scene.course, scene.user, scene.form)

    response = scene.client.get(scene.url("form_start"))

    assert _location(response) != scene.url("view_course_item")


@pytest.mark.django_db
def test_form_fill_page_on_an_open_sitting_is_not_refused(scene: Scene) -> None:
    form_attempt(scene.course, scene.user, scene.form)

    response = scene.client.get(scene.url("form_fill_page", page_number=1))

    assert response.status_code == 200


@pytest.mark.django_db
def test_the_start_page_shows_the_reason_and_a_disabled_start(scene: Scene) -> None:
    response = scene.client.get(scene.url("view_course_item"))

    tree = lxml.html.fromstring(response.content)
    button = tree.xpath("//button[@id='learning-time-start']")[0]
    assert (
        "learning-time-reason" in _testids(response),
        button.get("disabled") is not None,
        button.get("aria-describedby"),
    ) == (True, True, "learning-time-reason")


@pytest.mark.django_db
def test_the_start_page_names_the_time_left_on_the_course(scene: Scene) -> None:
    response = scene.client.get(scene.url("view_course_item"))

    tree = lxml.html.fromstring(response.content)
    reason = tree.xpath("//*[@data-testid='learning-time-reason']")[0]
    assert " ".join(reason.text_content().split()) == (
        "This quiz opens after 9 minutes more learning time on the course. "
        "You have 1 minute of 10 minutes."
    )
    assert "sr-only" in reason.get("class").split()
    assert reason.get("id") == "learning-time-reason"


@pytest.mark.django_db
def test_the_start_page_shows_the_minutes_left_beside_the_disabled_start(
    scene: Scene,
) -> None:
    response = scene.client.get(scene.url("view_course_item"))

    tree = lxml.html.fromstring(response.content)
    status = tree.xpath("//*[@data-testid='learning-time-left']")[0]
    assert " ".join(status.text_content().split()) == "9 min of learning time left"
    assert status.get("aria-hidden") == "true"
    button = tree.xpath("//button[@id='learning-time-start']")[0]
    assert status.getparent() is button.getparent().getparent()


@pytest.mark.django_db
def test_the_start_page_with_the_minimum_met_offers_an_enabled_start(
    scene: Scene,
) -> None:
    scene.record.topic_progress.update(learning_seconds=MINIMUM_MINUTES * 60)

    testids = _testids(scene.client.get(scene.url("view_course_item")))

    assert "start-form-button" in testids
    assert "learning-time-reason" not in testids


@pytest.mark.django_db
def test_the_start_page_with_an_open_sitting_offers_continue_and_no_reason(
    scene: Scene,
) -> None:
    form_attempt(scene.course, scene.user, scene.form)

    testids = _testids(scene.client.get(scene.url("view_course_item")))

    assert "continue-form-button" in testids
    assert "learning-time-reason" not in testids


@pytest.mark.django_db
def test_a_blocked_quiz_shows_no_reason(
    mock_site_context: object,
) -> None:
    scene = Scene()

    response = scene.client.get(scene.url("view_course_item"), follow=True)

    assert "learning-time-reason" not in _testids(response)


@pytest.mark.django_db
def test_a_paused_learner_on_a_completed_quiz_sees_no_reason(scene: Scene) -> None:
    form_attempt(
        scene.course,
        scene.user,
        scene.form,
        completed_time="2030-01-01T00:00:00Z",
        scores={"score": 1, "max_score": 1},
    )
    CoursePauseFactory(course_progress=scene.record)

    testids = _testids(scene.client.get(scene.url("view_course_item")))

    assert "learning-time-reason" not in testids


@pytest.mark.django_db
def test_a_waiting_retry_with_a_shortfall_takes_the_learning_time_button(
    mock_site_context: object,
) -> None:
    scene = Scene(retry_wait_minutes=[60])
    scene.spend(60)
    form_attempt(
        scene.course,
        scene.user,
        scene.form,
        completed_time="2030-01-01T00:00:00Z",
        scores={"score": 0, "max_score": 1},
    )

    response = scene.client.get(scene.url("view_course_item"))

    tree = lxml.html.fromstring(response.content)
    assert len(tree.xpath("//button[@id='learning-time-start']")) == 1


@pytest.mark.django_db
def test_a_ping_on_a_form_page_credits_no_learning_time(
    mock_site_context: object,
) -> None:
    scene = Scene(presence_timeout_seconds=150)
    scene.spend(60)

    response = scene.client.post(scene.url("record_presence_interaction"))

    assert (
        response.json(),
        list(TopicProgress.objects.values_list("learning_seconds", flat=True)),
    ) == ({"seconds_left": 150, "learning_seconds_left": None}, [60])


@pytest.mark.django_db
def test_a_quiz_with_a_presence_rule_shows_one_static_reason(
    mock_site_context: object,
) -> None:
    scene = Scene(presence_timeout_seconds=150)
    scene.spend(60)

    response = scene.client.get(scene.url("view_course_item"))

    tree = lxml.html.fromstring(response.content)
    assert (
        len(tree.xpath("//*[@data-testid='learning-time-reason']")),
        tree.xpath("//*[@data-learning-seconds-left]"),
    ) == (1, [])


@pytest.mark.django_db
def test_a_passed_quiz_with_no_attempt_left_shows_no_reason(
    mock_site_context: object,
) -> None:
    scene = Scene(max_attempts=1)
    scene.spend(60)
    form_attempt(
        scene.course,
        scene.user,
        scene.form,
        completed_time="2030-01-01T00:00:00Z",
        scores={"score": 1, "max_score": 1},
    )

    testids = _testids(scene.client.get(scene.url("view_course_item")))

    assert (
        "start-form-button" in testids or "try-again-button" in testids,
        "learning-time-reason" in testids,
    ) == (False, False)
