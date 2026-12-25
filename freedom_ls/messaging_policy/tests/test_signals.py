from __future__ import annotations

from collections.abc import Callable

import pytest

from django.contrib.sites.models import Site

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import LearnerCourseRegistration
from freedom_ls.messaging_policy.factories import (
    CohortCourseRegistrationMessagingConfigFactory,
    LearnerCourseRegistrationMessagingConfigFactory,
)
from freedom_ls.messaging_policy.models import (
    LearnerCourseRegistrationMessagingConfig,
    MessagingFlag,
)

pytestmark = pytest.mark.django_db


def _restart_individual(
    config_flag: MessagingFlag | None,
) -> LearnerCourseRegistration:
    learner = LearnerFactory()
    registration = LearnerCourseRegistrationFactory(learner=learner)
    if config_flag is not None:
        LearnerCourseRegistrationMessagingConfigFactory(
            registration=registration, learner_to_course_peer=config_flag
        )
    return restart_course(
        learner, registration.course, actor=UserFactory(), reason="Fresh start"
    )


def _restart_cohort(config_flag: MessagingFlag | None) -> LearnerCourseRegistration:
    learner = LearnerFactory()
    cohort = CohortFactory(organisation=learner.organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    registration = CohortCourseRegistrationFactory(cohort=cohort)
    if config_flag is not None:
        CohortCourseRegistrationMessagingConfigFactory(
            registration=registration, learner_to_course_peer=config_flag
        )
    return restart_course(
        learner, registration.course, actor=UserFactory(), reason="Fresh start"
    )


RESTARTS = [_restart_individual, _restart_cohort]


@pytest.mark.parametrize(
    ("restart", "flag"),
    [
        (_restart_individual, MessagingFlag.OPEN),
        (_restart_cohort, MessagingFlag.CLOSED),
    ],
)
def test_a_restart_carries_the_earlier_runs_course_peer_flag(
    mock_site_context: Site,
    restart: Callable[[MessagingFlag | None], LearnerCourseRegistration],
    flag: MessagingFlag,
) -> None:
    new = restart(flag)

    assert new.messaging_config.learner_to_course_peer == flag


@pytest.mark.parametrize("restart", RESTARTS)
def test_a_restart_creates_no_config_when_the_earlier_run_had_none(
    mock_site_context: Site,
    restart: Callable[[MessagingFlag | None], LearnerCourseRegistration],
) -> None:
    new = restart(None)

    assert not LearnerCourseRegistrationMessagingConfig._base_manager.filter(
        registration=new
    ).exists()
