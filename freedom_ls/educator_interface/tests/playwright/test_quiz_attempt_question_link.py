"""A link to one question of an attempt review scrolls to that question once
the lazily loaded paper arrives."""

from __future__ import annotations

from typing import cast

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser
from django.utils import timezone

from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
)
from freedom_ls.form_engine.models import FormProgress, FormQuestion, FormStrategy
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.learner_progress.factories import CourseFormAttemptFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.factories import OrganisationFactory

from .helpers import interface_url

pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

QUESTION_COUNT = 12


def _long_attempt_url(
    live_server: LiveServer, educator: AbstractBaseUser
) -> tuple[str, FormQuestion]:
    """The review URL of a completed quiz tall enough to scroll, and its last question."""
    organisation = OrganisationFactory(name="Org A")
    form = FormFactory(strategy=FormStrategy.QUIZ)
    page = FormPageFactory(form=form, order=1)
    questions = [
        cast(
            FormQuestion,
            FormQuestionFactory(
                form_page=page,
                question=f"Question text {n}",
                order=n,
                type="short_text",
            ),
        )
        for n in range(1, QUESTION_COUNT + 1)
    ]
    learner = LearnerFactory(organisation=organisation)
    course = CourseFactory()
    LearnerCourseRegistrationFactory(learner=learner, course=course)
    attempt = CourseFormAttemptFactory(
        form=form,
        course_progress=CourseProgress.objects.get(learner=learner, course=course),
        form_progress__completed_time=timezone.now(),
        form_progress__scores={"score": 0, "max_score": QUESTION_COUNT},
        collection_item__order=0,
    )
    for question in questions:
        QuestionAnswerFactory(form_progress=attempt.form_progress, question=question)
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator, "organisation_admin", organisation)
    assign_role(grantor, educator, "question_bank_viewer", organisation)
    sitting = cast(FormProgress, attempt.form_progress)
    url = interface_url(live_server, organisation.slug, f"quiz-attempts/{sitting.pk}")
    return url, questions[-1]


def test_a_question_link_scrolls_to_that_question_once_the_paper_loads(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """The browser looked for the target before the paper arrived, so opening
    a link to one question left the page at the top. A later reload of the
    paper must not scroll the page again."""
    page = educator_logged_in_page
    url, last = _long_attempt_url(live_server, educator_user)
    target = page.locator(f"#question-{last.pk}")

    page.goto(f"{url}#question-{last.pk}")
    expect(target).to_be_attached()
    page.wait_for_function("window.scrollY > 0")
    top = target.evaluate("el => el.getBoundingClientRect().top")
    header = page.locator("header.header").evaluate(
        "el => el.getBoundingClientRect().bottom"
    )
    assert top >= header - 1
    assert top < page.evaluate("window.innerHeight")

    page.evaluate("window.scrollTo(0, 0)")
    reloaded = page.evaluate(
        """async (id) => {
            const region = document.querySelector(
                `#${id}`).closest('div[id]:not([id^="question-"])');
            await htmx.ajax('GET', location.pathname + '?loaded=1',
                {target: '#' + region.id, swap: 'outerHTML'});
            return document.querySelector(`#${id}`) !== null;
        }""",
        f"question-{last.pk}",
    )
    assert reloaded
    page.wait_for_timeout(300)
    assert page.evaluate("window.scrollY") == 0


def test_a_paper_without_a_question_hash_stays_at_the_top(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """With no hash, or a hash naming nothing, loading the paper leaves the page where it is."""
    page = educator_logged_in_page
    url, last = _long_attempt_url(live_server, educator_user)
    for suffix in ("", "#question-0", "#nothing"):
        page.goto(url + suffix)
        expect(page.locator(f"#question-{last.pk}")).to_be_attached()
        page.wait_for_timeout(300)
        assert page.evaluate("window.scrollY") == 0
