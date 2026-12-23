from collections.abc import Callable
from datetime import datetime, timedelta
from unittest.mock import patch

import lxml.html
import pytest

from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.test import Client
from django.urls import reverse
from django.utils import timezone, translation

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.comms.models import Notification
from freedom_ls.content_engine.admin_views import status_line
from freedom_ls.content_engine.factories import (
    ContentRepoFactory,
    ContentRepoSaveFactory,
)
from freedom_ls.content_engine.models import ContentRepo, ContentRepoSave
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
    assert "Content on the site that is missing from the branch is retired." in (
        response.content.decode()
    )


def test_a_blank_branch_rerenders_with_an_error(staff_client: Client) -> None:
    # Arrange
    repo = ContentRepoFactory()
    # Act
    response = staff_client.post(_save_url(repo), {"branch": ""})
    # Assert
    assert response.status_code == 422
    assert "This field is required." in response.content.decode()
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
    assert (
        "The save of release has started. Its outcome shows in the Saves list below."
        in followed.content.decode()
    )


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
    assert "Waiting to start" in body
    assert "save-content" in body


def test_the_repo_page_says_when_nothing_was_saved(staff_client: Client) -> None:
    # Arrange
    repo = ContentRepoFactory()
    # Act
    response = staff_client.get(_region_url(repo))
    # Assert
    assert "This repo has not been saved yet." in response.content.decode()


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
    body = response.content.decode()
    for count in ("11", "22", "33", "44"):
        assert f">{count}</td>" in body
    # The failed save's four count cells; its requester is set and the succeeded
    # save's "By" cell is the only other dash.
    assert body.count(">—</td>") == 4 + 1
    assert "“Updated” counts everything already on the site" in body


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
    body = followed.content.decode()
    assert "Nothing was started." in body
    assert "\u201cRunning repo\u201d" in body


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
    body = staff_client.get(_region_url(repo)).content.decode()
    # Assert
    assert "every 3s" not in body
    assert "Taking longer than expected" in body
    assert "Check again" in body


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
    assert "Save of release is waiting to start." in body


def test_each_status_has_its_own_status_line() -> None:
    # Arrange
    now = timezone.now()
    started = now - timedelta(minutes=1)
    Status = ContentRepoSave.Status
    pending = ContentRepoSave(branch="b", status=Status.PENDING, requested_at=now)
    running = ContentRepoSave(
        branch="b", status=Status.RUNNING, requested_at=now, started_at=started
    )
    stalled = ContentRepoSave(
        branch="b",
        status=Status.RUNNING,
        requested_at=now,
        started_at=now - timedelta(hours=2),
    )
    succeeded = ContentRepoSave(
        branch="b",
        status=Status.SUCCEEDED,
        requested_at=now,
        commit="abcdef0123",
        finished_at=now,
        created_count=1,
        updated_count=2,
        retired_count=3,
        unretired_count=4,
    )
    failed = ContentRepoSave(
        branch="b", status=Status.FAILED, requested_at=now, finished_at=now
    )
    # Act / Assert
    assert status_line(None, now) == ""
    assert status_line(pending, now) == "Save of b is waiting to start."
    assert status_line(running, now).startswith("Saving b (started ")
    assert status_line(running, now).endswith("This list updates by itself.")
    assert status_line(stalled, now) == "Saving b is taking longer than expected."
    text = status_line(succeeded, now)
    assert text.startswith("Latest save succeeded: b at abcdef0, ")
    assert text.endswith("1 created, 2 updated, 3 retired, 4 un-retired.")
    assert status_line(failed, now).startswith("Latest save failed: b, ")
    assert status_line(failed, now).endswith("The reason is in the list.")


@pytest.mark.parametrize(
    ("hour", "minute", "shown_time"),
    [(14, 34, "2:34 p.m."), (12, 0, "noon.")],
    ids=["time-ending-in-a-full-stop", "noon"],
)
@pytest.mark.parametrize(
    ("status", "before_time", "after_time"),
    [
        (
            ContentRepoSave.Status.SUCCEEDED,
            "Latest save succeeded: b at abcdef0, Dec. 23, 2026, ",
            " 0 created, 0 updated, 0 retired, 0 un-retired.",
        ),
        (
            ContentRepoSave.Status.FAILED,
            "Latest save failed: b, Dec. 23, 2026, ",
            " The reason is in the list.",
        ),
    ],
    ids=["succeeded", "failed"],
)
def test_a_finished_saves_status_line_has_one_full_stop_after_the_time(
    status: ContentRepoSave.Status,
    before_time: str,
    after_time: str,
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
    assert text == f"{before_time}{shown_time}{after_time}"


def _unread_notification(save: ContentRepoSave, user: User) -> Notification:
    notification: Notification = Notification._base_manager.create(
        user=user,
        site_id=save.site_id,
        category="content_repo_save.finished",
        content_type=ContentType.objects.get_for_model(save),
        object_id=str(save.pk),
        data={"summary": "Done."},
    )
    return notification


def test_the_region_marks_the_requesters_notification_read(
    mock_site_context, logged_in_client: Callable[..., Client]
) -> None:
    # Arrange
    user = UserFactory(superuser=True)
    repo = ContentRepoFactory()
    save = ContentRepoSaveFactory(
        content_repo=repo, status=ContentRepoSave.Status.SUCCEEDED, requested_by=user
    )
    notification = _unread_notification(save, user)
    # Act
    logged_in_client(user).get(_region_url(repo))
    # Assert
    notification.refresh_from_db()
    assert notification.read_at is not None


def test_the_region_leaves_another_staff_members_notification_unread(
    mock_site_context, logged_in_client: Callable[..., Client]
) -> None:
    # Arrange
    starter = UserFactory(superuser=True)
    viewer = UserFactory(superuser=True)
    repo = ContentRepoFactory()
    save = ContentRepoSaveFactory(
        content_repo=repo, status=ContentRepoSave.Status.FAILED, requested_by=starter
    )
    notification = _unread_notification(save, starter)
    # Act
    logged_in_client(viewer).get(_region_url(repo))
    # Assert
    notification.refresh_from_db()
    assert notification.read_at is None
