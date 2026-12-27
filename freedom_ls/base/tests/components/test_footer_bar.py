"""Tests for the site footer: `partials/footer_bar.html` and the `{% block footer %}`
site it fills in `_base.html`.

Rendered straight from the shell templates with a `RequestFactory` request, the same
way `test_head_metadata.py` exercises `_base.html` itself rather than any one page
that extends it.
"""

from __future__ import annotations

import datetime
import re

import pytest

from django.template.loader import render_to_string
from django.test import RequestFactory


def _render(**context: str) -> str:
    """Render `_base.html` for a GET of `/` and return the markup."""
    request = RequestFactory().get("/")
    return render_to_string("_base.html", context, request=request)


@pytest.mark.django_db
def test_base_html_renders_one_full_footer_after_main(
    current_site,
):
    # `header_title` is driven by a global setting, not by the site fixture, so
    # it is supplied explicitly here rather than read off `current_site`.
    body = _render(header_title="Freedom Academy")

    # A <footer> nested inside <main> loses the contentinfo landmark silently.
    assert body.count("<footer") == 1
    assert body.index("<footer") > body.index("</main>")
    # The implicit role from <footer> is sufficient.
    assert 'role="contentinfo"' not in body
    year = datetime.datetime.now(tz=datetime.UTC).year
    assert f"{year} Freedom Academy" in body
    footer = re.search(r"<footer.*?</footer>", body, re.DOTALL)
    assert footer is not None
    assert '<nav aria-label="Legal"' in footer.group(0)
    assert 'data-compact="false"' in body
