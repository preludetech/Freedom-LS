"""Tests for freedom_ls.reports.views (the generate and download admin views)."""

from __future__ import annotations

import urllib.parse
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from types import ModuleType
from unittest.mock import patch

import pytest
from lxml import html

from django.core.files.base import ContentFile
from django.test import override_settings
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.reports.factories import GeneratedReportFactory
from freedom_ls.reports.models import GeneratedReport
from freedom_ls.role_based_permissions.loader import clear_caches
from freedom_ls.role_based_permissions.types import SCOPE_OBJECT, Role, SiteRolesConfig
from freedom_ls.role_based_permissions.utils import assign_object_role

pytestmark = pytest.mark.django_db

type AssertNumQueries = Callable[[int], AbstractContextManager[None]]


def _generate_url() -> str:
    return reverse("admin:freedom_ls_reports_generatedreport_generate")


def _download_url(report_pk: object) -> str:
    return reverse(
        "admin:freedom_ls_reports_generatedreport_download", args=[report_pk]
    )


def _staff_user_with_cohort_view_permission(cohort: object) -> object:
    user = UserFactory(is_staff=True)
    assign_object_role(user, cohort, "cohort_viewer")
    return user


@contextmanager
def _role_config_granting_view_cohort_only(site_name: str) -> Iterator[None]:
    """A role config whose cohort_viewer can see a cohort but not report on it.

    Every built-in role that can see a cohort also holds
    download_cohort_report, so proving the report check is enforced needs a
    role config that deliberately withholds it. Built the way
    role_based_permissions/tests/test_loader.py builds a fake config module.
    """
    module_path = "fake_permissions_module_for_test_download_cohort_report"
    fake_module = ModuleType(module_path)
    fake_module.ROLES = SiteRolesConfig(
        {
            "cohort_viewer": Role(
                display_name="Cohort viewer",
                permissions=frozenset({"freedom_ls_learner_management.view_cohort"}),
                assignment_scope=SCOPE_OBJECT,
            ),
        }
    )
    with (
        override_settings(FREEDOMLS_PERMISSIONS_MODULES={site_name: module_path}),
        patch(
            "freedom_ls.role_based_permissions.loader.import_module",
            return_value=fake_module,
        ),
    ):
        clear_caches()
        try:
            yield
        finally:
            clear_caches()


def _save_ready_file(report: GeneratedReport) -> None:
    report.file.save(
        "cohort-report.pdf", ContentFile(b"%PDF-1.4 test bytes"), save=True
    )


