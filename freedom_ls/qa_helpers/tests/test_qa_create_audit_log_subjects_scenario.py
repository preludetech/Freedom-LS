"""The audit log subjects seed force deletes the learner it made, so it runs
here end to end with real commits: the on-commit receivers of that learner's
registration must run before the learner goes, or the rest of the commit's
receivers are dropped."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.learner_management.models import Learner
from freedom_ls.qa_helpers.management.commands.qa_seed_attempt_status import (
    ADMIN_EMAIL,
)
from freedom_ls.qa_helpers.seed_defaults import default_seed_site_name

pytestmark = pytest.mark.dev_tooling


@pytest.mark.django_db(transaction=True)
def test_the_seed_writes_every_entry_and_leaves_gone_learner_deleted() -> None:
    site = Site.objects.create(name=default_seed_site_name(), domain="testserver")
    UserFactory(email=ADMIN_EMAIL, site=site, superuser=True)

    call_command("qa_create_audit_log_subjects_scenario")

    actions = sorted(AuditLogEntry.unscoped.values_list("action", flat=True))
    for action in (
        "extra_attempts.given",
        "extra_attempts.revoked",
        "mark.moderated",
        "question.viewed",
        "conversation.viewed",
        "learner.removed",
        "application.approved",
        "application.rejected",
        "bulk_action.completed",
    ):
        assert action in actions
    assert not Learner._base_manager.filter(user__email="gone@example.com").exists()
