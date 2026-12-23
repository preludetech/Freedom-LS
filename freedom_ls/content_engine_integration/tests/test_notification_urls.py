import pytest

from django.urls import reverse

from freedom_ls.content_engine.factories import ContentRepoSaveFactory
from freedom_ls.content_engine_integration.notification_urls import (
    content_repo_page_url,
)

pytestmark = pytest.mark.django_db


def test_the_url_is_the_repos_admin_page(mock_site_context) -> None:
    # Arrange
    save = ContentRepoSaveFactory()
    # Act
    url = content_repo_page_url(save)
    # Assert
    assert url == reverse(
        "admin:freedom_ls_content_engine_contentrepo_change",
        args=[save.content_repo_id],
    )
