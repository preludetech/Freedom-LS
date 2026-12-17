"""Re-running the learner administration seed makes its active learners active again."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.learner_management.learner_actions import deactivate_learner
from freedom_ls.learner_management.models import Learner
from freedom_ls.qa_helpers.management.commands.qa_create_learner_administration_scenario import (
    _seed,
)
from freedom_ls.tests.factories import SiteFactory

pytestmark = pytest.mark.dev_tooling


def _learner(email: str) -> Learner:
    return Learner._base_manager.get(user__email=email)


@pytest.mark.django_db
@pytest.mark.parametrize("email", ["solo@qa.test", "dflt@qa.test"])
def test_a_rerun_reactivates_a_learner_a_qa_run_deactivated(
    mock_site_context: Site, email: str
) -> None:
    SiteFactory(name="Away")
    _seed(mock_site_context)
    deactivate_learner(_learner(email))

    _seed(mock_site_context)

    assert _learner(email).is_active is True
