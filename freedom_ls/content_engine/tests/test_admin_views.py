import re
from collections.abc import Callable
from datetime import datetime, timedelta
from unittest.mock import patch

import lxml.html
import pytest

from django.contrib import messages
from django.contrib.auth.models import Permission
from django.http import HttpResponse
from django.test import Client
from django.urls import reverse
from django.utils import timezone, translation

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.admin_views import status_line
from freedom_ls.content_engine.factories import (
    ContentRepoFactory,
    ContentRepoSaveFactory,
)
from freedom_ls.content_engine.models import ContentRepo, ContentRepoSave
from freedom_ls.content_engine.signals import content_repo_save_outcome_seen
from freedom_ls.tests.factories import SiteFactory

pytestmark = pytest.mark.django_db


def _save_url(repo: ContentRepo) -> str:
    return reverse(
        "admin:freedom_ls_content_engine_contentrepo_save_content", args=[repo.pk]
    )


def _region_url(repo: ContentRepo) -> str:
    return reverse("admin:freedom_ls_content_engine_contentrepo_saves", args=[repo.pk])


def _change_url(repo: ContentRepo) -> str:
    return reverse("admin:freedom_ls_content_engine_contentrepo_change", args=[repo.pk])


def _by_testid(response: HttpResponse, testid: str) -> list[lxml.html.HtmlElement]:
    page = lxml.html.fromstring(response.content.decode())
    elements: list[lxml.html.HtmlElement] = page.xpath(f"//*[@data-testid='{testid}']")
    return elements


@pytest.fixture
def view_only_client(
    mock_site_context, logged_in_client: Callable[..., Client]
) -> Client:
    user = UserFactory(is_staff=True)
    user.user_permissions.add(Permission.objects.get(codename="view_contentrepo"))
    return logged_in_client(user)


def test_get_shows_the_form_prefilled_with_the_default_branch(
    staff_client: Client,
) -> None:
    # Arrange
    repo = ContentRepoFactory(default_branch="develop")
    # Act
    response = staff_client.get(_save_url(repo))
    # Assert
    assert response.status_code == 200
    assert response.context["form"].initial["branch"] == "develop"
    assert _by_testid(response, "content-repo-retire-warning")


def test_a_blank_branch_rerenders_with_an_error(staff_client: Client) -> None:
    # Arrange
    repo = ContentRepoFactory()
    # Act
    response = staff_client.post(_save_url(repo), {"branch": ""})
    # Assert
    assert response.status_code == 422
    assert response.context["form"].has_error("branch", code="required")
    assert not ContentRepoSave.objects.exists()


def test_the_browser_does_not_stop_an_empty_branch_from_being_sent(
    staff_client: Client,
) -> None:
    """An empty Branch showed the browser's popup instead of the page's error."""
    # Arrange
    repo = ContentRepoFactory()
    # Act
    response = staff_client.get(_save_url(repo))
    # Assert
    [form] = lxml.html.fromstring(response.content).xpath(
        "//form[.//input[@name='branch']]"
    )
    assert "novalidate" in form.attrib


def test_a_valid_post_starts_the_save_and_redirects_with_a_message(
    staff_client: Client,
) -> None:
    # Arrange
    repo = ContentRepoFactory()
    # Act
    with patch("freedom_ls.content_engine.content_repo_saves.default_task_backend"):
        response = staff_client.post(
            _save_url(repo), {"branch": "release", "allow_course_retire": "on"}
        )
        followed = staff_client.get(response.url)
    # Assert
    assert response.status_code == 302
    assert response.url == _change_url(repo)
    save = ContentRepoSave.objects.get()
    assert (save.branch, save.allow_course_retire) == ("release", True)
    assert save.requested_by is not None
    [message] = followed.context["messages"]
    assert message.level == messages.INFO
    assert "release" in str(message)


