"""The content repo admin: configuration staff enter, with the token kept out of view."""

from __future__ import annotations

from datetime import timedelta
from typing import cast

import pytest

from django.contrib import messages
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.sites.models import Site
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from freedom_ls.content_engine.admin import RUNNING_SAVE_LINE
from freedom_ls.content_engine.factories import (
    ContentOwnershipFactory,
    ContentRepoFactory,
    ContentRepoSaveFactory,
    ContentSaveFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import (
    ContentOwnership,
    ContentRepo,
    ContentRepoSave,
    ContentSave,
    Topic,
)
from freedom_ls.site_aware_models.tests.site_context import site_context
from freedom_ls.tests.factories import SiteFactory

STORED_TOKEN = "ghp_stored_value"  # noqa: S105
REPLACEMENT_TOKEN = "ghp_replacement_value"  # noqa: S105
ADD_URL = "admin:freedom_ls_content_engine_contentrepo_add"
CHANGE_URL = "admin:freedom_ls_content_engine_contentrepo_change"
LIST_URL = "admin:freedom_ls_content_engine_contentrepo_changelist"
DELETE_URL = "admin:freedom_ls_content_engine_contentrepo_delete"


def _form_data(**overrides: str) -> dict[str, str]:
    return {
        "name": "Algebra",
        "clone_url": "https://git.example.com/org/algebra.git",
        "default_branch": "main",
        "content_path": "",
        "token": "",
        **overrides,
    }


def _own_live_topic(content_repo: ContentRepo) -> Topic:
    topic = cast(Topic, TopicFactory())
    ContentOwnershipFactory(content_object=topic, content_repo=content_repo)
    return topic


def _own_retired_topic(content_repo: ContentRepo) -> Topic:
    topic = cast(Topic, TopicFactory(retired_at=timezone.now()))
    ContentOwnershipFactory(content_object=topic, content_repo=content_repo)
    return topic


def _bulk_delete(client: Client, repos: list[ContentRepo]) -> None:
    client.post(
        reverse(LIST_URL),
        {
            "action": "delete_selected",
            "_selected_action": [str(repo.pk) for repo in repos],
            "post": "yes",
        },
    )


@pytest.mark.django_db
@pytest.mark.parametrize("token", ["", STORED_TOKEN])
def test_a_repo_can_be_added_with_or_without_a_token(
    mock_site_context: Site, staff_client: Client, token: str
) -> None:
    response = staff_client.post(reverse(ADD_URL), _form_data(token=token))

    assert response.status_code == 302
    assert ContentRepo.objects.get().token == (token or None)


@pytest.mark.django_db
def test_a_duplicate_name_is_an_error_on_the_name_field(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    ContentRepoFactory(name="Algebra")

    response = staff_client.post(reverse(ADD_URL), _form_data())

    assert response.status_code == 200
    assert "name" in response.context["adminform"].form.errors
    assert ContentRepo.objects.count() == 1


@pytest.mark.django_db
def test_the_edit_page_does_not_contain_the_stored_token(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    repo = ContentRepoFactory(token=STORED_TOKEN)

    response = staff_client.get(reverse(CHANGE_URL, args=[repo.pk]))

    assert response.status_code == 200
    assert STORED_TOKEN not in response.content.decode()


@pytest.mark.django_db
def test_a_re_render_after_another_field_fails_does_not_contain_the_token(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    repo = ContentRepoFactory(token=STORED_TOKEN)

    response = staff_client.post(
        reverse(CHANGE_URL, args=[repo.pk]), _form_data(clone_url="not a url")
    )

    assert response.status_code == 200
    assert "clone_url" in response.context["adminform"].form.errors
    assert STORED_TOKEN not in response.content.decode()


@pytest.mark.django_db
def test_the_change_list_shows_token_status_and_not_the_token(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    ContentRepoFactory(name="With token", token=STORED_TOKEN)
    ContentRepoFactory(name="Without token")

    body = staff_client.get(reverse(LIST_URL)).content.decode()

    assert STORED_TOKEN not in body
    assert ">Set<" in body
    assert ">Not set<" in body


@pytest.mark.django_db
def test_a_view_only_user_sees_the_token_status_and_not_the_token(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    repo = ContentRepoFactory(token=STORED_TOKEN)
    # Narrow the logged-in superuser to the one permission under test.
    user = get_user_model().objects.get(pk=staff_client.session["_auth_user_id"])
    user.is_superuser = False
    user.save(update_fields=["is_superuser"])
    user.user_permissions.add(Permission.objects.get(codename="view_contentrepo"))

    response = staff_client.get(reverse(CHANGE_URL, args=[repo.pk]))

    body = response.content.decode()
    assert response.status_code == 200
    assert "Set" in body
    assert STORED_TOKEN not in body


@pytest.mark.django_db
def test_a_blank_token_on_edit_keeps_the_stored_one_and_stays_out_of_the_history(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    repo = ContentRepoFactory(token=STORED_TOKEN)

    response = staff_client.post(
        reverse(CHANGE_URL, args=[repo.pk]), _form_data(default_branch="release")
    )

    repo.refresh_from_db()
    assert response.status_code == 302
    assert repo.token == STORED_TOKEN
    assert repo.default_branch == "release"
    message = LogEntry.objects.get().get_change_message()
    assert "Default branch" in message
    assert "Token" not in message


@pytest.mark.django_db
def test_a_new_token_on_edit_replaces_the_stored_one(
    mock_site_context: Site, staff_client: Client
) -> None:
    repo = ContentRepoFactory(token=STORED_TOKEN)

    staff_client.post(
        reverse(CHANGE_URL, args=[repo.pk]), _form_data(token=REPLACEMENT_TOKEN)
    )

    repo.refresh_from_db()
    assert repo.token == REPLACEMENT_TOKEN


@pytest.mark.django_db
def test_the_delete_page_refuses_a_repo_with_live_rows(
    mock_site_context: Site, staff_client: Client
) -> None:
    repo = ContentRepoFactory(name="Algebra")
    _own_live_topic(repo)
    _own_live_topic(repo)
    url = reverse(DELETE_URL, args=[repo.pk])

    page = staff_client.get(url)
    staff_client.post(url, {"post": "yes"})

    [line] = page.context["protected"]
    assert "Algebra" in line
    assert "2" in line
    assert "topics" in line
    assert ContentRepo.objects.filter(pk=repo.pk).exists()


@pytest.mark.django_db
def test_a_bulk_delete_of_a_repo_with_rows_and_one_without_deletes_neither(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    owning = cast(ContentRepo, ContentRepoFactory())
    _own_live_topic(owning)
    empty = cast(ContentRepo, ContentRepoFactory())

    _bulk_delete(staff_client, [owning, empty])

    assert ContentRepo.objects.count() == 2


@pytest.mark.django_db
def test_a_repo_that_owns_only_retired_rows_is_deleted(
    mock_site_context: Site, staff_client: Client
) -> None:
    repo = ContentRepoFactory()
    _own_retired_topic(repo)
    content_save = ContentSaveFactory(content_repo=repo)

    staff_client.post(reverse(DELETE_URL, args=[repo.pk]), {"post": "yes"})

    content_save = ContentSave.objects.get(pk=content_save.pk)
    assert not ContentRepo.objects.exists()
    assert not ContentOwnership.objects.exists()
    assert content_save.content_repo is None


@pytest.mark.django_db
def test_the_change_list_shows_only_the_current_sites_repos(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    ContentRepoFactory(name="Ours")
    with site_context(SiteFactory(name="Other")):
        ContentRepoFactory(name="Theirs")

    body = staff_client.get(reverse(LIST_URL)).content.decode()

    assert "Ours" in body
    assert "Theirs" not in body


@pytest.mark.django_db
def test_another_sites_repo_cannot_be_deleted(
    mock_site_context: Site, staff_client: Client
) -> None:
    with site_context(SiteFactory(name="Other")):
        theirs = ContentRepoFactory(name="Theirs")
    url = reverse(DELETE_URL, args=[theirs.pk])

    page = staff_client.get(url)
    staff_client.post(url, {"post": "yes"})

    assert page.status_code == 302
    assert ContentRepo._base_manager.filter(pk=theirs.pk).exists()


def _stall(save: ContentRepoSave) -> None:
    ContentRepoSave._base_manager.filter(pk=save.pk).update(
        requested_at=timezone.now() - timedelta(days=1)
    )


@pytest.mark.django_db
def test_the_delete_page_refuses_a_repo_with_a_save_in_flight(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    repo = ContentRepoFactory(name="Algebra")
    ContentRepoSaveFactory(content_repo=repo)
    url = reverse(DELETE_URL, args=[repo.pk])

    page = staff_client.get(url)
    staff_client.post(url, {"post": "yes"})

    assert page.context["protected"] == [RUNNING_SAVE_LINE.format(name="Algebra")]
    assert ContentRepo.objects.filter(pk=repo.pk).exists()


@pytest.mark.django_db
def test_the_bulk_action_refuses_a_repo_with_a_save_in_flight(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    busy = cast(ContentRepo, ContentRepoFactory())
    ContentRepoSaveFactory(content_repo=busy)
    idle = cast(ContentRepo, ContentRepoFactory())

    _bulk_delete(staff_client, [busy, idle])

    assert ContentRepo.objects.count() == 2


@pytest.mark.django_db
def test_a_repo_with_a_stalled_save_can_be_deleted(
    mock_site_context: Site, staff_client: Client
) -> None:
    repo = ContentRepoFactory()
    _stall(ContentRepoSaveFactory(content_repo=repo))

    staff_client.post(reverse(DELETE_URL, args=[repo.pk]), {"post": "yes"})

    assert not ContentRepo.objects.exists()


@pytest.mark.django_db
def test_a_host_change_with_a_blank_token_removes_the_token_and_says_so(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    repo = ContentRepoFactory(token=STORED_TOKEN)

    response = staff_client.post(
        reverse(CHANGE_URL, args=[repo.pk]),
        _form_data(clone_url="https://other.example.com/org/algebra.git"),
        follow=True,
    )

    repo.refresh_from_db()
    assert not repo.token
    assert messages.WARNING in [m.level for m in response.context["messages"]]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "clone_url",
    [
        "https://GIT.example.com/org/algebra.git",
        "https://git.example.com:443/org/algebra.git",
        "https://git.example.com/org/other.git",
    ],
)
def test_a_change_that_keeps_the_host_keeps_the_token(
    mock_site_context: Site, staff_client: Client, clone_url: str
) -> None:
    repo = ContentRepoFactory(
        clone_url="https://git.example.com/org/algebra.git", token=STORED_TOKEN
    )

    response = staff_client.post(
        reverse(CHANGE_URL, args=[repo.pk]),
        _form_data(clone_url=clone_url),
        follow=True,
    )

    repo.refresh_from_db()
    assert repo.token == STORED_TOKEN
    assert messages.WARNING not in [m.level for m in response.context["messages"]]


@pytest.mark.django_db
def test_an_out_of_range_port_is_an_error_on_the_clone_url_field(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    repo = ContentRepoFactory(token=STORED_TOKEN)

    response = staff_client.post(
        reverse(CHANGE_URL, args=[repo.pk]),
        _form_data(clone_url="https://git.example.com:99999/org/algebra.git"),
    )

    assert response.status_code == 200
    assert response.context["adminform"].form.has_error("clone_url", code="invalid_url")


@pytest.mark.django_db
def test_correcting_a_stored_url_with_a_bad_port_removes_the_token(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    repo = ContentRepoFactory(
        clone_url="https://git.example.com:99999/org/algebra.git", token=STORED_TOKEN
    )

    staff_client.post(
        reverse(CHANGE_URL, args=[repo.pk]),
        _form_data(clone_url="https://git.example.com/org/algebra.git"),
    )

    repo.refresh_from_db()
    assert repo.clone_url == "https://git.example.com/org/algebra.git"
    assert not repo.token


@pytest.mark.django_db
def test_a_new_token_with_a_new_host_is_stored(
    mock_site_context: Site, staff_client: Client
) -> None:
    repo = ContentRepoFactory(token=STORED_TOKEN)

    staff_client.post(
        reverse(CHANGE_URL, args=[repo.pk]),
        _form_data(
            clone_url="https://other.example.com/org/algebra.git",
            token=REPLACEMENT_TOKEN,
        ),
    )

    repo.refresh_from_db()
    assert repo.token == REPLACEMENT_TOKEN
