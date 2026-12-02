"""The server applies the presence rule on the learner's next request."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.parse import quote

import pytest
import time_machine

from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.learner_interface.presence import last_interaction_for
from freedom_ls.learner_progress.factories import LastInteractionFactory
from freedom_ls.learner_progress.models import (
    AutoExit,
    AutoExitTrigger,
    LastInteraction,
    TopicProgress,
)
from freedom_ls.learner_progress.tests.helpers import course_progress_record

STAMPED_AT = datetime(2026, 5, 4, 10, 0, tzinfo=UTC)
# 150s interval, 15s server tolerance.
PAST_TOLERANCE = STAMPED_AT + timedelta(seconds=151 + 15)
INSIDE_TOLERANCE = STAMPED_AT + timedelta(seconds=150 + 14)


def _learner(
    *, exit: PresenceExit = PresenceExit.DASHBOARD, stamped: bool = True
) -> tuple[Course, User, Client]:
    """A learner on the first of two placements: an enforced topic then a plain one."""
    course: Course = CourseFactory()
    enforced = course.items.create(
        child=TopicFactory(presence_interval_seconds=150), order=0
    )
    course.items.create(child=TopicFactory(), order=1)
    user: User = UserFactory()
    record = course_progress_record(course, user)
    if stamped:
        LastInteractionFactory(
            user=user,
            last_interaction_at=STAMPED_AT,
            course_progress=record,
            collection_item=enforced,
            interval_seconds=150,
            warning_seconds=60,
            exit=exit,
        )
    client = Client()
    client.force_login(user)
    return course, user, client


def _item_url(course: Course, index: int) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": index},
    )


def _urls(course: Course) -> dict[str, str]:
    return {
        "enforced": _item_url(course, 1),
        "unenforced": _item_url(course, 2),
        "dashboard": reverse("learner_interface:dashboard"),
    }


@pytest.mark.django_db
@pytest.mark.parametrize("target", ["enforced", "unenforced", "dashboard"])
def test_a_stale_navigation_writes_one_server_check_exit(
    mock_site_context, target: str
) -> None:
    course, _, client = _learner()

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        response = client.get(_urls(course)[target])

    assert response.status_code == 302
    assert response["Location"] == reverse("learner_interface:dashboard")
    assert AutoExit.objects.get().trigger == AutoExitTrigger.SERVER_CHECK


@pytest.mark.django_db
def test_a_navigation_after_an_exit_passes_through_and_writes_none(
    mock_site_context,
) -> None:
    course, _, client = _learner()
    with time_machine.travel(PAST_TOLERANCE, tick=False):
        client.get(_urls(course)["dashboard"])

    with time_machine.travel(PAST_TOLERANCE + timedelta(seconds=5), tick=False):
        response = client.get(_urls(course)["enforced"])

    assert response.status_code == 200
    assert AutoExit.objects.count() == 1


@pytest.mark.django_db
def test_a_stale_mark_complete_post_completes_nothing(mock_site_context) -> None:
    course, _, client = _learner()

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        client.post(_urls(course)["enforced"], {"mark_complete": ""})

    assert not TopicProgress.objects.filter(complete_time__isnull=False).exists()
    assert AutoExit.objects.count() == 1


@pytest.mark.django_db
def test_a_stale_boosted_request_gets_a_204_with_an_hx_redirect(
    mock_site_context,
) -> None:
    course, _, client = _learner()

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        response = client.get(
            _urls(course)["unenforced"],
            HTTP_HX_REQUEST="true",
            HTTP_HX_BOOSTED="true",
        )

    assert response.status_code == 204
    assert response["HX-Redirect"] == reverse("learner_interface:dashboard")


@pytest.mark.django_db
def test_a_record_inside_the_server_tolerance_is_not_exited(
    mock_site_context,
) -> None:
    course, _, client = _learner()

    with time_machine.travel(INSIDE_TOLERANCE, tick=False):
        response = client.get(_urls(course)["enforced"])

    assert response.status_code == 200
    assert not AutoExit.objects.exists()


@pytest.mark.django_db
def test_a_navigation_to_an_unenforced_page_clears_the_snapshot(
    mock_site_context,
) -> None:
    course, user, client = _learner()

    with time_machine.travel(STAMPED_AT + timedelta(seconds=30), tick=False):
        client.get(_urls(course)["unenforced"])

    cleared = last_interaction_for(user)
    assert cleared is not None
    assert (cleared.interval_seconds, cleared.collection_item_id) == (None, None)


@pytest.mark.django_db
def test_a_ruleless_record_is_no_exit_on_an_enforced_page(mock_site_context) -> None:
    course, user, client = _learner()
    LastInteraction._base_manager.filter(user=user).update(
        course_progress=None,
        collection_item=None,
        interval_seconds=None,
        warning_seconds=None,
        exit=None,
    )

    with time_machine.travel(STAMPED_AT + timedelta(minutes=10), tick=False):
        response = client.get(_urls(course)["enforced"])

    assert response.status_code == 200
    assert not AutoExit.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "request_kwargs",
    [
        {"HTTP_HX_REQUEST": "true"},
        {"HTTP_SEC_FETCH_MODE": "navigate", "HTTP_SEC_FETCH_DEST": "iframe"},
    ],
    ids=["htmx_partial", "iframe"],
)
def test_a_get_that_is_not_a_navigation_is_not_checked(
    mock_site_context, request_kwargs: dict[str, str]
) -> None:
    course, _, client = _learner()

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        client.get(_urls(course)["unenforced"], **request_kwargs)

    assert not AutoExit.objects.exists()


@pytest.mark.django_db
def test_a_page_outside_the_learner_interface_is_not_checked(
    mock_site_context,
) -> None:
    _, _, client = _learner()

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        client.get(reverse("educator_interface:root"))

    assert not AutoExit.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "endpoint", ["record_presence_interaction", "presence_auto_exit"]
)
def test_the_ping_and_auto_exit_endpoints_are_not_server_checked(
    mock_site_context, endpoint: str
) -> None:
    course, _, client = _learner()
    url = reverse(
        f"learner_interface:{endpoint}",
        kwargs={"course_slug": course.slug, "index": 1},
    )

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        client.post(url)

    assert not AutoExit.objects.filter(trigger=AutoExitTrigger.SERVER_CHECK).exists()


@pytest.mark.django_db
def test_a_learner_with_no_record_costs_one_read_and_no_write(
    mock_site_context, django_assert_max_num_queries
) -> None:
    course, _, client = _learner(stamped=False)
    url = _urls(course)["unenforced"]
    client.get(url)

    with django_assert_max_num_queries(40):
        client.get(url)

    assert not LastInteraction._base_manager.exists()


@pytest.mark.django_db
def test_an_anonymous_request_passes_untouched(mock_site_context) -> None:
    course, _, _ = _learner()

    response = Client().get(_urls(course)["unenforced"])

    assert not AutoExit.objects.exists()
    assert response.status_code != 204


@pytest.mark.django_db
def test_a_logout_rule_at_the_server_check_signs_out_to_the_login_page(
    mock_site_context,
) -> None:
    course, _, client = _learner(exit=PresenceExit.LOGOUT)
    course_home = reverse(
        "learner_interface:course_home", kwargs={"course_slug": course.slug}
    )

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        response = client.get(_urls(course)["enforced"])

    assert response["Location"] == (
        f"{reverse('account_login')}?next={quote(course_home, safe='/')}"
    )
    assert "_auth_user_id" not in client.session
