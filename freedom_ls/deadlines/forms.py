"""Form for the course pause resume page."""

from __future__ import annotations

from unfold.widgets import UnfoldAdminTextareaWidget, UnfoldAdminTextInputWidget

from django import forms
from django.core.exceptions import ValidationError

from freedom_ls.audit_log.models import REASON_LENGTH
from freedom_ls.deadlines.models import validate_reminder_days


class ResumeCourseForm(forms.Form):
    reason = forms.CharField(max_length=REASON_LENGTH, widget=UnfoldAdminTextareaWidget)


class ReminderDaysField(forms.Field):
    """Reads blank as inherit (None), "none" as no early reminders ([]), and "7, 1" as
    that list. The stock array field saves blank as [], which would stop every untouched
    layer inheriting."""

    widget = UnfoldAdminTextInputWidget

    def prepare_value(self, value: object) -> str:
        if value is None:
            return ""
        if isinstance(value, (list, tuple)):
            return ", ".join(str(day) for day in value) if value else "none"
        return str(value)

    def to_python(self, value: str | None) -> list[int] | None:
        text = (value or "").strip()
        if not text:
            return None
        if text.lower() == "none":
            return []
        try:
            return [int(part) for part in text.split(",")]
        except ValueError:
            raise ValidationError(
                'Enter whole numbers separated by commas, such as "7, 1", or "none".'
            ) from None

    def validate(self, value: list[int] | None) -> None:
        super().validate(value)
        if value is not None:
            validate_reminder_days(value)
