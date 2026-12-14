"""The structure variants seed builds in Your Brand and is safe to run twice."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.models import (
    FormQuestion,
    FormQuestionVersion,
    save_question_version,
)
from freedom_ls.learner_management.models import CohortCourseRegistration
from freedom_ls.qa_helpers.management.commands import (
    qa_create_course_structure_variants as seed,
)
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def qa_site(mock_site_context) -> Site:
    site: Site = mock_site_context
    return site


@pytest.fixture
def seeded_site(qa_site: Site) -> Site:
    call_command("qa_create_course_content_preview", site_name=qa_site.name)
    call_command("qa_create_course_structure_variants", site_name=qa_site.name)
    call_command("qa_create_course_structure_variants", site_name=qa_site.name)
    return qa_site


def _version_every_question() -> None:
    for question in FormQuestion._base_manager.all():
        save_question_version(question, list(question.options.all()), "")


def test_structure_variants_rerun_removes_forms_whose_questions_have_versions(qa_site):
    call_command("qa_create_course_content_preview", site_name=qa_site.name)
    call_command("qa_create_course_structure_variants", site_name=qa_site.name)
    _version_every_question()
    versioned = set(
        FormQuestionVersion.unfiltered.values_list("question_id", flat=True)
    )

    call_command("qa_create_course_structure_variants", site_name=qa_site.name)

    assert versioned
    assert FormQuestion._base_manager.filter(pk__in=versioned).count() < len(versioned)


def test_a_second_run_makes_one_course_and_registration_each(
    seeded_site: Site,
) -> None:
    assert Course.objects.filter(slug__in=seed.ALL_SLUGS).count() == len(seed.ALL_SLUGS)
    assert CohortCourseRegistration.objects.filter(
        course__slug__in=seed.ALL_SLUGS
    ).count() == len(seed.ALL_SLUGS)


def test_the_courses_are_registered_to_a_cohort_in_your_brand(
    seeded_site: Site,
) -> None:
    registrations = CohortCourseRegistration.objects.filter(
        course__slug__in=seed.ALL_SLUGS
    )

    assert {r.cohort.organisation.slug for r in registrations} == {YOUR_BRAND_SLUG}


def test_no_course_title_reads_as_test_data(seeded_site: Site) -> None:
    titles = Course.objects.filter(slug__in=seed.ALL_SLUGS).values_list(
        "title", flat=True
    )

    assert [title for title in titles if "QA" in title] == []
