"""The times of a quiz sitting, as the educator's review and the learner's result
page show them."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

import lxml.html
import pytest

from django.template.loader import render_to_string
from django.test import Client
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.educator_interface.tests.helpers import (
    _element_text,
    _review_response,
    _rows_of_response,
    _sitting,
)
from freedom_ls.form_engine.models import CompletionReason, DisturbanceKind
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.organisations.factories import OrganisationFactory

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("mock_site_context")]


def test_a_disturbed_sitting_shows_why_and_when_as_the_learners_result_does(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(
        LearnerFactory(organisation=organisation),
        form_progress__completion_reason=CompletionReason.DISTURBED_FAIL,
        form_progress__disturbance_kind=DisturbanceKind.AUTO_EXIT,
        form_progress__disturbed_at=datetime(2026, 3, 1, 22, 30, tzinfo=UTC),
    )

    with timezone.override("Africa/Johannesburg"):
        response = _review_response(organisation, logged_in_client, sitting)
        note = lxml.html.fromstring(
            render_to_string(
                "learner_interface/partials/disturbance_note.html",
                {"form_progress": sitting},
            )
        )

    rows = _rows_of_response(response)
    assert rows["completion_reason"] == CompletionReason.DISTURBED_FAIL.label
    assert rows["triggered_by"] == DisturbanceKind.AUTO_EXIT.label
    assert rows["disturbed_at"]
    review = lxml.html.fromstring(response.content.decode())
    (note_time,) = note.cssselect("time")
    # The sitting's start and completion times are in the panel too.
    (review_time,) = [
        element
        for element in review.cssselect("section[data-panel='summary'] time")
        if element.get("datetime") == note_time.get("datetime")
    ]
    assert review_time.get("x-data") == "localTime"
    assert note_time.get("x-data") == "localTime"
    assert _element_text(review_time) == _element_text(note_time)
