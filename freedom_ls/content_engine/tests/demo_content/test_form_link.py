"""The demo content holds a content link that reaches a Form.

`get_content_by_path` tries Topic first and falls back to Form. A link to a file
that is in no course renders the same whichever lookup failed, so only a link
that resolves to a form exercises the fallback.

Marked `fls_internal`: it reads `demo_content/`, which only this repo ships.
"""

from __future__ import annotations

import lxml.html
import pytest

from django.contrib.sites.models import Site

from freedom_ls.content_engine.models import Topic
from freedom_ls.content_engine.templatetags.content_tags import get_content_by_path
from freedom_ls.form_engine.models import Form

pytestmark = pytest.mark.fls_internal

TOPIC_BEFORE_QUIZ = "functionality_demo_end_with_quiz/2. topic/content.md"


@pytest.mark.django_db
def test_topic_before_the_quiz_links_to_a_form(
    site: Site, loaded_demo_content: Site, mock_site_context: object
) -> None:
    topic = Topic.objects.get(site=site, file_path=TOPIC_BEFORE_QUIZ)
    body = lxml.html.fragment_fromstring(topic.content, create_parent=True)

    targets = [
        get_content_by_path(path, topic)
        for path in body.xpath("//c-content-link/@path")
    ]

    assert [target for target in targets if isinstance(target, Form)]
