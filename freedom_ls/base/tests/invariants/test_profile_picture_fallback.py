"""A profile picture that fails to load falls back to the initials under it."""

from __future__ import annotations

import lxml.html
import pytest

from django.test import Client

SCRIPT_PATH = "base/js/profile-picture-fallback.js"


@pytest.mark.django_db
def test_a_page_loads_the_fallback_script_in_the_head_without_defer(
    client: Client, current_site: None
) -> None:
    response = client.get("/")

    document = lxml.html.fromstring(response.content)
    scripts = document.cssselect(f"head script[src$='{SCRIPT_PATH}']")
    assert len(scripts) == 1
    assert scripts[0].get("defer") is None
    assert scripts[0].get("async") is None
