"""The seeded-courses command builds every seeded course and prints each one."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.content_engine.models import ContentCollectionItem, Course, CoursePart
from freedom_ls.qa_helpers import seeded_courses

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def qa_site(mock_site_context) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


def test_prints_each_course_and_a_second_run_adds_nothing(qa_site, capsys):
    call_command("qa_create_seeded_courses")
    first_output = capsys.readouterr().out
    counts = (
        Course.objects.count(),
        CoursePart.objects.count(),
        ContentCollectionItem.objects.count(),
    )

    call_command("qa_create_seeded_courses")

    assert "Warehouse Induction" in first_output
    assert "warehouse-induction" in first_output
    assert "Receiving Goods" in first_output
    assert "receiving-goods" in first_output
    assert counts == (
        Course.objects.count(),
        CoursePart.objects.count(),
        ContentCollectionItem.objects.count(),
    )
    builders = [
        name
        for name in vars(seeded_courses)
        if name.startswith("ensure_") and name.endswith("_course")
    ]
    assert counts[0] == len(builders)
