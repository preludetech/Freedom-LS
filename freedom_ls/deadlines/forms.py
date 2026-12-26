"""Form for the course pause resume page."""

from __future__ import annotations

from collections.abc import Container, Mapping, Sequence

from unfold.widgets import UnfoldAdminTextareaWidget, UnfoldAdminTextInputWidget

from django import forms
from django.core.exceptions import ValidationError

from freedom_ls.audit_log.models import REASON_LENGTH
from freedom_ls.deadlines.models import (
    FIXED_DATE_TOO_LATE_MESSAGE,
    MAX_DUE_DAYS_AFTER_REGISTRATION,
    MAX_EXTENSION_DAYS,
    DeadlineKind,
    ExtensionTarget,
    latest_fixed_due_date,
    validate_reminder_days,
)
from freedom_ls.deadlines.resolver import DeadlineValue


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


EXTENSION_DAYS_MESSAGE = f"Give between 1 and {MAX_EXTENSION_DAYS} days."
FIXED_DATE_MESSAGE = "Give a date."
EXTEND_BY_DAYS = "days"
EXTEND_BY_DATE = "date"


def days_field() -> forms.IntegerField:
    return forms.IntegerField(
        required=False,
        min_value=1,
        max_value=MAX_EXTENSION_DAYS,
        label="Days to add",
        error_messages=dict.fromkeys(
            ("required", "invalid", "min_value", "max_value"), EXTENSION_DAYS_MESSAGE
        ),
    )


def without_inputs(data: Mapping[str, str], names: Container[str]) -> dict[str, str]:
    """The posted data less the named inputs."""
    return {key: value for key, value in data.items() if key not in names}


def extend_target_fields(
    target_choices: Sequence[tuple[str, str]],
) -> dict[str, forms.Field]:
    """The fields an extension adds to the days: what to move, which way to say how far
    and the date to move it to, in the order the dialog shows them."""
    return {
        "target": forms.ChoiceField(
            choices=target_choices,
            label="Extend",
            initial=ExtensionTarget.COURSE.value,
        ),
        "extend_by": forms.ChoiceField(
            required=False,
            label="Extend by",
            choices=[
                (EXTEND_BY_DAYS, "Number of days"),
                (EXTEND_BY_DATE, "New date"),
            ],
            initial=EXTEND_BY_DAYS,
            widget=forms.RadioSelect,
        ),
        "days": days_field(),
        "requested_date": forms.DateField(
            required=False,
            label="Extend to this date",
            help_text="The deadline keeps its time of day.",
            error_messages={"required": FIXED_DATE_MESSAGE},
            widget=forms.DateInput(attrs={"type": "date"}),
        ),
    }


def use_one_way_to_extend(form: forms.Form) -> None:
    """Keeps the input the posted choice uses, makes it required and drops the other.
    A whole-course extension takes days only."""
    if not form.is_bound:
        return
    whole_course = form.data.get("target") == ExtensionTarget.COURSE
    extend_by = (
        EXTEND_BY_DAYS if whole_course else form.data.get("extend_by") or EXTEND_BY_DAYS
    )
    used, unused = (
        ("requested_date", "days")
        if extend_by == EXTEND_BY_DATE
        else ("days", "requested_date")
    )
    # The dialog hides the unused input, but the browser still posts it.
    form.data = {**without_inputs(form.data, {unused}), "extend_by": extend_by}
    form.fields[used].required = True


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
        self.order_fields(["target", "extend_by", "days", "requested_date", "reason"])
        use_one_way_to_extend(self)


USE_DEFAULT = "default"
RELATIVE_DAYS_MESSAGE = "Give a number of days."
DAYS_RANGE_MESSAGE = f"Give between 0 and {MAX_DUE_DAYS_AFTER_REGISTRATION} days."
#: The inputs each choice reads. A choice not listed reads none.
INPUTS_BY_CHOICE = {
    DeadlineKind.FIXED.value: ("due_date", "due_time"),
    DeadlineKind.RELATIVE.value: ("due_days_after_registration", "due_time"),
}


