"""The messaging policy loader."""

from __future__ import annotations

import pytest

from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings

from freedom_ls.comms.messaging_loader import (
    get_messaging_policy,
    messaging_policy_path,
    register_messaging_policy,
    use_messaging_policy,
)
from freedom_ls.comms.messaging_policy import MessagingPolicy


class CustomPolicy(MessagingPolicy):
    pass


class RegisteredPolicy(MessagingPolicy):
    pass


def test_the_registered_policy_applies_without_the_setting() -> None:
    with use_messaging_policy(f"{__name__}.RegisteredPolicy"):
        policy = get_messaging_policy()

    assert type(policy) is RegisteredPolicy


def test_the_setting_wins_over_the_registered_policy() -> None:
    with (
        use_messaging_policy(f"{__name__}.RegisteredPolicy"),
        override_settings(MESSAGING_POLICY=f"{__name__}.CustomPolicy"),
    ):
        policy = get_messaging_policy()

    assert type(policy) is CustomPolicy


@override_settings(MESSAGING_POLICY=None)
def test_an_overridden_setting_changes_the_returned_policy() -> None:
    with use_messaging_policy(f"{__name__}.RegisteredPolicy"):
        get_messaging_policy()
        with override_settings(MESSAGING_POLICY=f"{__name__}.CustomPolicy"):
            inside = get_messaging_policy()
        after = get_messaging_policy()

    assert (type(inside), type(after)) == (CustomPolicy, RegisteredPolicy)


def test_registering_again_replaces_the_policy() -> None:
    with use_messaging_policy(f"{__name__}.CustomPolicy"):
        register_messaging_policy(f"{__name__}.RegisteredPolicy")

        assert messaging_policy_path() == f"{__name__}.RegisteredPolicy"


def test_a_registered_policy_in_an_uninstalled_fls_app_is_left_out() -> None:
    with use_messaging_policy("freedom_ls.not_installed.policy.Policy"):
        assert messaging_policy_path() is None


def test_loading_with_no_policy_at_all_is_a_configuration_error() -> None:
    with use_messaging_policy(None), pytest.raises(ImproperlyConfigured):
        get_messaging_policy()


def test_swapping_the_registered_policy_drops_the_cached_instance() -> None:
    with use_messaging_policy(f"{__name__}.RegisteredPolicy"):
        first = get_messaging_policy()
        with use_messaging_policy(f"{__name__}.CustomPolicy"):
            inner = get_messaging_policy()
        after = get_messaging_policy()

    assert (type(first), type(inner), type(after)) == (
        RegisteredPolicy,
        CustomPolicy,
        RegisteredPolicy,
    )


def test_two_calls_return_the_same_instance() -> None:
    with use_messaging_policy(f"{__name__}.RegisteredPolicy"):
        assert get_messaging_policy() is get_messaging_policy()
