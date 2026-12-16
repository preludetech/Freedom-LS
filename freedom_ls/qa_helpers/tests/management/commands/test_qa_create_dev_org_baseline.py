"""Re-running the dev organisation baseline seed makes its learners active again."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
)
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.learner_management.learner_actions import deactivate_learner
from freedom_ls.learner_management.models import Learner

pytestmark = pytest.mark.dev_tooling


@pytest.fixture
def qa_site(mock_site_context) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    UserFactory(site=site, email="demodev@email.com", is_superuser=True)
    for slug in (
        "functionality-demo-show-end-with-topic",
        "standard-markdown-demo-finance",
        "functionality-demo-course-parts",
        "functionality-demo-show-end-with-quiz",
    ):
        course = CourseFactory(site=site, slug=slug)
    ContentCollectionItemFactory(
        site=site,
        collection_object=course,
        child_object=FormFactory(site=site),
        order=0,
    )
    return site


def _learner(email: str) -> Learner:
    return Learner._base_manager.get(user__email=email)


@pytest.mark.django_db(transaction=True)
def test_a_rerun_reactivates_a_deactivated_learner_but_not_dan(qa_site):
    call_command("qa_create_dev_org_baseline", "--site-name", "DemoDev")
    aaron = _learner("qa.aaron@email.com")
    deactivate_learner(aaron)
    dan = _learner("qa.dan@email.com")
    assert dan.is_active is False

    call_command("qa_create_dev_org_baseline", "--site-name", "DemoDev")

    aaron.refresh_from_db()
    dan.refresh_from_db()
    assert aaron.is_active is True
    assert dan.is_active is False
    assert (
        AuditLogEntry.unscoped.filter(
            action="learner.deactivated", target_object_id=str(dan.pk)
        ).count()
        == 1
    )
