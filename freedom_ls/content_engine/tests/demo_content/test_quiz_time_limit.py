"""The shipped timed demo quiz saves and carries its time limit.

Marked `fls_internal`: it reads `demo_content/`, which only this repo ships.
"""

from __future__ import annotations

import pytest

from django.contrib.sites.models import Site

from freedom_ls.form_engine.models import Form

pytestmark = pytest.mark.fls_internal

QUIZ_TITLE = "Timed quiz"


@pytest.mark.django_db
def test_the_saved_timed_demo_quiz_has_a_ten_minute_limit_and_two_pages(
    site: Site,
    loaded_demo_content: Site,
    mock_site_context: object,
) -> None:
    form = Form.objects.get(title=QUIZ_TITLE, site=site)

    assert (form.time_limit_minutes, form.pages.count()) == (10, 2)
