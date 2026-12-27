"""Educator pages render inside the panel framework's shell, in FLS's own document."""

from __future__ import annotations

from collections.abc import Callable

import lxml.html
import pytest

from django.test import Client
from django.urls import reverse

from freedom_ls.base.analytics_events import ANALYTICS_EVENTS_SESSION_KEY
from freedom_ls.base.tests.analytics_fixtures import emitted_events
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.shell_page import assert_renders_one_shell

RoleHolderClient = Callable[..., Client]


def _panel_page_url(organisation: Organisation) -> str:
    return reverse(
        "educator_interface:interface",
        kwargs={"organisation_slug": organisation.slug, "path_string": "cohorts"},
    )


def _standalone_page_url(organisation: Organisation) -> str:
    return reverse(
        "educator_interface:learner_import",
        kwargs={"organisation_slug": organisation.slug},
    )


@pytest.mark.django_db
def test_an_educator_panel_page_renders_one_shell_with_the_educator_sidebar(
    role_holder_client: RoleHolderClient, organisation: Organisation
) -> None:
    response = role_holder_client(organisation).get(_panel_page_url(organisation))

    html = response.content.decode()
    assert response.status_code == 200
    assert_renders_one_shell(html)
    assert 'data-storage-key="sidebar-educator"' in html


@pytest.mark.django_db
def test_a_standalone_educator_page_renders_one_shell(
    role_holder_client: RoleHolderClient, organisation: Organisation
) -> None:
    response = role_holder_client(organisation).get(_standalone_page_url(organisation))

    assert response.status_code == 200
    assert_renders_one_shell(response.content.decode())


@pytest.mark.django_db
def test_the_analytics_events_script_sits_after_main_and_not_inside_it(
    role_holder_client: RoleHolderClient,
    organisation: Organisation,
    stand_in_analytics: None,
) -> None:
    client = role_holder_client(organisation)
    session = client.session
    session[ANALYTICS_EVENTS_SESSION_KEY] = [{"name": "shell_probe", "params": {}}]
    session.save()

    response = client.get(_panel_page_url(organisation))

    html = response.content.decode()
    page = lxml.html.fromstring(html)
    (main,) = page.cssselect("main")
    assert emitted_events(lxml.html.tostring(main).decode()) == []
    assert emitted_events(html) == [{"name": "shell_probe", "params": {}}]
    assert html.index("shell_probe") > html.index("</main>")
