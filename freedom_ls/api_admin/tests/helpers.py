from __future__ import annotations

from datetime import datetime, timedelta

from django import forms


def offset_from(now: datetime, delta: timedelta | None) -> datetime | None:
    return None if delta is None else now + delta


def offered_actions(action_form: forms.Form | None) -> list[str]:
    # The admin passes no action form at all when a user has no action.
    if action_form is None:
        return []
    return [name for name, _label in action_form.fields["action"].choices]