def test_the_repo_page_lists_its_saves(staff_client: Client) -> None:
    # Arrange
    repo = ContentRepoFactory()
    ContentRepoSaveFactory(content_repo=repo, branch="release", commit="abc1234")
    # Act
    response = staff_client.get(_change_url(repo))
    # Assert
    body = response.content.decode()
    assert "release" in body
    assert "abc1234" in body
    [state] = _by_testid(response, "content-repo-save-state")
    assert state.get("data-status") == ContentRepoSave.Status.PENDING
    assert "save-content" in body
    assert "content-repo-saves-section" in body


def test_the_repo_page_says_when_nothing_was_saved(staff_client: Client) -> None:
    # Arrange
    repo = ContentRepoFactory()
    # Act
    response = staff_client.get(_region_url(repo))
    # Assert
    assert _by_testid(response, "content-repo-saves-empty")


def test_the_add_page_has_no_saves_section(staff_client: Client) -> None:
    # Act
    response = staff_client.get(
        reverse("admin:freedom_ls_content_engine_contentrepo_add")
    )
    # Assert
    assert response.status_code == 200
    assert "content-repo-saves-section" not in response.content.decode()


def test_a_view_only_user_sees_the_list_but_no_button(
    view_only_client: Client,
) -> None:
    # Arrange
    repo = ContentRepoFactory()
    ContentRepoSaveFactory(content_repo=repo, branch="release")
    # Act
    response = view_only_client.get(_change_url(repo))
    # Assert
    body = response.content.decode()
    assert "release" in body
    assert _save_url(repo) not in body
    assert "save-content" not in body


def test_a_view_only_user_cannot_open_or_post_the_confirmation_page(
    view_only_client: Client,
) -> None:
    # Arrange
    repo = ContentRepoFactory()
    # Act
    got = view_only_client.get(_save_url(repo))
    posted = view_only_client.post(_save_url(repo), {"branch": "main"})
    # Assert
    assert got.status_code == 403
    assert posted.status_code == 403
    assert not ContentRepoSave.objects.exists()


def test_another_sites_repo_is_a_404_on_both_custom_urls(
    staff_client: Client,
) -> None:
    # Arrange
    other_site = SiteFactory()
    repo = ContentRepoFactory(site=other_site)
    # Act / Assert
    assert staff_client.get(_save_url(repo)).status_code == 404
    assert staff_client.get(_region_url(repo)).status_code == 404


def test_the_list_shows_the_counts_of_a_succeeded_save_and_dashes_for_others(
    staff_client: Client,
) -> None:
    # Arrange
    repo = ContentRepoFactory()
    ContentRepoSaveFactory(
        content_repo=repo,
        status=ContentRepoSave.Status.SUCCEEDED,
        created_count=11,
        updated_count=22,
        retired_count=33,
        unretired_count=44,
    )
    ContentRepoSaveFactory(
        content_repo=repo,
        status=ContentRepoSave.Status.FAILED,
        requested_by=UserFactory(),
    )
    # Act
    response = staff_client.get(_region_url(repo))
    # Assert
    counts = [
        cell.text_content().strip()
        for cell in _by_testid(response, "content-repo-save-count")
    ]
    # Newest first: the failed save's four cells, then the succeeded save's.
    assert counts == ["—", "—", "—", "—", "11", "22", "33", "44"]


def test_the_list_shows_a_failed_saves_error_with_its_line_breaks(
    staff_client: Client,
) -> None:
    # Arrange
    repo = ContentRepoFactory()
    ContentRepoSaveFactory(
        content_repo=repo,
        status=ContentRepoSave.Status.FAILED,
        error_message="First problem\nSecond problem",
    )
    # Act
    response = staff_client.get(_region_url(repo))
    # Assert
    assert "First problem<br>Second problem" in response.content.decode()


