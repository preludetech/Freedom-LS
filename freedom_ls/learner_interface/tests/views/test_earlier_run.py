"""A learner write that reaches a run a restart has closed is refused.

Every learner view resolves its record from the course, so a request only meets
an earlier run when a restart commits between that lookup and its write. The
tests stand in for that race by resolving the earlier record in the view.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast
from unittest.mock import patch

import lxml.html
import pytest
from pytest_django.fixtures import DjangoCaptureOnCommitCallbacks
from pytest_mock import MockerFixture

from django.http import HttpResponse
from django.template.loader import render_to_string
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_progress.factories import CourseFormAttemptFactory
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.learner_progress.tests.helpers import (
    course_progress_record,
    individual_run,
)

pytestmark = pytest.mark.django_db

FORM_INDEX = 2


@dataclass(frozen=True)
class Write:
    route: str
    method: str
    kwargs: dict[str, object]
    data: dict[str, str]


WRITES = {
    "topic_complete": Write(
        "view_course_item", "post", {"index": 1}, {"mark_complete": "1"}
    ),
    "form_start": Write("form_start", "get", {"index": FORM_INDEX}, {}),
    "form_page": Write(
        "form_fill_page", "post", {"index": FORM_INDEX, "page_number": 1}, {}
    ),
    "submit_and_exit": Write("form_submit_and_exit", "post", {"index": FORM_INDEX}, {}),
    "save_and_exit": Write("form_save_and_exit", "post", {"index": FORM_INDEX}, {}),
    "course_finish": Write("course_finish", "get", {}, {}),
    "revision_answer": Write("course_revision_answer", "post", {}, {}),
    "revision_guessed": Write("course_revision_guessed", "post", {}, {}),
}


@pytest.fixture
def earlier_run(
    mock_site_context: object, client: Client, mocker: MockerFixture
) -> tuple[CourseProgress, str]:
    """A learner's closed run, which the player's record lookup still returns."""
    user = UserFactory()
    course = CourseFactory()
    form = FormFactory()
    FormQuestionFactory(form_page=FormPageFactory(form=form, order=0), order=0)
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=0
    )
    ContentCollectionItemFactory(collection_object=course, child_object=form, order=1)
    record = course_progress_record(course, user)
    restart_course(record.learner, course, actor=UserFactory(), reason="Fresh start")
    CourseFormAttemptFactory(
        course_progress=record,
        collection_item=ContentCollectionItem.objects.get(
            collection_id=course.pk, child_id=form.pk
        ),
        form=form,
    )
    mocker.patch(
        "freedom_ls.learner_interface.views._ensure_player_course_progress",
        return_value=record,
    )
    mocker.patch(
        "freedom_ls.learner_interface.views.course_progress_for", return_value=record
    )
    client.force_login(user)
    return record, str(course.slug)


def _send(
    client: Client, course_slug: str, write: Write, **headers: str
) -> HttpResponse:
    url = reverse(
        f"learner_interface:{write.route}",
        kwargs={"course_slug": course_slug, **write.kwargs},
    )
    if write.method == "post":
        return cast("HttpResponse", client.post(url, write.data, **headers))
    return cast("HttpResponse", client.get(url, **headers))


@pytest.mark.parametrize("write", WRITES.values(), ids=WRITES.keys())
def test_an_htmx_write_to_an_earlier_run_gets_a_422_and_writes_nothing(
    earlier_run: tuple[CourseProgress, str], client: Client, write: Write
) -> None:
    record, course_slug = earlier_run
    before = CourseProgress._base_manager.filter(pk=record.pk).values().get()

    response = _send(client, course_slug, write, HTTP_HX_REQUEST="true")

    assert response.status_code == 422
    body = lxml.html.fragment_fromstring(response.content.decode().strip())
    assert body.get("data-tone") == "error"
    assert CourseProgress._base_manager.filter(pk=record.pk).values().get() == before
    assert not TopicProgress._base_manager.filter(course_progress=record).exists()


def test_a_plain_write_to_an_earlier_run_redirects_to_the_course_home(
    earlier_run: tuple[CourseProgress, str], client: Client
) -> None:
    _, course_slug = earlier_run

    response = _send(client, course_slug, WRITES["topic_complete"])

    assert response.status_code == 302
    assert response["Location"] == reverse(
        "learner_interface:course_home", kwargs={"course_slug": course_slug}
    )


@pytest.mark.django_db
def test_completing_the_new_run_fires_course_completed_with_the_new_records_id(
    mock_site_context: object,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    client: Client,
) -> None:
    previous_record = individual_run(django_capture_on_commit_callbacks)
    learner = previous_record.learner
    CourseProgress.objects.filter(pk=previous_record.pk).update(
        completed_time=timezone.now()
    )
    new = restart_course(
        learner, previous_record.course, actor=UserFactory(), reason="Again"
    )
    new_record = CourseProgress.objects.get(learner_registration=new)
    client.force_login(learner.user)

    with (
        patch("freedom_ls.webhooks.events.fire_webhook_event") as mock_fire,
        django_capture_on_commit_callbacks(execute=True),
    ):
        client.get(
            reverse(
                "learner_interface:course_finish",
                kwargs={"course_slug": previous_record.course.slug},
            )
        )

    event_type, payload = mock_fire.call_args.args
    assert (event_type, payload["course_progress_id"]) == (
        "course.completed",
        str(new_record.pk),
    )


def test_a_refusal_message_holding_markup_is_shown_as_text() -> None:
    html = render_to_string(
        "learner_interface/partials/refused_request.html",
        {"message": "<b>closed</b>"},
    )

    body = lxml.html.fragment_fromstring(html.strip())
    assert body.text_content().strip() == "<b>closed</b>"
    assert not body.cssselect("b")
