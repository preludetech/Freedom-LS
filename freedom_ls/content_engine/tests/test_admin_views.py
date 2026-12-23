from collections.abc import Callable
from unittest.mock import patch

import pytest

from django.contrib.auth.models import Permission
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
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
