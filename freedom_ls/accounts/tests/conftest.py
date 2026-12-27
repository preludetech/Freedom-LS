"""Shared fixtures for `accounts` tests.

The legal-document fixtures live in the top-level conftest."""

from freedom_ls.base.tests.analytics_fixtures import stand_in_analytics
from freedom_ls.site_aware_models.tests.site_context import (
    mock_site_context,
    site_aware_request,
)

__all__ = ["stand_in_analytics"]
