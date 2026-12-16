"""Re-running the bulk operations seed makes its listed learners active again."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.learner_management.learner_actions import deactivate_learner
from freedom_ls.learner_management.models import Learner
from freedom_ls.qa_helpers.management.commands.qa_create_bulk_operations_scenario import (
    REMOVED_EMAIL,
    SOLO_EMAIL,
)

pytestmark = pytest.mark.dev_tooling


@pytest.fixture
def qa_site(mock_site_context) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    Site.objects.create(name="Other", domain="other.example.com")
    return site


@pytest.mark.django_db(transaction=True)
def test_a_rerun_reactivates_a_listed_learner_but_not_the_removed_one(qa_site):
    call_command("qa_create_bulk_operations_scenario", "--site-name", "DemoDev")
    listed = Learner._base_manager.get(user__email=SOLO_EMAIL)
    deactivate_learner(listed)
    removed = Learner._base_manager.get(user__email=REMOVED_EMAIL)
    assert removed.is_active is False

    call_command("qa_create_bulk_operations_scenario", "--site-name", "DemoDev")

    listed.refresh_from_db()
    removed.refresh_from_db()
    assert listed.is_active is True
    assert removed.is_active is False
