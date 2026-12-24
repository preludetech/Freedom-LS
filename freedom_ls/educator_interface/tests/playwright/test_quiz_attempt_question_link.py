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


def _wait_for_the_paper_scroll_to_have_run(page: Page) -> None:
    # Alpine scrolls while it initialises the element, in the same task.
    page.wait_for_function(
        "document.querySelector('[x-data=questionLinkScroll]')?._x_dataStack"
    )


def _load(page: Page, url: str, last: FormQuestion) -> None:
    """Loads ``url`` as a new document."""
    # A change of hash alone would not load the document again.
    page.goto("about:blank")
    page.goto(url)
    expect(page.locator(f"#question-{last.pk}"), f"no paper at {url}").to_be_attached()
    _wait_for_the_paper_scroll_to_have_run(page)


def _loads_that_name_no_question_stay_at_the_top(
    page: Page, url: str, last: FormQuestion
) -> None:
    for suffix in ("", "#question-0", "#nothing"):
        _load(page, url + suffix, last)
        assert page.evaluate("window.scrollY") == 0, (
            f"the page scrolled on a load ending {suffix!r}"
        )


def _a_question_link_scrolls_below_the_header(
    page: Page, url: str, last: FormQuestion
) -> None:
    _load(page, f"{url}#question-{last.pk}", last)
    assert page.evaluate("window.scrollY") > 0, "question link: the page did not scroll"
    top = page.locator(f"#question-{last.pk}").evaluate(
        "el => el.getBoundingClientRect().top"
    )
    header = page.locator("header.header").evaluate(
        "el => el.getBoundingClientRect().bottom"
    )
    assert top >= header - 1, "question link: the question is under the header"
    assert top < page.evaluate("window.innerHeight"), (
        "question link: the question is below the viewport"
    )


def _a_reload_of_the_paper_does_not_scroll_again(
    page: Page, last: FormQuestion
) -> None:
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
    assert reloaded, "reload: the paper did not come back"
    _wait_for_the_paper_scroll_to_have_run(page)
    assert page.evaluate("window.scrollY") == 0, "reload: the page scrolled again"


def test_a_question_link_scrolls_once_and_a_plain_load_stays_at_the_top(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """The browser looked for the target before the paper arrived, so opening
    a link to one question left the page at the top. A later reload of the
    paper must not scroll the page again, and a load with no hash, or a hash
    naming nothing, leaves the page where it is."""
    page = educator_logged_in_page
    url, last = _long_attempt_url(live_server, educator_user)

    _loads_that_name_no_question_stay_at_the_top(page, url, last)
    _a_question_link_scrolls_below_the_header(page, url, last)
    _a_reload_of_the_paper_does_not_scroll_again(page, last)
