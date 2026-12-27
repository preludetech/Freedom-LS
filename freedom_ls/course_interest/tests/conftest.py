"""Collection guard for the course_interest tests."""

from freedom_ls.base.tests.analytics_fixtures import stand_in_analytics
from freedom_ls.site_aware_models.tests.site_context import mock_site_context
from freedom_ls.tests.app_guards import ignore_tests_unless_installed

collect_ignore_glob = ignore_tests_unless_installed("freedom_ls.course_interest")

__all__ = ["stand_in_analytics"]
