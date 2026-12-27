from __future__ import annotations

from django.test import override_settings

from freedom_ls.deadlines.loader import get_deadline_policy
from freedom_ls.deadlines.policy import DeadlinePolicy, LayeredDeadlinePolicy


class CustomPolicy(DeadlinePolicy):
    pass


def test_the_default_policy_is_one_shared_layered_policy() -> None:
    policy = get_deadline_policy()

    assert type(policy) is LayeredDeadlinePolicy
    assert get_deadline_policy() is policy


def test_an_overridden_setting_changes_the_returned_policy() -> None:
    before = get_deadline_policy()

    with override_settings(DEADLINE_POLICY=f"{__name__}.CustomPolicy"):
        inside = get_deadline_policy()
    after = get_deadline_policy()

    assert type(inside) is CustomPolicy
    assert type(after) is type(before)
