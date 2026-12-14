"""The restart seed finds its demo items by content uuid, not by title."""

from __future__ import annotations

from typing import cast
from uuid import UUID

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import Form, FormStrategy
from freedom_ls.learner_management.models import LearnerCourseRegistration
from freedom_ls.qa_helpers.management.commands.qa_create_course_restart_scenario import (
    C1_SLUG,
    C2_SLUG,
)

pytestmark = pytest.mark.dev_tooling

TOPIC_1 = UUID("4d833e14-c954-4879-80c3-d841528fa2da")
MID_QUIZ = UUID("9d27cbca-7111-4571-8389-3399645f73d5")
TOPIC_2 = UUID("af88edc9-edd6-4f81-b0d5-7ea452f3fcd2")
END_QUIZ = UUID("14d26cf3-4f47-4814-8eeb-eacfa1ef09d0")
WELCOME = UUID("0eb87da8-da75-48ee-9477-25a497526ca2")
WHAT_TO_EXPECT = UUID("bf056825-d56f-4407-a6a2-4442ef4f2938")


@pytest.fixture
def qa_site(mock_site_context: object) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


def _quiz(form_id: UUID, title: str) -> Form:
    form = cast(
        Form,
        FormFactory(
            id=form_id,
            title=title,
            strategy=FormStrategy.QUIZ,
            quiz_pass_percentage=50,
        ),
    )
    page = FormPageFactory(form=form)
    question = FormQuestionFactory(form_page=page)
    QuestionOptionFactory(question=question, correct=True, value="right")
    QuestionOptionFactory(question=question, correct=False, value="wrong")
    return form


def _course(slug: str, children: list) -> Course:
    course = cast(Course, CourseFactory(slug=slug))
    for child in children:
        ContentCollectionItemFactory(collection_object=course, child_object=child)
    return course


# transaction=True so commit hooks run inside the command, as they do on a real database.
@pytest.mark.django_db(transaction=True)
def test_seed_finds_items_by_uuid_whatever_their_titles(qa_site: Site) -> None:
    UserFactory(email="demodev@email.com", superuser=True)
    _course(
        C1_SLUG,
        [
            TopicFactory(id=TOPIC_1, title="Renamed opener"),
            _quiz(MID_QUIZ, "Renamed middle check"),
            TopicFactory(id=TOPIC_2, title="Renamed follow-up"),
            _quiz(END_QUIZ, "Renamed final check"),
        ],
    )
    _course(
        C2_SLUG,
        [
            TopicFactory(id=WELCOME, title="Renamed greeting"),
            TopicFactory(id=WHAT_TO_EXPECT, title="Renamed outlook"),
        ],
    )

    call_command("qa_create_course_restart_scenario", "--site-name", "DemoDev")

    assert Form.objects.get(pk=END_QUIZ).time_limit_minutes == 5
    assert LearnerCourseRegistration._base_manager.filter(
        learner__user__email="qa-restart-a@example.com"
    ).exists()