class TestGenerateReportViewGet:
    def test_renders_cohorts_the_user_can_see(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory(name="Alpha Cohort")
        user = _staff_user_with_cohort_view_permission(cohort)
        client.force_login(user)

        response = client.get(_generate_url())

        assert response.status_code == 200
        assert "Alpha Cohort" in response.content.decode()

    def test_renders_inside_the_admin_shell_with_the_sidebar(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        client.force_login(_staff_user_with_cohort_view_permission(cohort))

        response = client.get(_generate_url())

        # each_context is what supplies these; a hand-rolled context dict
        # silently drops the whole admin shell.
        assert response.context["is_nav_sidebar_enabled"] is True
        assert 'id="nav-sidebar"' in response.content.decode()

    def test_renders_exactly_one_h1(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        client.force_login(_staff_user_with_cohort_view_permission(cohort))

        response = client.get(_generate_url())

        # The admin header already emits the page's h1; a second one in the
        # content block reads as the title printed twice. Unfold's hidden
        # shortcuts dialog carries its own h1, which is not page content.
        page_h1s = html.fromstring(response.content).xpath(
            "//h1[not(ancestor::*[@x-show='shortcutsOpen'])]"
        )
        assert len(page_h1s) == 1

    def test_breadcrumb_trail_links_back_to_the_changelist(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        client.force_login(_staff_user_with_cohort_view_permission(cohort))

        response = client.get(_generate_url())

        changelist_url = reverse("admin:freedom_ls_reports_generatedreport_changelist")
        assert f'href="{changelist_url}"' in response.content.decode()


class TestGenerateReportViewPost:
    def test_user_without_view_cohort_permission_gets_404_and_creates_no_row(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        user = UserFactory(is_staff=True)
        client.force_login(user)

        response = client.post(_generate_url(), data={"cohort": str(cohort.pk)})

        assert response.status_code == 404
        assert GeneratedReport.objects.filter(cohort=cohort).count() == 0

    def test_user_with_permission_creates_pending_report(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        user = _staff_user_with_cohort_view_permission(cohort)
        client.force_login(user)

        client.post(_generate_url(), data={"cohort": str(cohort.pk)})

        report = GeneratedReport.objects.get(cohort=cohort)
        assert report.status == GeneratedReport.STATUS_PENDING

    def test_created_report_uses_the_cohorts_site_id(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        user = _staff_user_with_cohort_view_permission(cohort)
        client.force_login(user)

        client.post(_generate_url(), data={"cohort": str(cohort.pk)})

        report = GeneratedReport.objects.get(cohort=cohort)
        assert report.site_id == cohort.site_id

    def test_two_simultaneous_creates_produce_exactly_one_report(
        self, mock_site_context: object, client: object, mocker: object
    ) -> None:
        """Exercises the partial unique index's IntegrityError guard directly,
        bypassing the view's friendly pre-check so the real DB constraint --
        not the pre-check -- is what is under test."""
        cohort = CohortFactory()
        user = _staff_user_with_cohort_view_permission(cohort)
        client.force_login(user)
        mocker.patch(
            "freedom_ls.reports.services.has_inflight_report", return_value=False
        )

        client.post(_generate_url(), data={"cohort": str(cohort.pk)})
        client.post(_generate_url(), data={"cohort": str(cohort.pk)})

        assert GeneratedReport.objects.filter(cohort=cohort).count() == 1

    def test_user_whose_role_lacks_download_cohort_report_is_refused(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        user = UserFactory(is_staff=True)
        with _role_config_granting_view_cohort_only(mock_site_context.name):
            assign_object_role(user, cohort, "cohort_viewer")
            client.force_login(user)

            response = client.post(_generate_url(), data={"cohort": str(cohort.pk)})

        assert response.status_code == 403
        assert GeneratedReport.objects.filter(cohort=cohort).count() == 0


class TestDownloadReportView:
    def test_user_without_view_cohort_permission_gets_403(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY
        )
        _save_ready_file(report)
        user = UserFactory(is_staff=True)
        client.force_login(user)

        response = client.get(_download_url(report.pk))

        assert response.status_code == 403

    def test_anonymous_user_redirected_to_admin_login(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY
        )

        response = client.get(_download_url(report.pk))

        assert response.status_code == 302
        assert "/login" in response.url

    def test_pending_report_404s(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_PENDING
        )
        user = _staff_user_with_cohort_view_permission(cohort)
        client.force_login(user)

        response = client.get(_download_url(report.pk))

        assert response.status_code == 404

    def test_ready_report_is_downloadable_attachment(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY
        )
        _save_ready_file(report)
        user = _staff_user_with_cohort_view_permission(cohort)
        client.force_login(user)

        response = client.get(_download_url(report.pk))

        assert response.status_code == 200
        assert response["Content-Disposition"].startswith("attachment;")

    def test_a_download_writes_an_exported_entry_for_the_django_admin(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY
        )
        _save_ready_file(report)
        user = _staff_user_with_cohort_view_permission(cohort)
        client.force_login(user)

        client.get(_download_url(report.pk))

        entry = AuditLogEntry.objects.get(action="report.exported")
        assert entry.actor == user
        assert entry.details == {
            "report_id": str(report.pk),
            "surface": "django_admin",
        }

    def test_filename_names_the_organisation_and_the_cohort(
        self, mock_site_context: object, client: object
    ) -> None:
        organisation = OrganisationFactory(name="Northside College")
        cohort = CohortFactory(name="Cohort A", organisation=organisation)
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY
        )
        _save_ready_file(report)
        user = _staff_user_with_cohort_view_permission(cohort)
        client.force_login(user)

        response = client.get(_download_url(report.pk))

        assert (
            'filename="northside-college-cohort-a-progress-report.pdf"'
            in response["Content-Disposition"]
        )

    def test_non_latin_organisation_name_survives_in_the_filename(
        self, mock_site_context: object, client: object
    ) -> None:
        organisation = OrganisationFactory(name="Опора")
        cohort = CohortFactory(organisation=organisation)
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY
        )
        _save_ready_file(report)
        user = _staff_user_with_cohort_view_permission(cohort)
        client.force_login(user)

        response = client.get(_download_url(report.pk))

        content_disposition = response["Content-Disposition"]
        assert "filename*=utf-8''" in content_disposition
        encoded_filename = content_disposition.split("filename*=utf-8''", 1)[1]
        assert "опора" in urllib.parse.unquote(encoded_filename)

    def test_slash_in_organisation_name_never_reaches_the_header(
        self, mock_site_context: object, client: object
    ) -> None:
        organisation = OrganisationFactory(name="Path/Slash Org")
        cohort = CohortFactory(organisation=organisation)
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY
        )
        _save_ready_file(report)
        user = _staff_user_with_cohort_view_permission(cohort)
        client.force_login(user)

        response = client.get(_download_url(report.pk))

        assert "/" not in response["Content-Disposition"]

    def test_download_issues_no_extra_query_for_the_organisation(
        self,
        mock_site_context: object,
        client: object,
        django_assert_max_num_queries: AssertNumQueries,
    ) -> None:
        organisation = OrganisationFactory(name="Northside College")
        cohort = CohortFactory(organisation=organisation)
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY
        )
        _save_ready_file(report)
        user = _staff_user_with_cohort_view_permission(cohort)
        client.force_login(user)
        # can()'s role-assignment check warms process-level ContentType/role-
        # config caches the first time it runs, independent of this change --
        # one throwaway request settles those caches so the counted request's
        # total reflects only this view's own queries.
        client.get(_download_url(report.pk))

        # can() fetches the cohort's site directly (one query) and checks the
        # organisation- and cohort-level grants as two separate queries,
        # unlike all_cohorts_visible_to's single combined queryset. The ninth
        # is the insert of the download's audit entry.
        with django_assert_max_num_queries(9):
            client.get(_download_url(report.pk))

    def test_ready_report_response_carries_no_store_cache_header(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY
        )
        _save_ready_file(report)
        user = _staff_user_with_cohort_view_permission(cohort)
        client.force_login(user)

        response = client.get(_download_url(report.pk))

        # admin_view() layers its own never_cache directives on top of ours,
        # so assert the directive we set is present rather than an exact
        # match against the merged header.
        assert "no-store" in response["Cache-Control"]

    def test_row_with_missing_storage_file_404s(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY
        )
        _save_ready_file(report)
        report.file.storage.delete(report.file.name)
        user = _staff_user_with_cohort_view_permission(cohort)
        client.force_login(user)

        response = client.get(_download_url(report.pk))

        assert response.status_code == 404

    def test_user_whose_role_lacks_download_cohort_report_is_refused(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory()
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY
        )
        _save_ready_file(report)
        user = UserFactory(is_staff=True)
        with _role_config_granting_view_cohort_only(mock_site_context.name):
            assign_object_role(user, cohort, "cohort_viewer")
            client.force_login(user)

            response = client.get(_download_url(report.pk))

        assert response.status_code == 403


def _organisation_admin_user(organisation: object) -> object:
    """Staff with an organisation role and no per-cohort role assignment."""
    user = UserFactory(is_staff=True)
    assign_object_role(user, organisation, "organisation_admin")
    return user


class TestGenerateReportViewOrganisationScoping:
    """The cohort dropdown and its POST re-check must honour the organisation
    role, which a per-cohort cohort_viewer assignment can never carry."""

    def test_dropdown_offers_every_cohort_in_the_organisation(
        self, mock_site_context: object, client: object
    ) -> None:
        organisation = OrganisationFactory()
        CohortFactory(name="Alpha Cohort", organisation=organisation)
        CohortFactory(name="Bravo Cohort", organisation=organisation)
        client.force_login(_organisation_admin_user(organisation))

        content = client.get(_generate_url()).content.decode()

        assert "Alpha Cohort" in content
        assert "Bravo Cohort" in content

    def test_dropdown_omits_cohorts_from_another_organisation(
        self, mock_site_context: object, client: object
    ) -> None:
        organisation = OrganisationFactory()
        CohortFactory(name="Alpha Cohort", organisation=organisation)
        CohortFactory(name="Foreign Cohort", organisation=OrganisationFactory())
        client.force_login(_organisation_admin_user(organisation))

        content = client.get(_generate_url()).content.decode()

        assert "Alpha Cohort" in content
        assert "Foreign Cohort" not in content

    def test_post_creates_a_report_for_a_cohort_in_the_organisation(
        self, mock_site_context: object, client: object
    ) -> None:
        organisation = OrganisationFactory()
        cohort = CohortFactory(organisation=organisation)
        client.force_login(_organisation_admin_user(organisation))

        client.post(_generate_url(), data={"cohort": str(cohort.pk)})

        report = GeneratedReport.objects.get(cohort=cohort)
        assert report.status == GeneratedReport.STATUS_PENDING

    def test_post_for_another_organisations_cohort_creates_nothing(
        self, mock_site_context: object, client: object
    ) -> None:
        cohort = CohortFactory(organisation=OrganisationFactory())
        client.force_login(_organisation_admin_user(OrganisationFactory()))

        response = client.post(_generate_url(), data={"cohort": str(cohort.pk)})

        assert response.status_code == 404
        assert GeneratedReport.objects.filter(cohort=cohort).count() == 0


class TestDownloadReportViewOrganisationScoping:
    def test_organisation_role_holder_downloads_a_report_in_their_organisation(
        self, mock_site_context: object, client: object
    ) -> None:
        organisation = OrganisationFactory()
        report = GeneratedReportFactory(
            cohort=CohortFactory(organisation=organisation),
            status=GeneratedReport.STATUS_READY,
        )
        _save_ready_file(report)
        client.force_login(_organisation_admin_user(organisation))

        response = client.get(_download_url(report.pk))

        assert response.status_code == 200

    def test_another_organisations_report_is_403(
        self, mock_site_context: object, client: object
    ) -> None:
        report = GeneratedReportFactory(
            cohort=CohortFactory(organisation=OrganisationFactory()),
            status=GeneratedReport.STATUS_READY,
        )
        _save_ready_file(report)
        client.force_login(_organisation_admin_user(OrganisationFactory()))

        response = client.get(_download_url(report.pk))

        assert response.status_code == 403


class TestGenerateReportViewCohortLabels:
    def test_dropdown_labels_name_the_organisation(
        self, mock_site_context: object, client: object
    ) -> None:
        """The picker is the one place an admin chooses between two cohorts
        that may legitimately share a name."""
        organisation = OrganisationFactory(name="Northside College")
        CohortFactory(name="Year 9 Maths", organisation=organisation)
        client.force_login(_organisation_admin_user(organisation))

        content = client.get(_generate_url()).content.decode()

        assert "Northside College — Year 9 Maths" in content
