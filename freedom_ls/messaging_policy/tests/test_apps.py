"""What the messaging policy app registers when it starts."""

from __future__ import annotations

from freedom_ls.comms.messaging_loader import get_messaging_policy
from freedom_ls.messaging_policy.policy import LayeredMessagingPolicy


def test_the_layered_policy_applies_when_no_setting_names_one() -> None:
    assert type(get_messaging_policy()) is LayeredMessagingPolicy