class DeadlineValueForm(forms.Form):
    """One deadline's inheritance control: inherit the value beneath, or set a fixed date,
    a number of days after registration, or no deadline. `cleaned_data["value"]` is the
    `DeadlineValue` chosen, or None for "Inherit". The time-limit row takes no time of
    day, so its form has no `due_time`."""

    use_required_attribute = False
    # The panel framework marks a field that can stay blank "(optional)". The choice
    # made decides whether a date or a number of days is needed, and the time's label
    # says what leaving it blank does.
    no_optional_marker = ("due_date", "due_days_after_registration", "due_time")

    choice = forms.ChoiceField(
        label="Current setting",
        choices=[
            (USE_DEFAULT, "Inherit"),
            (DeadlineKind.FIXED.value, "Fixed date"),
            (DeadlineKind.RELATIVE.value, "Days after registration"),
            (DeadlineKind.NONE.value, "No deadline"),
        ],
        initial=USE_DEFAULT,
        widget=forms.RadioSelect,
    )
    due_date = forms.DateField(
        required=False, label="Date", widget=forms.DateInput(attrs={"type": "date"})
    )
    due_days_after_registration = forms.IntegerField(
        required=False,
        min_value=0,
        max_value=MAX_DUE_DAYS_AFTER_REGISTRATION,
        label="Days after registration",
        error_messages={
            "invalid": DAYS_RANGE_MESSAGE,
            "min_value": DAYS_RANGE_MESSAGE,
            "max_value": DAYS_RANGE_MESSAGE,
        },
    )
    due_time = forms.TimeField(
        required=False, widget=forms.TimeInput(attrs={"type": "time"})
    )

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        *,
        is_time_limit: bool,
        zone_name: str,
        prefix: str | None = None,
        initial: dict[str, object] | None = None,
    ) -> None:
        super().__init__(data, prefix=prefix, initial=initial)
        if data is not None:
            # The dialog hides the inputs the choice does not use, but the browser still
            # posts them. An error on one would have nowhere to show.
            applicable = INPUTS_BY_CHOICE.get(
                data.get(self.add_prefix("choice"), ""), ()
            )
            unused = {
                self.add_prefix(name)
                for name in ("due_date", "due_time", "due_days_after_registration")
                if name not in applicable
            }
            self.data = without_inputs(data, unused)
        self.zone_name = zone_name
        if is_time_limit:
            del self.fields["due_time"]
        else:
            self.fields[
                "due_time"
            ].label = f"Time (defaults to end of day, 23:59 {zone_name})"

    def clean(self) -> dict[str, object]:
        cleaned_data = super().clean() or {}
        if self.errors:
            return cleaned_data
        choice = cleaned_data["choice"]
        value: DeadlineValue | None = None
        if choice == DeadlineKind.FIXED:
            if cleaned_data.get("due_date") is None:
                self.add_error("due_date", FIXED_DATE_MESSAGE)
            elif cleaned_data["due_date"] > latest_fixed_due_date():
                self.add_error("due_date", FIXED_DATE_TOO_LATE_MESSAGE)
            else:
                value = DeadlineValue(
                    DeadlineKind.FIXED,
                    due_date=cleaned_data["due_date"],
                    due_time=cleaned_data.get("due_time"),
                )
        elif choice == DeadlineKind.RELATIVE:
            days = cleaned_data.get("due_days_after_registration")
            if days is None:
                self.add_error("due_days_after_registration", RELATIVE_DAYS_MESSAGE)
            else:
                value = DeadlineValue(
                    DeadlineKind.RELATIVE,
                    due_time=cleaned_data.get("due_time"),
                    due_days_after_registration=days,
                )
        elif choice == DeadlineKind.NONE:
            value = DeadlineValue(DeadlineKind.NONE)
        cleaned_data["value"] = value
        return cleaned_data
