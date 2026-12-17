"""Form for the course pause resume page."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from unfold.widgets import UnfoldAdminTextareaWidget, UnfoldAdminTextInputWidget

from django import forms
from django.core.exceptions import ValidationError

from freedom_ls.audit_log.models import REASON_LENGTH
from freedom_ls.deadlines.models import (
    MAX_EXTENSION_DAYS,
    ExtensionTarget,
    validate_reminder_days,
)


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


DAYS_OR_DATE_MESSAGE = "Give either days or a date, not both."
COURSE_DATE_MESSAGE = "Whole course takes days, not a date."


def days_field() -> forms.IntegerField:
    return forms.IntegerField(
        required=False,
        min_value=1,
        max_value=MAX_EXTENSION_DAYS,
        label="Days to add",
        error_messages={
            "invalid": f"Give between 1 and {MAX_EXTENSION_DAYS} days.",
            "min_value": f"Give between 1 and {MAX_EXTENSION_DAYS} days.",
            "max_value": f"Give between 1 and {MAX_EXTENSION_DAYS} days.",
        },
    )


def extend_target_fields(
    target_choices: Sequence[tuple[str, str]],
) -> dict[str, forms.Field]:
    """The fields an extension adds to the days: what to move and the optional date to
    move it to, in the order the dialog shows them."""
    return {
        "target": forms.ChoiceField(
            choices=target_choices,
            label="Extend",
            initial=ExtensionTarget.COURSE.value,
        ),
        "days": days_field(),
        "requested_date": forms.DateField(
            required=False,
            label="Or extend to this date",
            help_text="The deadline keeps its time of day. Not available for the whole course.",
            widget=forms.DateInput(attrs={"type": "date"}),
        ),
    }


def check_extension_choice(cleaned_data: dict[str, object]) -> None:
    """Raises when the days and the date are not exactly one of the two, or when the
    whole course is given a date."""
    days = cleaned_data.get("days")
    requested_date = cleaned_data.get("requested_date")
    if (days is None) == (requested_date is None):
        raise ValidationError(DAYS_OR_DATE_MESSAGE)
    if cleaned_data.get("target") == ExtensionTarget.COURSE and requested_date:
        raise ValidationError({"requested_date": COURSE_DATE_MESSAGE})


class ExtensionFieldsForm(forms.Form):
    """The days and reason an extension carries, shared by every form that extends."""

    days = days_field()
    reason = forms.CharField(
        required=False, max_length=REASON_LENGTH, widget=forms.Textarea
    )


class ExtendDeadlineForm(ExtensionFieldsForm):
    """Extends one deadline of a record: the target, then days or a date."""

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        *,
        target_choices: Sequence[tuple[str, str]],
    ) -> None:
        super().__init__(data)
        self.fields.update(extend_target_fields(target_choices))
        self.order_fields(["target", "days", "requested_date", "reason"])

    def clean(self) -> dict[str, object]:
        cleaned_data = super().clean() or {}
        if not self.errors:
            check_extension_choice(cleaned_data)
        return cleaned_data
