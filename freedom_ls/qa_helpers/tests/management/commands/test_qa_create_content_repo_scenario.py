"""The content repo seed builds one repo, and a second run adds nothing."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_engine.models import ContentRepo
from freedom_ls.qa_helpers.tests.seed_identity import TEST_DATA_PATTERN

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def qa_site(mock_site_context) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


def test_a_second_run_resets_the_same_repo_and_adds_no_rows(qa_site):
    call_command("qa_create_content_repo_scenario")
    repo = ContentRepo.objects.get()
    ContentRepo.objects.filter(pk=repo.pk).update(content_path="elsewhere")
    entries = AuditLogEntry._base_manager.count()

    call_command("qa_create_content_repo_scenario")

    reset = ContentRepo.objects.get()
    assert reset.pk == repo.pk
    assert reset.site == qa_site
    assert reset.content_path == "courses"
    assert reset.token
    assert AuditLogEntry._base_manager.count() == entries


def test_the_repo_reads_as_a_real_one(qa_site):
    call_command("qa_create_content_repo_scenario")

    repo = ContentRepo.objects.get()
    texts = [repo.name, repo.clone_url, repo.default_branch, repo.content_path]
    assert [text for text in texts if TEST_DATA_PATTERN.search(text)] == []
