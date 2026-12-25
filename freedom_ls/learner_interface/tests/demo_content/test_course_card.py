"""The mixed-grid demo article links both demo courses.

Marked `fls_internal`: it reads `demo_content/`, which only this repo ships.
Lives in `learner_interface` because the course card is rendered from there.
"""

from __future__ import annotations

import pytest

from django.urls import reverse

from freedom_ls.content_engine.models import Article, Course
from freedom_ls.tests.app_guards import app_not_installed

pytestmark = [
    pytest.mark.fls_internal,
    pytest.mark.skipif(
        app_not_installed("freedom_ls.blog"), reason="blog not installed"
    ),
]


@pytest.mark.django_db
def test_the_mixed_grid_article_links_each_demo_course(
    site, loaded_demo_content, mock_site_context
):
    course_paths = [
        "functionality_demo_price_fixed/course.md",
        "functionality_demo_application_gated/course.md",
    ]
    courses = [Course.objects.get(site=site, file_path=path) for path in course_paths]
    article = Article.objects.get(site=site, slug="getting-started-with-articles")

    rendered = article.rendered_content()

    missing = [
        course.file_path
        for course in courses
        if course.title not in rendered
        or reverse(
            "learner_interface:course_detail", kwargs={"course_slug": course.slug}
        )
        not in rendered
    ]
    assert missing == []
