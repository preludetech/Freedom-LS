"""Tests for the site footer: `partials/footer_bar.html` and the `{% block footer %}`
site it fills in `_base.html`.

Rendered straight from the shell templates with a `RequestFactory` request, the same
way `test_head_metadata.py` exercises `_base.html` itself rather than any one page
that extends it.
"""

from __future__ import annotations

import datetime
import re

import lxml.html
import pytest

from django.contrib.auth import get_user_model
from django.template.loader import render_to_string
from django.test import Client, RequestFactory
from django.urls import reverse
from django.utils.crypto import get_random_string

from freedom_ls.tests.shell_page import is_after


def _render(template_name: str = "_base.html", **context: str) -> str:
    """Render `template_name` for a GET of `/` and return the markup."""
    request = RequestFactory().get("/")
    return render_to_string(template_name, context, request=request)


def _render_account_page() -> str:
    """The account profile page, which renders in the panel framework shell."""
    client = Client()
    client.force_login(
        get_user_model().objects.create_user(
            email="footer@example.test", password=get_random_string(20)
        )
    )
    return client.get("/accounts/profile/personal-details").content.decode()


@pytest.mark.django_db
def test_base_html_renders_one_full_footer_after_main_with_the_legal_links(
    mock_site_context,
):
    # `header_title` is driven by a global setting, not by the site fixture, so
    # it is supplied explicitly here rather than read off `mock_site_context`.
    body = _render(header_title="Freedom Academy")

    # A <footer> nested inside <main> loses the contentinfo landmark silently.
    assert body.count("<footer") == 1
    assert body.index("<footer") > body.index("</main>")
    # The implicit role from <footer> is sufficient.
    assert 'role="contentinfo"' not in body
    year = datetime.datetime.now(tz=datetime.UTC).year
    assert f"{year} Freedom Academy" in body
    terms_url = reverse("accounts:legal_doc", kwargs={"doc_type": "terms"})
    privacy_url = reverse("accounts:legal_doc", kwargs={"doc_type": "privacy"})
    assert f'href="{terms_url}"' in body
    assert f'href="{privacy_url}"' in body
    assert body.index(terms_url) < body.index(privacy_url)
    footer = re.search(r"<footer.*?</footer>", body, re.DOTALL)
    assert footer is not None
    assert '<nav aria-label="Legal"' in footer.group(0)
    assert 'data-compact="false"' in body


@pytest.mark.django_db
def test_shell_page_renders_one_compact_footer_after_main(mock_site_context):
    body = _render_account_page()

    # Panels may carry their own <footer>; the site footer is the only one that
    # is a direct child of <body>.
    page = lxml.html.fromstring(body)
    footers = page.cssselect("body > footer")
    assert len(footers) == 1
    assert is_after(footers[0], page.cssselect("main")[0])
    assert 'data-compact="true"' in body
    terms_url = reverse("accounts:legal_doc", kwargs={"doc_type": "terms"})
    privacy_url = reverse("accounts:legal_doc", kwargs={"doc_type": "privacy"})
    assert body.index(terms_url) < body.index(privacy_url)


@pytest.mark.django_db
def test_exam_runner_base_renders_no_footer(mock_site_context):
    body = _render("learner_interface/_exam_runner_base.html")
    assert "<footer" not in body
