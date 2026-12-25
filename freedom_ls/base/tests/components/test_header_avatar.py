"""Tests for the header avatar partial, which is also swapped out of band."""

from __future__ import annotations

import pytest

from django.contrib.auth.models import AbstractBaseUser
from django.template.loader import render_to_string

from freedom_ls.accounts.factories import UserFactory

pytestmark = pytest.mark.django_db


def _render(user: AbstractBaseUser, *, oob: bool = False) -> str:
    return render_to_string(
        "partials/header_avatar.html", {"avatar_user": user, "oob": oob}
    )


def test_initials_and_a_hidden_name_show_when_there_is_no_picture(mock_site_context):
    rendered = _render(UserFactory(first_name="Mary", last_name="Jane"))

    assert "MJ" in rendered
    assert "<img" not in rendered
    assert "Open user menu for Mary Jane" in rendered
    assert 'id="header-avatar"' in rendered
    assert "hx-swap-oob" not in rendered


def test_the_picture_shows_over_the_initials_when_there_is_one(mock_site_context):
    user = UserFactory(with_profile_picture=True, first_name="Mary", last_name="Jane")

    rendered = _render(user)

    assert "<img data-profile-picture" in rendered
    assert f'src="{user.profile_picture_url}"' in rendered
    assert "MJ" in rendered


def test_an_out_of_band_avatar_asks_to_be_swapped(mock_site_context):
    rendered = _render(UserFactory(), oob=True)

    assert 'hx-swap-oob="true"' in rendered
