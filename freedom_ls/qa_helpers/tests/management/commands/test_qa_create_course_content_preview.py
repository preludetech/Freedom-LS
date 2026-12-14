"""The content preview seed builds in Your Brand and Northwind Logistics and is safe to run twice."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course, CoursePart
from freedom_ls.form_engine.models import (
    FormQuestion,
    FormQuestionVersion,
    save_question_version,
)
from freedom_ls.learner_management.models import Cohort, CohortMembership
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands import (
    qa_create_course_content_preview as seed,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def qa_site(mock_site_context) -> Site:
    site: Site = mock_site_context
    return site


SEED_EMAILS = [seed.LEARNER_EMAIL, seed.OTHER_LEARNER_EMAIL, seed.OTHER_EDUCATOR_EMAIL]


@pytest.fixture
def seeded_site(qa_site: Site) -> Site:
    call_command("qa_create_course_content_preview", site_name=qa_site.name)
    call_command("qa_create_course_content_preview", site_name=qa_site.name)
    return qa_site


def _version_every_question() -> None:
    for question in FormQuestion._base_manager.all():
        save_question_version(question, list(question.options.all()), "")


def test_content_preview_rerun_removes_forms_whose_questions_have_versions(qa_site):
    call_command("qa_create_course_content_preview", site_name=qa_site.name)
    _version_every_question()
    versioned = set(
        FormQuestionVersion.unfiltered.values_list("question_id", flat=True)
    )

    call_command("qa_create_course_content_preview", site_name=qa_site.name)

    assert versioned
    assert not FormQuestion._base_manager.filter(pk__in=versioned).exists()


def test_a_second_run_makes_one_row_per_person_cohort_and_course(
    seeded_site: Site,
) -> None:
    assert User.objects.filter(email__in=SEED_EMAILS).count() == len(SEED_EMAILS)
    assert Cohort.objects.filter(name=seed.DEMODEV_COHORT).count() == 1
    assert Cohort.objects.filter(name=seed.OTHER_ORG_COHORT).count() == 1
    assert (
        CohortMembership.objects.filter(
            cohort__name__in=[seed.DEMODEV_COHORT, seed.OTHER_ORG_COHORT]
        ).count()
        == 2
    )
    assert Course.objects.filter(slug__in=seed.ALL_SLUGS).count() == len(seed.ALL_SLUGS)


def test_the_data_is_in_your_brand_and_northwind_logistics(seeded_site: Site) -> None:
    home_cohort = Cohort.objects.get(name=seed.DEMODEV_COHORT)
    other_cohort = Cohort.objects.get(name=seed.OTHER_ORG_COHORT)
    other_course = Course.objects.get(slug=seed.OTHER_SLUG)

    assert home_cohort.organisation.slug == YOUR_BRAND_SLUG
    assert other_cohort.organisation.slug == "northwind-logistics"
    assert list(other_course.organisations.values_list("slug", flat=True)) == [
        "northwind-logistics"
    ]


def test_no_part_is_called_module_one_or_empty_module(seeded_site: Site) -> None:
    titles = set(CoursePart.objects.values_list("title", flat=True))

    assert titles.isdisjoint({"Module one", "Empty module"})


def test_nothing_the_seed_created_reads_as_test_data(seeded_site: Site) -> None:
    users = User.objects.filter(email__in=SEED_EMAILS)
    cohorts = Cohort.objects.filter(
        name__in=[seed.DEMODEV_COHORT, seed.OTHER_ORG_COHORT]
    )
    organisations = Organisation.objects.filter(
        slug__in=[YOUR_BRAND_SLUG, "northwind-logistics"]
    )
    titles = [course.title for course in Course.objects.filter(slug__in=seed.ALL_SLUGS)]

    assert identities_that_read_as_test_data(users, cohorts, organisations) == []
    assert [title for title in titles if "QA" in title] == []
