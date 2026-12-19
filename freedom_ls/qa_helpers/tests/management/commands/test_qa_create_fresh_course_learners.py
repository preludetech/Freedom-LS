"""A first run for a new email registers the learner cleanly, and a re-run leaves the same state."""

from __future__ import annotations

import logging
from typing import cast

import pytest
from allauth.account.models import EmailAddress

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import Form, FormProgress, FormStrategy
from freedom_ls.learner_management.models import Learner, LearnerCourseRegistration
from freedom_ls.qa_helpers.tests.seed_identity import identities_that_read_as_test_data
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

# transaction=True so commit hooks run inside the command, as they do on a real database.
pytestmark = [
    pytest.mark.dev_tooling,
    pytest.mark.django_db(transaction=True),
]

EMAIL = "qa-first-run@example.com"


@pytest.fixture
def qa_site(mock_site_context: object) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


def _course_with_quiz() -> tuple[Course, Form]:
    course = cast(Course, CourseFactory())
    quiz = cast(Form, FormFactory(strategy=FormStrategy.QUIZ))
    ContentCollectionItemFactory(collection_object=course, child_object=quiz)
    return course, quiz


def _run(course: Course) -> None:
    call_command(
        "qa_create_fresh_course_learners",
        "DemoDev",
        "--email",
        EMAIL,
        "--course-slug",
        course.slug,
    )


def _assert_learner_ready(course: Course, quiz: Form) -> None:
    user = User.objects.get(email=EMAIL)
    assert user.is_active
    assert EmailAddress.objects.filter(user=user, verified=True, primary=True).exists()
    assert (
        LearnerCourseRegistration._base_manager.filter(
            learner__user=user, course=course
        ).count()
        == 1
    )
    assert not FormProgress._base_manager.filter(user=user, form=quiz).exists()


def test_first_run_for_a_new_email_registers_the_learner_without_a_stray_traceback(
    qa_site: Site, caplog: pytest.LogCaptureFixture
) -> None:
    course, quiz = _course_with_quiz()

    with caplog.at_level(logging.DEBUG):
        _run(course)

    _assert_learner_ready(course, quiz)
    assert [r.getMessage() for r in caplog.records if r.exc_info] == []


def test_second_run_leaves_the_same_state(qa_site: Site) -> None:
    course, quiz = _course_with_quiz()
    _run(course)

    _run(course)

    _assert_learner_ready(course, quiz)


def _run_with(course: Course, *extra: str) -> None:
    call_command(
        "qa_create_fresh_course_learners",
        "DemoDev",
        "--email",
        EMAIL,
        "--course-slug",
        course.slug,
        *extra,
    )


def test_rerun_without_password_keeps_a_changed_password(qa_site: Site) -> None:
    course, _ = _course_with_quiz()
    _run(course)
    user = User.objects.get(email=EMAIL)
    user.set_password("changed-pass-2026")  # pragma: allowlist secret
    user.save(update_fields=["password"])

    _run(course)

    user.refresh_from_db()
    assert user.check_password("changed-pass-2026")  # pragma: allowlist secret


def test_rerun_with_password_replaces_the_password(qa_site: Site) -> None:
    course, _ = _course_with_quiz()
    _run(course)

    _run_with(course, "--password", "replaced-pass-2026")  # pragma: allowlist secret

    user = User.objects.get(email=EMAIL)
    assert user.check_password("replaced-pass-2026")  # pragma: allowlist secret


def test_the_learner_lands_in_your_brand(qa_site: Site) -> None:
    course, _ = _course_with_quiz()

    _run(course)

    learner = Learner._base_manager.get(user__email=EMAIL)
    assert learner.organisation.slug == YOUR_BRAND_SLUG


REAL_EMAIL = "rory.flynn@yourbrand.test"


def _run_for(course: Course, email: str) -> None:
    call_command(
        "qa_create_fresh_course_learners",
        "DemoDev",
        "--email",
        email,
        "--course-slug",
        course.slug,
    )


def test_a_dotted_email_makes_a_first_and_last_name(qa_site: Site) -> None:
    course, _ = _course_with_quiz()

    _run_for(course, REAL_EMAIL)

    user = User.objects.get(email=REAL_EMAIL)
    assert (user.first_name, user.last_name) == ("Rory", "Flynn")
    assert identities_that_read_as_test_data([user]) == []


def test_an_email_without_a_dot_becomes_the_first_name(qa_site: Site) -> None:
    course, _ = _course_with_quiz()

    _run_for(course, "rory@yourbrand.test")

    user = User.objects.get(email="rory@yourbrand.test")
    assert (user.first_name, user.last_name) == ("Rory", "")


def test_a_second_run_adds_no_user(qa_site: Site) -> None:
    course, _ = _course_with_quiz()
    _run_for(course, REAL_EMAIL)
    count = User.objects.filter(email=REAL_EMAIL).count()

    _run_for(course, REAL_EMAIL)

    assert count == 1
    assert User.objects.filter(email=REAL_EMAIL).count() == 1
