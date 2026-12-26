"""A date chosen as a month and a year, with no day."""

from collections.abc import Iterator
from datetime import date
from typing import cast

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.dates import MONTHS

#: How far back the year list reaches.
YEARS_OFFERED = 70


def _month_choices() -> Iterator[tuple[int | str, str]]:
    yield "", "Month"
    for number, name in MONTHS.items():
        yield number, str(name)


def _year_choices() -> Iterator[tuple[int | str, str]]:
    this_year = timezone.localdate().year
    yield "", "Year"
    for year in range(this_year, this_year - YEARS_OFFERED - 1, -1):
        yield year, str(year)


class MonthYearWidget(forms.MultiWidget):
    """The two selects side by side."""

    template_name = "public_profiles/widgets/month_year.html"
    # Not a fieldset, so Django connects the field's error to the selects.
    use_fieldset = False

    def decompress(self, value: date | None) -> list[int | None]:
        return [value.month, value.year] if value else [None, None]


class MonthYearField(forms.MultiValueField):
    """A month and a year, cleaned to the first day of that month."""

    def __init__(self, *, label: str, required: bool = True) -> None:
        fields = (
            forms.ChoiceField(choices=_month_choices),
            forms.ChoiceField(choices=_year_choices),
        )
        widget = MonthYearWidget([field.widget for field in fields])
        for select, part in zip(widget.widgets, ("month", "year"), strict=True):
            select.attrs["aria-label"] = f"{label} {part}"
        super().__init__(
            fields,
            widget=widget,
            label=label,
            required=required,
            # With all fields required, an optional field passes half a date on.
            require_all_fields=False,
        )

    def clean(self, value: list[str] | None) -> date | None:
        filled = [part for part in value or [] if part not in self.empty_values]
        if filled and len(filled) < len(self.fields):
            # Raised here because the parent's own error carries no code.
            raise ValidationError(
                "Choose both a month and a year.", code="date_incomplete"
            )
        return cast(date | None, super().clean(value))

    def compress(self, data_list: list[str]) -> date | None:
        if not data_list:
            return None
        month, year = data_list
        return date(int(year), int(month), 1)
