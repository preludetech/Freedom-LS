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


ERROR_TEMPLATES = ["400.html", "403.html", "403_csrf.html", "404.html", "429.html"]


@pytest.mark.django_db
def test_footer_is_a_sibling_of_main_not_nested_inside_it(mock_site_context):
    """A <footer> nested inside <main> loses the contentinfo landmark silently,
    so the placement itself — not merely the element's presence — is the thing
    under test."""
    body = _render()
    main_close = body.index("</main>")
    footer_open = body.index("<footer")
    assert footer_open > main_close


@pytest.mark.django_db
def test_base_html_renders_exactly_one_footer_element(mock_site_context):
    body = _render()
    assert body.count("<footer") == 1


@pytest.mark.django_db
def test_no_explicit_contentinfo_role_is_present(mock_site_context):
    """The implicit role from <footer> is sufficient; an explicit one is redundant."""
    body = _render()
    assert 'role="contentinfo"' not in body


@pytest.mark.django_db
def test_copyright_line_carries_the_current_year_and_header_title(mock_site_context):
    """`header_title` is driven by a global setting, not by the site fixture, so
    it is supplied explicitly here rather than read off `mock_site_context`."""
    body = _render(header_title="Freedom Academy")
    year = datetime.datetime.now(tz=datetime.UTC).year
    assert f"&copy; {year} Freedom Academy" in body


@pytest.mark.django_db
def test_terms_link_points_at_the_legal_doc_url(mock_site_context):
    body = _render()
    url = reverse("accounts:legal_doc", kwargs={"doc_type": "terms"})
    assert f'href="{url}"' in body


@pytest.mark.django_db
def test_privacy_link_points_at_the_legal_doc_url(mock_site_context):
    body = _render()
    url = reverse("accounts:legal_doc", kwargs={"doc_type": "privacy"})
    assert f'href="{url}"' in body


@pytest.mark.django_db
def test_terms_link_text_matches_the_signup_consent_link(mock_site_context):
    body = _render()
    assert "Terms and Conditions" in body


@pytest.mark.django_db
def test_privacy_link_text_matches_the_signup_consent_link(mock_site_context):
    body = _render()
    assert "Privacy Policy" in body


@pytest.mark.django_db
def test_terms_link_precedes_privacy_link_in_full_footer(mock_site_context):
    body = _render()
    terms_url = reverse("accounts:legal_doc", kwargs={"doc_type": "terms"})
    privacy_url = reverse("accounts:legal_doc", kwargs={"doc_type": "privacy"})
    assert body.index(terms_url) < body.index(privacy_url)


@pytest.mark.django_db
def test_terms_link_precedes_privacy_link_in_compact_footer(mock_site_context):
    body = _render_account_page()
    terms_url = reverse("accounts:legal_doc", kwargs={"doc_type": "terms"})
    privacy_url = reverse("accounts:legal_doc", kwargs={"doc_type": "privacy"})
    assert body.index(terms_url) < body.index(privacy_url)


@pytest.mark.django_db
def test_footer_nav_carries_legal_aria_label(mock_site_context):
    body = _render()
    match = re.search(r"<footer.*?</footer>", body, re.DOTALL)
    assert match is not None
    assert '<nav aria-label="Legal"' in match.group(0)


@pytest.mark.django_db
def test_shell_page_renders_exactly_one_footer_after_main(mock_site_context):
    """Panels may carry their own <footer>; the site footer is the only one that
    is a direct child of <body>."""
    page = lxml.html.fromstring(_render_account_page())
    footers = page.cssselect("body > footer")
    assert len(footers) == 1
    assert is_after(footers[0], page.cssselect("main")[0])


@pytest.mark.django_db
def test_shell_page_footer_is_compact(mock_site_context):
    body = _render_account_page()
    assert 'data-compact="true"' in body


@pytest.mark.django_db
def test_base_html_footer_is_not_compact(mock_site_context):
    body = _render()
    assert 'data-compact="false"' in body


@pytest.mark.django_db
def test_exam_runner_base_renders_no_footer(mock_site_context):
    body = _render("learner_interface/_exam_runner_base.html")
    assert "<footer" not in body


@pytest.mark.django_db
@pytest.mark.parametrize("template_name", ERROR_TEMPLATES)
def test_error_page_renders_no_footer(mock_site_context, template_name: str):
    request = RequestFactory().get("/no-such-page/")
    body = render_to_string(template_name, request=request)
    assert "<footer" not in body
