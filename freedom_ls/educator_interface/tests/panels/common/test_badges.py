from typing import cast

import pytest

from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.educator_interface.panels.common.badges import (
    active_status_badge,
    learner_status_badge,
    question_version_badge,
    retired_badge,
)
from freedom_ls.form_engine.factories import FormQuestionFactory
from freedom_ls.form_engine.models import FormQuestion, FormQuestionVersion
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.models import Learner
from freedom_ls.organisations.factories import OrganisationFactory


@pytest.mark.parametrize(
    ("is_active", "label", "tone"),
    [(True, "Active", "success"), (False, "Inactive", "muted")],
)
def test_active_status_badge_has_one_label_and_tone_per_state(
    is_active: bool, label: str, tone: str
):
    badge = active_status_badge(is_active)

    assert (badge.label, badge.tone) == (label, tone)


def _learner_in_state(state: str) -> Learner:
    user = UserFactory()
    if state == "pending":
        user.set_unusable_password()
        user.save()
    learner = cast(
        Learner,
        LearnerFactory(
            user=user, organisation=OrganisationFactory(), is_active=state != "inactive"
        ),
    )
    return learner


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("state", "label", "tone"),
    [
        ("active", "Active", "success"),
        ("pending", "Pending", "info"),
        ("inactive", "Inactive", "muted"),
    ],
)
def test_learner_status_badge_has_one_label_and_tone_per_state(
    mock_site_context, state: str, label: str, tone: str
):
    badge = learner_status_badge(_learner_in_state(state))

    assert (badge.label, badge.tone) == (label, tone)


def test_retired_badge_for_a_retired_row_reads_retired_in_the_muted_tone() -> None:
    badge = retired_badge(timezone.now())

    assert badge is not None
    assert (badge.label, badge.tone) == ("Retired", "muted")


def test_retired_badge_for_a_live_row_is_none() -> None:
    assert retired_badge(None) is None


@pytest.mark.parametrize(
    ("pinned", "latest", "retired", "label", "tone"),
    [
        (None, None, False, "Version not recorded", "muted"),
        (None, None, True, "Version not recorded · Retired", "muted"),
        (1, 1, True, "Version 1 · Retired", "muted"),
        (1, 2, True, "Version 1 · Retired", "muted"),
        (1, 1, False, "Version 1 · Current", "success"),
        (1, None, False, "Version 1 · Current", "success"),
        (1, 2, False, "Version 1 · Superseded (latest is 2)", "warning"),
        (2, 1, False, "Version 2 · Current", "success"),
    ],
)
def test_question_version_badge_has_one_label_and_tone_per_state(
    pinned: int | None, latest: int | None, retired: bool, label: str, tone: str
) -> None:
    question = cast(
        FormQuestion,
        FormQuestionFactory.build(retired_at=timezone.now() if retired else None),
    )
    if pinned is not None:
        question.pinned_version = FormQuestionVersion(number=pinned)

    badge = question_version_badge(question, latest)

    assert (badge.label, badge.tone) == (label, tone)
