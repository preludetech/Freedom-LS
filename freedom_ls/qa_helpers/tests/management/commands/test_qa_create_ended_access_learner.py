"""Re-running the ended access learner seed makes the learner active again."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.learner_management.learner_actions import deactivate_learner
from freedom_ls.learner_management.models import Learner

pytestmark = pytest.mark.dev_tooling

LEARNER_EMAIL = "qa.ended@email.com"


@pytest.fixture
def qa_site(mock_site_context) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


@pytest.mark.django_db(transaction=True)
def test_a_rerun_reactivates_a_deactivated_learner(qa_site):
    call_command("qa_create_ended_access_learner", "DemoDev")
    learner = Learner._base_manager.get(user__email=LEARNER_EMAIL)
    deactivate_learner(learner)

    call_command("qa_create_ended_access_learner", "DemoDev")

    learner.refresh_from_db()
    assert learner.is_active is True
