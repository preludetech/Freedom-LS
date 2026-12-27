"""What the messaging policy app registers when it starts."""

from __future__ import annotations

import pytest

from django.core.exceptions import ImproperlyConfigured
from django.test import modify_settings, override_settings

from freedom_ls.comms.messaging_loader import get_messaging_policy
from freedom_ls.messaging_policy.policy import LayeredMessagingPolicy


def test_the_layered_policy_applies_when_no_setting_names_one() -> None:
    assert type(get_messaging_policy()) is LayeredMessagingPolicy


@override_settings(MESSAGING_POLICY=None)
def test_the_cached_policy_is_dropped_when_the_app_is_removed() -> None:
    get_messaging_policy()

    with (
        modify_settings(INSTALLED_APPS={"remove": "freedom_ls.messaging_policy"}),
        pytest.raises(ImproperlyConfigured),
    ):
        get_messaging_policy()

    assert type(get_messaging_policy()) is LayeredMessagingPolicy
