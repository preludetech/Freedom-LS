"""Shared fixtures for `accounts` tests."""

from freedom_ls.accounts.tests.fixtures import (
    legal_repo_mock,
    mock_legal_blobs,
    pathless_profile_picture_storage,
)
from freedom_ls.accounts.tests.playwright_fixtures import logged_in_page, logged_in_user
from freedom_ls.base.tests.analytics_fixtures import stand_in_analytics
from freedom_ls.site_aware_models.tests.site_context import (
    mock_site_context,
    site_aware_request,
)

__all__ = ["stand_in_analytics"]
