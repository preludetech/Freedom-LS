from typing import cast

import pytest

from django.contrib.sites.models import Site

from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.form_engine.factories import FormFactory, FormQuestionFactory
from freedom_ls.form_engine.models import Form, FormQuestion
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)

pytestmark = pytest.mark.dev_tooling


@pytest.mark.django_db
def test_course_topic_and_form_titles_and_slugs_are_checked(
    mock_site_context: Site,
) -> None:
    course = cast(Course, CourseFactory(title="QA course", slug="a-course"))
    topic = cast(Topic, TopicFactory(title="A topic", slug="a-qa-topic"))
    form = cast(Form, FormFactory(title="Quiz", slug="quiz-qa-one"))

    assert identities_that_read_as_test_data(
        [], courses=[course], topics=[topic], forms=[form]
    ) == ["QA course", "a-qa-topic", "quiz-qa-one"]


@pytest.mark.django_db
def test_form_question_text_is_checked(mock_site_context: Site) -> None:
    question = cast(FormQuestion, FormQuestionFactory(question="A QA question"))

    assert identities_that_read_as_test_data([], form_questions=[question]) == [
        "A QA question"
    ]


@pytest.mark.django_db
def test_real_looking_content_reports_nothing(mock_site_context: Site) -> None:
    course = cast(
        Course, CourseFactory(title="Ground school refresher", slug="ground-school")
    )
    question = cast(
        FormQuestion, FormQuestionFactory(question="Which instrument shows altitude?")
    )

    assert (
        identities_that_read_as_test_data(
            [], courses=[course], form_questions=[question]
        )
        == []
    )
