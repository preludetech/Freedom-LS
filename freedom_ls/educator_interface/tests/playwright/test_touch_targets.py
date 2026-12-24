"""Touch targets on a learner's course page: 44px to the touch below md."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.playwright_helpers import QA_VIEWPORTS

from .helpers import SMALLEST_CONTROL, interface_url
from .test_extra_attempts_flow import _last_sitting_at_the_cap

pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def test_touch_targets_flow(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """On a phone the quiz card's Give extra attempts button on the learner
    course page, and every header control beside it, is at least 44px to the
    touch."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    assign_object_role(educator_user, organisation, "organisation_admin")
    page.set_viewport_size(QA_VIEWPORTS[0])

    record = _last_sitting_at_the_cap(organisation).course_attempt.course_progress
    page.goto(
        interface_url(live_server, organisation.slug, f"learner-courses/{record.pk}")
    )
    give = page.get_by_role("link", name="Give extra attempts at Safety quiz")
    give.wait_for()
    assert page.evaluate(SMALLEST_CONTROL) == [], (
        "quiz card Give extra attempts button is a small touch target"
    )
