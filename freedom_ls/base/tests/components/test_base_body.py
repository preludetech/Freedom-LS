"""The `<body>` attributes `_base.html` gives the page's scripts."""

from __future__ import annotations

import pytest
from lxml import html

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.urls import reverse


def _body(user: object) -> html.HtmlElement:
    request = RequestFactory().get("/")
    request.user = user
    markup = render_to_string("_base.html", request=request)
    return html.fromstring(markup).body


@pytest.mark.django_db
def test_body_names_the_signed_in_user_and_the_token_url(mock_site_context) -> None:
    user = get_user_model()(email="page@example.com")
    user.set_unusable_password()
    user.save()

    body = _body(user)

    assert body.get("data-page-user") == str(user.pk)
    assert body.get("data-csrf-token-url") == reverse("accounts:csrf_token")


@pytest.mark.django_db
def test_body_names_no_user_when_signed_out(mock_site_context) -> None:
    body = _body(AnonymousUser())

    assert body.get("data-page-user") == ""
