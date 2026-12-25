import pytest

from django.contrib.contenttypes.models import ContentType as DjangoContentType
from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import Model
from django.utils import timezone

from freedom_ls.content_engine.factories import (
    ContentOwnershipFactory,
    ContentRepoFactory,
    ContentSaveFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import ContentOwnership, ContentRepo, Topic
from freedom_ls.content_engine.retirable import RETIRABLE_MODELS
from freedom_ls.tests.factories import SiteFactory

SECRET = "s3cret-token"  # noqa: S105 -- a test value  # pragma: allowlist secret


@pytest.mark.django_db
def test_duplicate_repo_name_is_refused_on_one_site(site: Site, mock_site_context):
    ContentRepoFactory(name="Algebra")

    with pytest.raises(ValidationError) as exc_info:
        ContentRepoFactory.build(name="Algebra").full_clean()

    assert (
        "name" in exc_info.value.message_dict
        or "__all__" in exc_info.value.message_dict
    )


@pytest.mark.django_db
def test_duplicate_repo_name_is_refused_by_the_database_on_one_site(
    site: Site, mock_site_context
):
    ContentRepoFactory(name="Algebra")

    with pytest.raises(IntegrityError), transaction.atomic():
        ContentRepoFactory(name="Algebra")


@pytest.mark.django_db
def test_same_repo_name_is_allowed_on_two_sites(site: Site, mock_site_context):
    other_site = SiteFactory()
    ContentRepoFactory(name="Algebra")

    ContentRepoFactory(name="Algebra", site=other_site)

    assert ContentRepo._base_manager.filter(name="Algebra").count() == 2


def _clone_url_error(url: str) -> str | None:
    try:
        ContentRepo(clone_url=url)._meta.get_field("clone_url").run_validators(url)
    except ValidationError as error:
        return " ".join(error.messages)
    return None


def test_plain_https_clone_url_passes():
    assert _clone_url_error("https://git.example.com/org/repo.git") is None


@pytest.mark.parametrize(
    "url",
    [
        "http://git.example.com/org/repo.git",
        "ssh://git@git.example.com/org/repo.git",
        "https://user:s3cret-token@git.example.com/org/repo.git",  # pragma: allowlist secret
        "https://s3cret-token@git.example.com/org/repo.git",
        "https://git.example.com/org/repo.git?token=s3cret-token",
        "https://git.example.com/org/repo.git#s3cret-token",
    ],
)
def test_clone_url_that_is_not_plain_https_is_refused_without_repeating_the_credential(
    url: str,
):
    message = _clone_url_error(url)

    assert message
    assert "s3cret-token" not in message


def test_clone_url_with_an_out_of_range_port_is_refused():
    url = "https://git.example.com:99999/org/repo.git"

    with pytest.raises(ValidationError) as exc_info:
        ContentRepo._meta.get_field("clone_url").run_validators(url)

    assert [error.code for error in exc_info.value.error_list] == ["invalid_url"]


@pytest.mark.parametrize("path", ["", "content", "a/b"])
def test_content_path_inside_the_repo_passes(path: str):
    ContentRepo._meta.get_field("content_path").run_validators(path)


@pytest.mark.parametrize("path", ["/content", "..", "a/../b"])
def test_content_path_that_leaves_the_repo_is_refused(path: str):
    with pytest.raises(ValidationError):
        ContentRepo._meta.get_field("content_path").run_validators(path)


@pytest.mark.django_db
def test_token_is_encrypted_in_the_database_and_read_back(
    site: Site, mock_site_context
):
    repo = ContentRepoFactory(token=SECRET)

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT token FROM freedom_ls_content_engine_contentrepo WHERE id = %s",
            [repo.pk],
        )
        raw = cursor.fetchone()[0]
    repo.refresh_from_db()

    assert SECRET not in raw
    assert repo.token == SECRET


@pytest.mark.django_db
def test_repo_saved_with_an_empty_token_reads_back_with_no_token(
    site: Site, mock_site_context
):
    repo = ContentRepoFactory(token="")

    repo.refresh_from_db()

    assert not repo.token


@pytest.mark.django_db
def test_repo_text_forms_do_not_contain_the_token(site: Site, mock_site_context):
    repo = ContentRepoFactory(token=SECRET)

    assert SECRET not in f"{repo} {repo!r}"


def _ownership_refusal(content_repo: ContentRepo, model: type[Model]) -> str | None:
    """Why a row of `model` cannot be owned by the repo, or None once it is."""
    ownership = ContentOwnershipFactory.build(
        content_repo=content_repo,
        content_type=DjangoContentType.objects.get_for_model(model),
        object_id="10000000-0000-0000-0000-000000000001",
        content_object=None,
    )
    try:
        ownership.full_clean()
        ownership.save()
    except ValidationError as error:
        return f"{model.__name__}: {error.messages}"
    return None


@pytest.mark.django_db
def test_ownership_accepts_every_retirable_model(site: Site, mock_site_context):
    content_repo = ContentRepoFactory()

    refused = [
        refusal
        for model in RETIRABLE_MODELS
        if (refusal := _ownership_refusal(content_repo, model))
    ]

    assert refused == []
    assert ContentOwnership._base_manager.count() == len(RETIRABLE_MODELS)


@pytest.mark.django_db
def test_ownership_of_a_model_a_save_cannot_retire_is_refused_by_full_clean(
    site: Site, mock_site_context
):
    not_retirable = ContentSaveFactory()
    ownership = ContentOwnershipFactory.build(
        content_repo=ContentRepoFactory(), content_object=not_retirable
    )

    with pytest.raises(ValidationError) as exc_info:
        ownership.full_clean()

    [error] = exc_info.value.error_dict["__all__"]
    assert error.code == "not_retirable"


@pytest.mark.django_db
def test_ownership_of_a_model_a_save_cannot_retire_is_refused_by_save(
    site: Site, mock_site_context
):
    not_retirable = ContentSaveFactory()

    with pytest.raises(ValidationError) as exc_info:
        ContentOwnershipFactory(
            content_repo=ContentRepoFactory(), content_object=not_retirable
        )

    assert exc_info.value.code == "not_retirable"


@pytest.mark.django_db
def test_live_rows_are_only_the_live_rows_the_repo_owns(site: Site, mock_site_context):
    repo, other_repo = ContentRepoFactory(), ContentRepoFactory()
    owned, retired, foreign, _unowned = (TopicFactory() for _ in range(4))
    ContentOwnershipFactory(content_object=owned, content_repo=repo)
    ContentOwnershipFactory(content_object=retired, content_repo=repo)
    ContentOwnershipFactory(content_object=foreign, content_repo=other_repo)
    Topic._base_manager.filter(pk=retired.pk).update(retired_at=timezone.now())

    assert list(repo.live_rows(Topic)) == [owned]
