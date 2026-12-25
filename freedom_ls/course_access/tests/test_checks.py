"""Tests for the course_access Django system check."""

from __future__ import annotations

import pytest

from django.apps import apps
from django.conf import settings
from django.test import override_settings

from freedom_ls.content_engine.factories import CourseFactory

DEFAULT_BACKEND = "freedom_ls.course_access.backends.FreeOnlyCourseAccessBackend"
APPLICATION_BACKEND = (
    "freedom_ls.course_applications.backends.ApplicationCourseAccessBackend"
)
INSTALLED_APPS_WITHOUT_COURSE_APPLICATIONS = [
    app for app in settings.INSTALLED_APPS if app != "freedom_ls.course_applications"
]


@pytest.mark.django_db
class TestCourseAccessSystemCheck:
    """The Django system check surfaces bad access_config."""

    @override_settings(COURSE_ACCESS_BACKEND=DEFAULT_BACKEND)
    def test_valid_and_empty_configs_produce_no_errors(self, mock_site_context):
        from freedom_ls.course_access.checks import check_course_access_configs

        CourseFactory(access_config={"access_type": "free"})
        CourseFactory(access_config={})
        errors = check_course_access_configs(app_configs=None)
        assert errors == []

    @override_settings(COURSE_ACCESS_BACKEND=DEFAULT_BACKEND)
    def test_bad_access_config_produces_an_error_naming_the_course(
        self, mock_site_context
    ):
        from freedom_ls.content_engine.models import Course
        from freedom_ls.course_access.checks import check_course_access_configs

        course = CourseFactory(slug="bad-course")
        # A queryset update skips load-time validation.
        Course.objects.filter(pk=course.pk).update(
            access_config={"access_type": "application_gated"}
        )
        errors = check_course_access_configs(app_configs=None)
        assert [error.id for error in errors] == ["freedom_ls_course_access.E002"]
        assert "bad-course" in errors[0].msg

    @override_settings(COURSE_ACCESS_BACKEND="")
    def test_unset_backend_reports_required_setting_error(self, mock_site_context):
        """An unset COURSE_ACCESS_BACKEND reports a clear E001 instead of crashing."""
        from freedom_ls.course_access.checks import check_course_access_configs

        errors = check_course_access_configs(app_configs=None)
        assert len(errors) == 1
        assert errors[0].id == "freedom_ls_course_access.E001"
        assert "COURSE_ACCESS_BACKEND" in errors[0].msg


class TestPreviewOverridesDisabledInProductionCheck:
    """W001: warn when a preview override is left on outside DEBUG."""

    @override_settings(
        DEBUG=False,
        OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=True,
        OVERRIDE_COURSE_ACCESS_TO_FREE=False,
    )
    def test_fires_when_visibility_override_on_and_debug_false(self):
        from freedom_ls.course_access.checks import (
            check_preview_overrides_disabled_in_production,
        )

        warnings = check_preview_overrides_disabled_in_production(app_configs=None)

        assert len(warnings) == 1
        assert warnings[0].id == "freedom_ls_course_access.W001"
        assert "OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE" in warnings[0].msg

    @override_settings(
        DEBUG=False,
        OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=False,
        OVERRIDE_COURSE_ACCESS_TO_FREE=True,
    )
    def test_fires_when_access_override_on_and_debug_false(self):
        from freedom_ls.course_access.checks import (
            check_preview_overrides_disabled_in_production,
        )

        warnings = check_preview_overrides_disabled_in_production(app_configs=None)

        assert len(warnings) == 1
        assert warnings[0].id == "freedom_ls_course_access.W001"
        assert "OVERRIDE_COURSE_ACCESS_TO_FREE" in warnings[0].msg

    @override_settings(
        DEBUG=False,
        OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=True,
        OVERRIDE_COURSE_ACCESS_TO_FREE=True,
    )
    def test_fires_once_listing_both_names_when_both_overrides_on(self):
        from freedom_ls.course_access.checks import (
            check_preview_overrides_disabled_in_production,
        )

        warnings = check_preview_overrides_disabled_in_production(app_configs=None)

        assert len(warnings) == 1
        assert "OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE" in warnings[0].msg
        assert "OVERRIDE_COURSE_ACCESS_TO_FREE" in warnings[0].msg

    @override_settings(
        DEBUG=True,
        OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=True,
        OVERRIDE_COURSE_ACCESS_TO_FREE=True,
    )
    def test_silent_when_debug_true_even_with_overrides_on(self):
        from freedom_ls.course_access.checks import (
            check_preview_overrides_disabled_in_production,
        )

        warnings = check_preview_overrides_disabled_in_production(app_configs=None)

        assert warnings == []

    @override_settings(
        DEBUG=False,
        OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=False,
        OVERRIDE_COURSE_ACCESS_TO_FREE=False,
    )
    def test_silent_when_both_overrides_off(self):
        from freedom_ls.course_access.checks import (
            check_preview_overrides_disabled_in_production,
        )

        warnings = check_preview_overrides_disabled_in_production(app_configs=None)

        assert warnings == []


class TestCourseAccessBackendAppInstalledCheck:
    """E003: warn when COURSE_ACCESS_BACKEND names an app that isn't installed."""

    @override_settings(
        COURSE_ACCESS_BACKEND=APPLICATION_BACKEND,
        INSTALLED_APPS=INSTALLED_APPS_WITHOUT_COURSE_APPLICATIONS,
    )
    def test_fires_when_course_applications_app_is_not_installed(self):
        from freedom_ls.course_access.checks import (
            check_course_access_backend_app_installed,
        )

        errors = check_course_access_backend_app_installed(app_configs=None)

        assert len(errors) == 1
        assert errors[0].id == "freedom_ls_course_access.E003"

    @override_settings(COURSE_ACCESS_BACKEND=APPLICATION_BACKEND)
    def test_silent_for_reference_config(self):
        from freedom_ls.course_access.checks import (
            check_course_access_backend_app_installed,
        )

        errors = check_course_access_backend_app_installed(app_configs=None)

        assert errors == []

    @override_settings(COURSE_ACCESS_BACKEND="config.access.MyBackend")
    def test_silent_for_non_fls_path(self):
        from freedom_ls.course_access.checks import (
            check_course_access_backend_app_installed,
        )

        errors = check_course_access_backend_app_installed(app_configs=None)

        assert errors == []

    @override_settings(COURSE_ACCESS_BACKEND="")
    def test_silent_when_backend_is_unset(self):
        from freedom_ls.course_access.checks import (
            check_course_access_backend_app_installed,
        )

        errors = check_course_access_backend_app_installed(app_configs=None)

        assert errors == []

    @override_settings(COURSE_ACCESS_BACKEND="freedom_ls.not_an_app.backends.Backend")
    def test_silent_when_app_configs_excludes_course_access(self):
        from freedom_ls.course_access.checks import (
            check_course_access_backend_app_installed,
        )

        unrelated_app_config = apps.get_app_config("freedom_ls_content_engine")
        errors = check_course_access_backend_app_installed(
            app_configs=[unrelated_app_config]
        )

        assert errors == []