def test_a_post_while_another_repos_save_runs_starts_nothing_and_names_it(
    staff_client: Client,
) -> None:
    # Arrange
    running_repo = ContentRepoFactory(name="Running repo")
    ContentRepoSaveFactory(
        content_repo=running_repo, status=ContentRepoSave.Status.RUNNING
    )
    repo = ContentRepoFactory()
    # Act
    with patch("freedom_ls.content_engine.content_repo_saves.default_task_backend"):
        response = staff_client.post(_save_url(repo), {"branch": "main"})
        followed = staff_client.get(response.url)
    # Assert
    assert response.status_code == 302
    assert ContentRepoSave.objects.count() == 1
    [message] = followed.context["messages"]
    assert message.level == messages.WARNING
    assert "Running repo" in str(message)


def _age(save: ContentRepoSave, **fields: datetime) -> None:
    ContentRepoSave._base_manager.filter(pk=save.pk).update(**fields)


@pytest.mark.parametrize(
    "status", [ContentRepoSave.Status.PENDING, ContentRepoSave.Status.RUNNING]
)
def test_the_region_polls_while_a_save_is_in_flight(
    staff_client: Client, status: ContentRepoSave.Status
) -> None:
    # Arrange
    repo = ContentRepoFactory()
    ContentRepoSaveFactory(content_repo=repo, status=status)
    # Act
    body = staff_client.get(_region_url(repo)).content.decode()
    # Assert
    assert 'hx-trigger="every 3s"' in body
    assert f'hx-get="{_region_url(repo)}"' in body
    assert 'hx-target="#content-repo-saves"' in body
    assert 'hx-swap="outerHTML"' in body
    assert f'"shown_status": "{status}"' in body


@pytest.mark.parametrize(
    "status", [ContentRepoSave.Status.SUCCEEDED, ContentRepoSave.Status.FAILED]
)
def test_the_region_stops_polling_once_the_save_has_finished(
    staff_client: Client, status: ContentRepoSave.Status
) -> None:
    # Arrange
    repo = ContentRepoFactory()
    ContentRepoSaveFactory(content_repo=repo, status=status, commit="abc1234")
    # Act
    body = staff_client.get(_region_url(repo)).content.decode()
    # Assert
    assert "every 3s" not in body


def test_a_stalled_save_offers_check_again_and_does_not_poll(
    staff_client: Client,
) -> None:
    # Arrange
    repo = ContentRepoFactory()
    save = ContentRepoSaveFactory(
        content_repo=repo, status=ContentRepoSave.Status.RUNNING
    )
    _age(save, started_at=timezone.now() - timedelta(hours=2))
    # Act
    response = staff_client.get(_region_url(repo))
    # Assert
    assert "every 3s" not in response.content.decode()
    [state] = _by_testid(response, "content-repo-save-state")
    assert state.get("data-status") == "stalled"
    [recheck] = _by_testid(response, "content-repo-save-recheck")
    assert recheck.get("hx-get") == _region_url(repo)


def test_the_status_line_is_sent_out_of_band_only_when_the_status_changed(
    staff_client: Client,
) -> None:
    # Arrange
    repo = ContentRepoFactory()
    ContentRepoSaveFactory(content_repo=repo, status=ContentRepoSave.Status.PENDING)
    # Act
    changed = staff_client.get(_region_url(repo), {"shown_status": "running"})
    same = staff_client.get(_region_url(repo), {"shown_status": "pending"})
    # Assert
    assert 'id="content-repo-save-status"' in changed.content.decode()
    assert 'hx-swap-oob="true"' in changed.content.decode()
    assert "content-repo-save-status" not in same.content.decode()


def test_the_repo_page_renders_the_status_line_once_outside_the_region(
    staff_client: Client,
) -> None:
    # Arrange
    repo = ContentRepoFactory()
    ContentRepoSaveFactory(content_repo=repo, branch="release")
    # Act
    body = staff_client.get(_change_url(repo)).content.decode()
    # Assert
    assert body.count('id="content-repo-save-status"') == 1
    assert "hx-swap-oob" not in body
    [status] = lxml.html.fromstring(body).xpath("//*[@id='content-repo-save-status']")
    assert "release" in status.text_content()


