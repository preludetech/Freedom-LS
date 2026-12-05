"""Tests for the panels on the Personal details page."""

from __future__ import annotations

import re

import pytest
from panel_framework.context import PanelContext

from django.contrib.sites.models import Site
from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.panels.personal_details.config import PersonalDetailsConfig
from freedom_ls.accounts.panels.personal_details.panels import ProfilePicturePanel

pytestmark = pytest.mark.django_db

PICTURE_PANEL_URL = "/accounts/profile/personal-details/__panels/profile-picture"


@pytest.fixture
def picture_panel_html(mock_site_context: Site) -> str:
    client = Client()
    client.force_login(UserFactory())
    return client.get(PICTURE_PANEL_URL).content.decode()


def test_the_picture_form_renders_the_help_text_the_input_points_at(
    picture_panel_html,
):
    assert 'id="id_profile_picture_helptext"' in picture_panel_html
    assert re.search(
        r'<input[^>]*aria-describedby="[^"]*id_profile_picture_helptext',
        picture_panel_html,
    )


def test_the_picture_form_accepts_images_posts_multipart_and_offers_no_removal(
    picture_panel_html,
):
    assert 'accept="image/jpeg,image/png,image/webp"' in picture_panel_html
    assert 'enctype="multipart/form-data"' in picture_panel_html
    assert "remove_profile_picture" not in picture_panel_html


def test_the_preview_reads_the_stored_picture_after_a_refused_file_is_bound(
    mock_site_context, pathless_profile_picture_storage, rf
):
    user = UserFactory(with_profile_picture=True)
    stored_url = user.profile_picture_url
    request = rf.get(PICTURE_PANEL_URL)
    request.user = user
    bound_instance = type(user)._base_manager.get(pk=user.pk)
    bound_instance.profile_picture = "profile_pictures/refused.webp"
    ctx = PanelContext(
        request=request,
        instance=bound_instance,
        base_url=PICTURE_PANEL_URL,
        name="profile-picture",
        config=PersonalDetailsConfig,
    )

    context = ProfilePicturePanel(ctx).get_context_data()

    assert context["stored_user"].profile_picture_url == stored_url


def test_the_page_shows_the_picture_first_then_name_and_password_side_by_side(
    mock_site_context: Site,
):
    client = Client()
    client.force_login(UserFactory())
    html = client.get("/accounts/profile/personal-details/").content.decode()

    picture = html.index('data-panel="profile-picture"')
    pair_start = html.index("data-panel-pair")
    name = html.index('data-panel="name"')
    password = html.index('data-panel="password"')
    emails = html.index('data-panel="email-addresses"')

    assert picture < pair_start < name < password < emails
    pair = re.search(r'<div data-panel-pair class="([^"]*)"', html)
    assert pair is not None
    assert "lg:grid-cols-2" in pair.group(1)
