"""A re-run replaces the scenario learners' sittings and leaves everyone else's."""

from __future__ import annotations

import logging
from typing import cast

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.accounts.models import User

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.form_engine.models import Form, FormDeclaration, FormProgress
from freedom_ls.learner_management.models import LearnerCourseRegistration
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.qa_helpers.seeded_courses import (
    ASSESSMENT_INTEGRITY_DEFAULT_QUIZ as DEFAULT_DECLARATION_QUIZ,
)
from freedom_ls.qa_helpers.seeded_courses import (
    ASSESSMENT_INTEGRITY_OWN_QUIZ as OWN_DECLARATION_QUIZ,
)
from freedom_ls.qa_helpers.seeded_courses import (
    ASSESSMENT_INTEGRITY_SLUG,
    STOCK_COUNTING_SLUG,
    ensure_assessment_integrity_course,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)

pytestmark = pytest.mark.dev_tooling

PERSONA_MAP = settings.BASE_DIR / ".claude/user-docs/personas.md"


@pytest.fixture
def qa_site(mock_site_context: object) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


def _course() -> Course:
    return ensure_assessment_integrity_course(Site.objects.get_current())


def _course_and_extra_course() -> tuple[Course, Course]:
    return _course(), cast(Course, CourseFactory(slug="qa-extra-course"))


def _run(extra_course_slug: str = ASSESSMENT_INTEGRITY_SLUG) -> None:
    call_command(
        "qa_create_quiz_declaration_scenario",
        "DemoDev",
        "--email-a",
        "qa-a@example.com",
        "--email-b",
        "qa-b@example.com",
        "--email-c",
        "qa-c@example.com",
        "--extra-course-slug",
        extra_course_slug,
    )


@pytest.mark.django_db
def test_rerun_resets_scenario_sittings_and_spares_other_learners(
    qa_site: Site,
) -> None:
    course = _course()
    bystander = cast(CourseProgress, CourseProgressFactory(course=course))
    own_quiz = Form.objects.get(title=OWN_DECLARATION_QUIZ)
    FormProgress.objects.create(user=bystander.learner.user, form=own_quiz)

    _run()
    _run()

    rows = FormProgress._base_manager.filter(form__in=Form.objects.all())
    assert not rows.filter(user__email="qa-a@example.com").exists()
    [open_sitting] = rows.filter(user__email="qa-b@example.com")
    assert open_sitting.completed_time is None
    assert not FormDeclaration._base_manager.filter(form_progress=open_sitting).exists()
    sittings_c = rows.filter(user__email="qa-c@example.com")
    assert sittings_c.count() == 2
    failed = sittings_c.get(form__title=DEFAULT_DECLARATION_QUIZ)
    assert failed.completed_time is not None
    assert failed.passed() is False
    assert FormDeclaration._base_manager.filter(form_progress=failed).exists()
    assert rows.filter(user=bystander.learner.user).count() == 1


# transaction=True so the registration's commit hooks fire inside the command, as they do on
# a real database, and a traceback they log is captured here.
@pytest.mark.django_db(transaction=True)
def test_first_run_with_an_extra_course_logs_no_traceback(
    qa_site: Site, caplog: pytest.LogCaptureFixture
) -> None:
    _, extra_course = _course_and_extra_course()

    with caplog.at_level(logging.DEBUG):
        _run(extra_course.slug)

    assert [r.getMessage() for r in caplog.records if r.exc_info] == []


@pytest.mark.django_db(transaction=True)
def test_second_run_with_an_extra_course_completes_with_one_registration_per_course(
    qa_site: Site, caplog: pytest.LogCaptureFixture
) -> None:
    course, extra_course = _course_and_extra_course()
    _run(extra_course.slug)

    with caplog.at_level(logging.DEBUG):
        _run(extra_course.slug)

    assert [r.getMessage() for r in caplog.records if r.exc_info] == []
    registrations = LearnerCourseRegistration._base_manager.filter(
        learner__user__email="qa-a@example.com"
    )
    assert registrations.filter(course=course).count() == 1
    assert registrations.filter(course=extra_course).count() == 1


