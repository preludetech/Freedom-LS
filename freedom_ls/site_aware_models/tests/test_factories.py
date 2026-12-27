"""Tests for site_aware_models factories."""

import factory
import pytest

from django.contrib.sites.models import Site

from freedom_ls.site_aware_models.factories import SiteAwareFactory
from freedom_ls.site_aware_models.tests.admin_export_stubs import StubExportRow


class StubExportRowFactory(SiteAwareFactory):
    class Meta:
        model = StubExportRow

    name = factory.Sequence(lambda n: f"row {n}")


@pytest.mark.django_db
class TestSiteAwareFactory:
    def test_picks_up_site_from_mock_site_context(
        self, mock_site_context: Site
    ) -> None:
        """SiteAwareFactory subclass should automatically get site from thread-local context."""
        row = StubExportRowFactory()
        assert row.site == mock_site_context

    def test_site_can_be_overridden_explicitly(self, mock_site_context: Site) -> None:
        """Site can be explicitly overridden when creating an object."""
        other_site = Site.objects.create(domain="other.example.com", name="Other Site")
        row = StubExportRowFactory(site=other_site)
        assert row.site == other_site
        assert row.site != mock_site_context
