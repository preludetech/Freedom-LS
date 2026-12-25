from __future__ import annotations

from datetime import timedelta

import pytest

from django.test import override_settings

from freedom_ls.deadlines.checks import check_policy_defaults, check_policy_imports
from freedom_ls.deadlines.config import config


def _defaults(**changes: object) -> dict[str, object]:
    return {**config.DEADLINE_POLICY_DEFAULTS, **changes}


def _without(key: str) -> dict[str, object]:
    defaults = _defaults()
    del defaults[key]
    return defaults


def test_the_default_defaults_produce_no_error() -> None:
    assert check_policy_defaults(None) == []


@pytest.mark.parametrize(
    "defaults",
    [
        pytest.param(_without("close_items"), id="missing-key"),
        pytest.param(_defaults(extra=True), id="extra-key"),
        pytest.param(_defaults(close_items="on"), id="switch-not-a-bool"),
        pytest.param(
            _defaults(grace_window=timedelta(seconds=-1)), id="grace-negative"
        ),
        pytest.param(_defaults(grace_window=3), id="grace-not-a-timedelta"),
        pytest.param(
            _defaults(after_access_ended="inherit"), id="after-access-ended-inherit"
        ),
        pytest.param(_defaults(max_pauses=-1), id="limit-negative"),
        pytest.param(_defaults(max_pause_days=1.5), id="limit-not-a-whole-number"),
        pytest.param(_defaults(max_pauses=True), id="limit-a-bool"),
        pytest.param(_defaults(reminder_days_before=[7, 7]), id="reminders-repeated"),
        pytest.param(_defaults(reminder_days_before=[0]), id="reminders-below-one"),
        pytest.param(
            _defaults(reminder_days_before=[5, 4, 3, 2, 1]), id="reminders-too-many"
        ),
        pytest.param(_defaults(reminder_days_before=(7, 1)), id="reminders-not-a-list"),
        pytest.param(
            _defaults(reminder_days_before=[[7], 1]), id="reminders-unhashable"
        ),
    ],
)
def test_invalid_defaults_produce_an_error(defaults) -> None:
    with override_settings(DEADLINE_POLICY_DEFAULTS=defaults):
        errors = check_policy_defaults(None)

    assert {error.id for error in errors} == {"freedom_ls_deadlines.E001"}


def test_an_empty_list_of_reminder_days_produces_no_error() -> None:
    with override_settings(DEADLINE_POLICY_DEFAULTS=_defaults(reminder_days_before=[])):
        assert check_policy_defaults(None) == []


def test_zero_is_a_valid_default_limit() -> None:
    with override_settings(
        DEADLINE_POLICY_DEFAULTS=_defaults(max_pauses=0, max_pause_days=0)
    ):
        assert check_policy_defaults(None) == []


def test_each_failing_condition_gets_its_own_error() -> None:
    defaults = _defaults(close_items=None, after_access_ended="inherit")

    with override_settings(DEADLINE_POLICY_DEFAULTS=defaults):
        errors = check_policy_defaults(None)

    assert len(errors) == 2


def test_the_default_policy_produces_no_import_error() -> None:
    assert check_policy_imports(None) == []


@pytest.mark.parametrize(
    "dotted",
    [
        "nowhere.Missing",
        "freedom_ls.deadlines.config.DeadlinesConfig",
        "freedom_ls.not_installed.policy.Policy",
    ],
)
def test_a_policy_path_that_is_not_a_policy_class_produces_an_error(dotted) -> None:
    with override_settings(DEADLINE_POLICY=dotted):
        errors = check_policy_imports(None)

    assert [error.id for error in errors] == ["freedom_ls_deadlines.E002"]
