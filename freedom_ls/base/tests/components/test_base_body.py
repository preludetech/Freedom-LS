"""The `<body>` attributes `_base.html` gives the page's scripts."""

from __future__ import annotations

import pytest
from lxml import html

from django.contrib.auth.models import AnonymousUser
from django.template.loader import render_to_string
from django.test import RequestFactory

from freedom_ls.tests.users import create_user_on


def _body(user: object) -> html.HtmlElement:
    request = RequestFactory().get("/")
    request.user = user
    markup = render_to_string("_base.html", request=request)
    return html.fromstring(markup).body


@pytest.mark.django_db
def test_body_names_the_signed_in_user(current_site) -> None:
    user = create_user_on(current_site)

    body = _body(user)

    assert body.get("data-page-user") == str(user.pk)


@pytest.mark.django_db
def test_body_names_no_user_when_signed_out(current_site) -> None:
    body = _body(AnonymousUser())

    assert body.get("data-page-user") == ""
