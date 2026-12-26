"""Switching a public profile on and off, and changing its link."""

from django.db import IntegrityError, transaction

from freedom_ls.public_profiles.models import (
    ProfileHandle,
    PublicProfile,
    PublicProfileConsent,
)


class HandleTakenError(Exception):
    """Another profile took the handle first."""


def consent_text(display_name: str) -> str:
    """The text a learner accepts, as plain paragraphs."""
    return "\n\n".join(
        [
            f"Anyone who has this link can see your {display_name} page, without "
            "signing in. This site may also list it in a directory.",
            "Your page shows your name, your profile picture and what you fill in "
            "here. It may also show courses you complete and certificates, and you "
            "will be able to hide each one.",
            "You can switch your page off at any time. Copies other people have "
            "made are not removed.",
            "By switching it on you confirm that you are 18 or older.",
        ]
    )


def _locked(profile: PublicProfile) -> PublicProfile:
    return PublicProfile.objects.select_for_update().get(pk=profile.pk)


def _make_current(profile: PublicProfile, handle: str) -> None:
    """Make `handle` the profile's current one, reusing the profile's own held
    row when there is one."""
    # The old current row is cleared first, so there is never a second one.
    profile.handles.filter(is_current=True).exclude(handle=handle).update(
        is_current=False
    )
    try:
        with transaction.atomic():
            held = profile.handles.filter(handle=handle).first()
            if held is None:
                ProfileHandle.objects.create(
                    profile=profile, handle=handle, is_current=True
                )
            else:
                held.is_current = True
                held.save(update_fields=["is_current"])
    except IntegrityError as error:
        raise HandleTakenError(handle) from error


def switch_on(profile: PublicProfile, handle: str, text: str) -> bool:
    """False, with nothing written, when the page is already on."""
    with transaction.atomic():
        locked = _locked(profile)
        if locked.is_on:
            return False
        _make_current(locked, handle)
        PublicProfileConsent.objects.create(profile=locked, text=text)
        locked.is_on = True
        locked.save(update_fields=["is_on", "updated_at"])
    return True


def change_handle(profile: PublicProfile, handle: str) -> bool:
    """False, with nothing written, when the page is off."""
    with transaction.atomic():
        locked = _locked(profile)
        if not locked.is_on:
            return False
        _make_current(locked, handle)
    return True


def switch_off(profile: PublicProfile) -> None:
    with transaction.atomic():
        locked = _locked(profile)
        locked.is_on = False
        locked.save(update_fields=["is_on", "updated_at"])
