"""The catch-all seed builds two uncategorised courses with workplace names and runs twice without duplicates."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem, Course, Topic
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)

pytestmark = pytest.mark.dev_tooling

COMMAND = "qa_create_catchall_courses"


@pytest.fixture
def seed_site(mock_site_context: Site) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    UserFactory(email="demodev@email.com", superuser=True)
    return site


SLUGS = ["office-ergonomics", "time-management-at-work"]


@pytest.mark.django_db
def test_the_courses_carry_workplace_names_and_no_category(seed_site: Site) -> None:
    call_command(COMMAND)

    courses = Course.objects.order_by("slug")
    assert [course.slug for course in courses] == SLUGS
    assert [course.title for course in courses] == [
        "Office Ergonomics",
        "Time Management at Work",
    ]
    assert all(course.dashboard_category is None for course in courses)


@pytest.mark.django_db
def test_a_rerun_adds_no_courses_topics_or_placements(seed_site: Site) -> None:
    call_command(COMMAND)
    counts = (
        Course.objects.count(),
        Topic.objects.count(),
        ContentCollectionItem.objects.count(),
    )

    call_command(COMMAND)

    assert counts == (
        Course.objects.count(),
        Topic.objects.count(),
        ContentCollectionItem.objects.count(),
    )


@pytest.mark.django_db
def test_nothing_the_seed_built_reads_as_test_data(seed_site: Site) -> None:
    call_command(COMMAND)

    assert (
        identities_that_read_as_test_data(
            User.objects.all(),
            courses=Course.objects.all(),
            topics=Topic.objects.all(),
        )
        == []
    )
