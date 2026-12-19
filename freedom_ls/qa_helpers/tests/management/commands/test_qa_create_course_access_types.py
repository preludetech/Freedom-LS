"""The access types seed names its learner and courses like a real workplace's and runs twice without duplicates."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)

pytestmark = pytest.mark.dev_tooling

COMMAND = "qa_create_course_access_types"


@pytest.fixture
def seed_site(mock_site_context: Site) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    UserFactory(email="demodev@email.com", superuser=True)
    return site


LEARNER_EMAIL = "busisiwe.ngcobo@yourbrand.test"


@pytest.mark.django_db
def test_the_learner_and_courses_carry_realistic_names(seed_site: Site) -> None:
    call_command(COMMAND)

    learner = User.objects.get(email=LEARNER_EMAIL)
    assert (learner.first_name, learner.last_name) == ("Busisiwe", "Ngcobo")
    assert dict(Course.objects.values_list("slug", "title")) == {
        "retail-customer-care": "Retail Customer Care",
        "advanced-forklift-operation": "Advanced Forklift Operation",
    }
    assert Course.objects.get(slug="advanced-forklift-operation").access_config == {
        "access_type": "application_gated"
    }


@pytest.mark.django_db
def test_a_rerun_adds_no_users_courses_or_topics(seed_site: Site) -> None:
    call_command(COMMAND)
    counts = (User.objects.count(), Course.objects.count(), Topic.objects.count())

    call_command(COMMAND)

    assert counts == (
        User.objects.count(),
        Course.objects.count(),
        Topic.objects.count(),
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
