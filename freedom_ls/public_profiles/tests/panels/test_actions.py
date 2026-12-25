"""Saving the public profile section's panels, through the test client."""

import pytest

from django.contrib import messages
from django.test import Client

from freedom_ls.accounts.models import User
from freedom_ls.public_profiles.factories import SitePublicProfileConfigFactory
from freedom_ls.public_profiles.models import PublicProfile
from freedom_ls.public_profiles.panels.actions import ABOUT_CHANGED
from freedom_ls.public_profiles.tests.helpers import section_url, signed_in_learner

pytestmark = pytest.mark.django_db


@pytest.fixture
def signed_in(mock_site_context, client: Client) -> tuple[Client, User]:
    SitePublicProfileConfigFactory(enabled=True)
    user = signed_in_learner(client)
    client.get(section_url())
    return client, user


def _edit_about_url() -> str:
    return f"{section_url()}/__panels/about/__actions/edit_about"


def test_saving_about_stores_the_values_and_queues_a_message(signed_in):
    client, user = signed_in
    blurb = "x" * 1000

    response = client.post(
        _edit_about_url(),
        {"blurb": blurb, "open_to_work": "on"},
        headers={"HX-Request": "true"},
    )

    profile = PublicProfile.objects.get(user=user)
    assert response.status_code == 200
    assert (profile.blurb, profile.open_to_work) == (blurb, True)
    assert ABOUT_CHANGED in response["HX-Trigger"]
    queued = messages.get_messages(response.wsgi_request)
    assert [message.level for message in queued] == [messages.SUCCESS]


def test_a_blurb_over_the_limit_answers_422_and_stores_nothing(signed_in):
    client, user = signed_in

    response = client.post(
        _edit_about_url(), {"blurb": "x" * 1001}, headers={"HX-Request": "true"}
    )

    assert response.status_code == 422
    assert PublicProfile.objects.get(user=user).blurb == ""