def test_each_status_has_its_own_status_line() -> None:
    # Arrange
    now = timezone.now()
    started = now - timedelta(minutes=1)
    Status = ContentRepoSave.Status
    pending = ContentRepoSave(branch="release", status=Status.PENDING, requested_at=now)
    running = ContentRepoSave(
        branch="release", status=Status.RUNNING, requested_at=now, started_at=started
    )
    stalled = ContentRepoSave(
        branch="release",
        status=Status.RUNNING,
        requested_at=now,
        started_at=now - timedelta(hours=2),
    )
    succeeded = ContentRepoSave(
        branch="release",
        status=Status.SUCCEEDED,
        requested_at=now,
        commit="abcdef0123",
        finished_at=now,
        created_count=101,
        updated_count=202,
        retired_count=303,
        unretired_count=404,
    )
    failed = ContentRepoSave(
        branch="release", status=Status.FAILED, requested_at=now, finished_at=now
    )
    # Act
    lines = [
        status_line(save, now)
        for save in (pending, running, stalled, succeeded, failed)
    ]
    # Assert
    assert status_line(None, now) == ""
    assert len(set(lines)) == len(lines)
    assert all("release" in line for line in lines)
    succeeded_line = lines[3]
    assert "abcdef0" in succeeded_line
    assert "abcdef0123" not in succeeded_line
    assert re.findall(r"\d+", succeeded_line)[-4:] == ["101", "202", "303", "404"]


@pytest.mark.parametrize(
    ("status", "hour", "minute", "shown_time"),
    [
        (ContentRepoSave.Status.SUCCEEDED, 14, 34, "2:34 p.m."),
        (ContentRepoSave.Status.SUCCEEDED, 12, 0, "noon."),
        (ContentRepoSave.Status.FAILED, 14, 34, "2:34 p.m."),
    ],
    ids=["succeeded-at-a-time-ending-in-a-full-stop", "succeeded-at-noon", "failed"],
)
def test_a_finished_saves_status_line_has_one_full_stop_after_the_time(
    status: ContentRepoSave.Status,
    hour: int,
    minute: int,
    shown_time: str,
) -> None:
    """A time such as "2:34 p.m." used to be followed by a second full stop."""
    # Arrange
    finished = datetime(
        2026, 12, 23, hour, minute, tzinfo=timezone.get_current_timezone()
    )
    save = ContentRepoSave(
        branch="b",
        status=status,
        commit="abcdef0123",
        requested_at=finished,
        finished_at=finished,
        created_count=0,
        updated_count=0,
        retired_count=0,
        unretired_count=0,
    )
    # Act
    with translation.override("en-us"):
        text = status_line(save, finished)
    # Assert
    assert f"Dec. 23, 2026, {shown_time} " in text


def test_the_region_announces_the_finished_saves_the_viewer_has_seen(
    mock_site_context, logged_in_client: Callable[..., Client]
) -> None:
    # Arrange
    viewer = UserFactory(superuser=True)
    repo = ContentRepoFactory()
    finished = ContentRepoSaveFactory(
        content_repo=repo, status=ContentRepoSave.Status.SUCCEEDED
    )
    ContentRepoSaveFactory(content_repo=repo, status=ContentRepoSave.Status.RUNNING)
    seen: list[tuple[ContentRepoSave, User]] = []

    def record(
        sender: object, save: ContentRepoSave, user: User, **kwargs: object
    ) -> None:
        seen.append((save, user))

    content_repo_save_outcome_seen.connect(record)
    # Act
    try:
        logged_in_client(viewer).get(_region_url(repo))
    finally:
        content_repo_save_outcome_seen.disconnect(record)
    # Assert
    assert seen == [(finished, viewer)]
