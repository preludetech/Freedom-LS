"""Signal receivers for the learner interface."""

from __future__ import annotations

from django.contrib.auth.signals import user_logged_out
from django.dispatch import receiver
from django.http import HttpRequest
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.learner_interface.disturbance import (
    disturb_open_sittings_on_logout,
)
from freedom_ls.learner_interface.presence import CLEARED_SNAPSHOT
from freedom_ls.learner_progress.models import LastInteraction


@receiver(user_logged_out)
def stop_presence_clock_on_logout(
    sender: type[User], request: HttpRequest | None, user: User | None, **kwargs: object
) -> None:
    """Signing out leaves the page, as navigating away does: the clock stops,
    so the next sign-in does not find a lapsed rule waiting."""
    if user is None:
        return
    # The base manager, as in last_interaction_for.
    LastInteraction._base_manager.filter(
        user=user, timeout_seconds__isnull=False
    ).update(**CLEARED_SNAPSHOT)


@receiver(user_logged_out)
def disturb_on_logout(
    sender: type[User], request: HttpRequest | None, user: User | None, **kwargs: object
) -> None:
    """Signing out leaves every quiz sitting the learner had open: those under a
    disturbance rule end now."""
    if user is None:
        return
    disturb_open_sittings_on_logout(user, timezone.now())