@pytest.mark.django_db(transaction=True)
def test_default_learners_read_as_real_people_and_a_rerun_adds_none(
    qa_site: Site,
) -> None:
    call_command("qa_create_quiz_declaration_scenario", "DemoDev")
    first_run = set(User._base_manager.values_list("pk", flat=True))
    call_command("qa_create_quiz_declaration_scenario", "DemoDev")

    users = list(User._base_manager.all())
    assert {user.pk for user in users} == first_run
    assert len(users) == 3
    assert "aisha.khan@yourbrand.test" in {user.email for user in users}
    assert (
        identities_that_read_as_test_data(
            users,
            courses=Course.objects.all(),
            topics=Topic.objects.all(),
            forms=Form.objects.all(),
        )
        == []
    )


@pytest.mark.django_db(transaction=True)
def test_default_run_on_an_empty_site_builds_stock_counting_for_learner_a(
    qa_site: Site,
) -> None:
    call_command("qa_create_quiz_declaration_scenario", "DemoDev")
    call_command("qa_create_quiz_declaration_scenario", "DemoDev")

    assert set(Course.objects.values_list("slug", flat=True)) == {
        ASSESSMENT_INTEGRITY_SLUG,
        STOCK_COUNTING_SLUG,
    }
    registered = LearnerCourseRegistration._base_manager.filter(
        learner__user__email="aisha.khan@yourbrand.test"
    )
    assert set(registered.values_list("course__slug", flat=True)) == {
        ASSESSMENT_INTEGRITY_SLUG,
        STOCK_COUNTING_SLUG,
    }
    assert registered.count() == 2


@pytest.mark.django_db(transaction=True)
def test_signer_of_learner_c_is_their_full_name(qa_site: Site) -> None:
    call_command("qa_create_quiz_declaration_scenario", "DemoDev")

    learner_c = User._base_manager.get(
        pk=FormProgress._base_manager.filter(
            form__title=DEFAULT_DECLARATION_QUIZ
        ).values_list("user", flat=True)[0]
    )
    signers = set(FormDeclaration._base_manager.values_list("typed_name", flat=True))
    assert signers == {f"{learner_c.first_name} {learner_c.last_name}"}


@pytest.mark.django_db(transaction=True)
def test_persona_map_between_runs_leaves_one_user_per_address(
    qa_site: Site,
) -> None:
    call_command("qa_create_quiz_declaration_scenario", "DemoDev")
    call_command("qa_apply_persona_map", str(PERSONA_MAP))
    call_command("qa_create_quiz_declaration_scenario", "DemoDev")

    emails = list(User._base_manager.values_list("email", flat=True))
    assert len(emails) == len(set(emails)) == 3
    assert not [email for email in emails if email.endswith("@persona-map.invalid")]


@pytest.mark.django_db(transaction=True)
def test_seed_runs_with_no_demo_course_and_learner_c_has_a_pass_and_a_fail(
    qa_site: Site,
) -> None:
    call_command("qa_create_quiz_declaration_scenario", "DemoDev")

    learner_c = User._base_manager.get(email="nokuthula.reid@yourbrand.test")
    sittings = FormProgress._base_manager.filter(user=learner_c)
    assert {s.form.title: s.passed() for s in sittings} == {
        OWN_DECLARATION_QUIZ: True,
        DEFAULT_DECLARATION_QUIZ: False,
    }


@pytest.mark.django_db(transaction=True)
def test_the_loading_dock_extra_course_is_built_when_it_does_not_exist(
    qa_site: Site,
) -> None:
    _run("loading-dock-safety")

    assert Course.objects.filter(slug="loading-dock-safety").count() == 1
    assert LearnerCourseRegistration.objects.filter(
        learner__user__email="qa-a@example.com", course__slug="loading-dock-safety"
    ).exists()
