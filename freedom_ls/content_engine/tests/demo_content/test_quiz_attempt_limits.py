"""The shipped mid-course demo quiz validates, saves and carries its attempt limits.

Marked `fls_internal`: it reads `demo_content/`, which only this repo ships.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from django.conf import settings
from django.contrib.sites.models import Site

from freedom_ls.content_engine.validate import validate
from freedom_ls.form_engine.models import Form

pytestmark = pytest.mark.fls_internal

QUIZ_TITLE = "Mid course Quiz"


def test_the_attempt_limited_demo_course_passes_validation() -> None:
    validate(Path(settings.BASE_DIR) / "demo_content")


@pytest.mark.django_db
def test_the_saved_mid_course_quiz_allows_three_attempts_with_two_waits(
    site: Site,
    loaded_demo_content: Site,
    mock_site_context: object,
) -> None:
    form = Form.objects.get(title=QUIZ_TITLE, site=site)

    assert (form.max_attempts, form.retry_wait_minutes) == (3, [1, 2])
