"""Tests for the progress and at-risk flag badges."""

from __future__ import annotations

import pytest

from django.template.loader import render_to_string

from freedom_ls.educator_interface.panels.common.report import (
    PROGRESS_STATUS_TONES,
    flag_badge,
    flags_beside_status,
    progress_status_badge,
)
from freedom_ls.reports.at_risk import NoRecordedActivityRule
from freedom_ls.reports.report_data import AtRiskFlag
from freedom_ls.reports.statuses import ProgressStatus


@pytest.mark.django_db
class TestProgressBadges:
    def test_the_three_statuses_map_to_muted_info_and_success(self) -> None:
        assert [PROGRESS_STATUS_TONES[status] for status in ProgressStatus] == [
            "muted",
            "info",
            "success",
        ]

    def test_a_completion_percentage_becomes_its_status_badge(self) -> None:
        badge = progress_status_badge(50, has_any_progress=True)

        assert (badge.tone, badge.label) == ("info", "In progress")

    def test_a_flag_badge_is_toned_by_the_flags_severity(self) -> None:
        flag = AtRiskFlag(
            rule_id="inactive",
            label="No activity recently",
            reason="No activity recorded in over 7 days.",
            severity="warning",
        )

        badge = flag_badge(flag)

        assert (badge.tone, badge.label) == ("warning", "No activity recently")


def _badges_html(
    flag: AtRiskFlag,
    completion_percentage: int = 50,
    has_any_progress: bool = True,
) -> str:
    return render_to_string(
        "educator_interface/partials/learner_badges.html",
        {
            "completion_percentage": completion_percentage,
            "has_any_progress": has_any_progress,
            "flags": [flag],
        },
    )


@pytest.mark.django_db
class TestLearnerBadgesReason:
    def test_a_reason_that_only_restates_the_label_is_left_out(self) -> None:
        flag = AtRiskFlag(
            rule_id="no_activity",
            label="No recorded activity",
            reason="Has not started any course item.",
            severity="error",
            reason_adds_information=False,
        )

        html = _badges_html(flag)

        assert "No recorded activity" in html
        assert "Has not started any course item." not in html

    def test_not_started_stands_alone_without_the_no_recorded_activity_badge(
        self,
    ) -> None:
        flag = AtRiskFlag(
            rule_id=NoRecordedActivityRule.id,
            label="No recorded activity",
            reason="Has not started any course item.",
            severity="error",
            reason_adds_information=False,
        )

        html = _badges_html(flag, completion_percentage=0, has_any_progress=False)

        assert "Not started" in html
        assert "No recorded activity" not in html

    def test_a_not_started_learner_keeps_every_other_flag(self) -> None:
        flag = AtRiskFlag(
            rule_id="inactive",
            label="No activity recently",
            reason="No activity recorded in over 7 days.",
            severity="warning",
        )

        assert flags_beside_status(0, False, [flag]) == [flag]

    def test_a_reason_that_adds_information_prints_beside_the_label(self) -> None:
        flag = AtRiskFlag(
            rule_id="inactive",
            label="No activity recently",
            reason="No activity recorded in over 7 days.",
            severity="warning",
            reason_adds_information=True,
        )

        html = _badges_html(flag)

        assert "No activity recently" in html
        assert "No activity recorded in over 7 days." in html


class TestStatusFromRecordedActivity:
    def test_zero_percent_with_activity_reads_in_progress(self) -> None:
        badge = progress_status_badge(0, has_any_progress=True)

        assert (badge.tone, badge.label) == ("info", "In progress")

    def test_zero_percent_without_activity_reads_not_started(self) -> None:
        badge = progress_status_badge(0, has_any_progress=False)

        assert (badge.tone, badge.label) == ("muted", "Not started")

    def test_a_learner_with_activity_at_zero_percent_keeps_every_flag(self) -> None:
        flag = AtRiskFlag(
            rule_id=NoRecordedActivityRule.id,
            label="No recorded activity",
            reason="Has not started any course item.",
            severity="error",
            reason_adds_information=False,
        )

        assert flags_beside_status(0, True, [flag]) == [flag]

    def test_a_learner_without_activity_drops_the_no_activity_flag(self) -> None:
        flag = AtRiskFlag(
            rule_id=NoRecordedActivityRule.id,
            label="No recorded activity",
            reason="Has not started any course item.",
            severity="error",
            reason_adds_information=False,
        )

        assert flags_beside_status(0, False, [flag]) == []
