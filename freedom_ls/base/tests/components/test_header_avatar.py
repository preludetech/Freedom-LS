"""Tests for the header avatar partial, which is also swapped out of band."""

from __future__ import annotations

from types import SimpleNamespace

from django.template.loader import render_to_string


def _user(picture_url: str | None = None) -> SimpleNamespace:
    """Stands in for a user: the three attributes the partial reads."""
    return SimpleNamespace(
        display_name="Mary Jane", initials="MJ", profile_picture_url=picture_url
    )


def _render(user: SimpleNamespace, *, oob: bool = False) -> str:
    return render_to_string(
        "partials/header_avatar.html", {"avatar_user": user, "oob": oob}
    )


def test_initials_and_a_hidden_name_show_when_there_is_no_picture():
    rendered = _render(_user())

    assert "MJ" in rendered
    assert "<img" not in rendered
    assert "Open user menu for Mary Jane" in rendered
    assert 'id="header-avatar"' in rendered
    assert "hx-swap-oob" not in rendered


def test_the_picture_shows_over_the_initials_when_there_is_one():
    rendered = _render(_user("/pictures/mary.webp"))

    assert "<img data-profile-picture" in rendered
    assert 'src="/pictures/mary.webp"' in rendered
    assert "MJ" in rendered


def test_an_out_of_band_avatar_asks_to_be_swapped():
    rendered = _render(_user(), oob=True)

    assert 'hx-swap-oob="true"' in rendered
