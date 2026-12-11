from __future__ import annotations

from typing import Any, cast

from unfold.widgets import UnfoldAdminCheckboxSelectMultipleWidget

from django import forms
from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.http import QueryDict
from django.utils.datastructures import MultiValueDict

from freedom_ls.learner_management.capabilities import roles_granting
from freedom_ls.learner_management.queries import VIEW_LEARNER
from freedom_ls.messaging_policy.editing import stored_flags
from freedom_ls.messaging_policy.inherited import (
    InheritedValue,
    MessagingConfigOwner,
    inherited_values,
)
from freedom_ls.messaging_policy.models import (
    FLAG_LABELS,
    FLAG_NAMES,
    MessagingFlag,
    SiteMessagingConfig,
)
from freedom_ls.role_based_permissions.loader import get_role_config
from freedom_ls.site_aware_models.forms import ConstraintValidationFormMixin

USE_SETTINGS_DEFAULT = "__settings_default__"


def offered_role_choices(site: Site) -> list[tuple[str, str]]:
    """The settings-default option first, then every role on this site that grants
    VIEW_LEARNER, labelled by its display name."""
    role_config = get_role_config(site.name)
    return [
        (USE_SETTINGS_DEFAULT, "Use the settings default"),
        *(
            (key, role_config[key].display_name)
            for key in sorted(roles_granting(VIEW_LEARNER, site))
        ),
    ]


class OfferedEducatorRolesField(forms.MultipleChoiceField):
    """Checkboxes stored as a JSON list, with "use the settings default" (stored
    as None) kept distinct from an empty selection (stored as [])."""

    widget = UnfoldAdminCheckboxSelectMultipleWidget

    def clean(self, value: object) -> list[str] | None:
        chosen: list[str] = super().clean(value)
        if USE_SETTINGS_DEFAULT not in chosen:
            return chosen
        if len(chosen) > 1:
            raise ValidationError(
                "Choose either the settings default or specific roles, not both."
            )
        return None


class SiteMessagingConfigForm(ConstraintValidationFormMixin):
    """Admin form for SiteMessagingConfig.

    ``site`` is un-excluded from validation so unique_messaging_config_per_site
    is checked while cleaning rather than failing at the database. It is still
    never rendered.
    """

    # The admin binds this per request; a class-level choice list would be shared
    # between sites.
    site: Site | None = None
    offered_educator_roles = OfferedEducatorRolesField(required=False, choices=())

    class Meta:
        model = SiteMessagingConfig
        fields = [*FLAG_NAMES, "offered_educator_roles"]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        site = self.site or (self.instance.site if self.instance.site_id else None)
        # self.fields is this form's own copy; base_fields is shared process-wide.
        roles_field = cast(
            OfferedEducatorRolesField, self.fields["offered_educator_roles"]
        )
        roles_field.choices = offered_role_choices(site) if site else []
        if self.instance.offered_educator_roles is None:
            self.initial["offered_educator_roles"] = [USE_SETTINGS_DEFAULT]


CHOICE_LABELS = {
    MessagingFlag.INHERIT: "Use default",
    MessagingFlag.OPEN: "Open",
    MessagingFlag.CLOSED: "Closed",
}
SOURCE_PHRASES = {"site": "the site settings", "settings": "the platform default"}


def _source_phrase(value: InheritedValue) -> str:
    if value.source in SOURCE_PHRASES:
        return SOURCE_PHRASES[value.source]
    return f"{value.source} {value.source_name}"


def _agree(values: list[InheritedValue]) -> bool:
    return len({value.value for value in values}) == 1


def _value_phrase(value: InheritedValue) -> str:
    return f"{CHOICE_LABELS[MessagingFlag(value.value)]}, from {_source_phrase(value)}"


def describe_default(values: list[InheritedValue]) -> str:
    """The label of the Use default choice, as plain text. One value, or several
    contexts that agree, reads "Use default: Open, from organisation Acme", naming
    the source only when every context shares it. Contexts that disagree leave the
    bare "Use default:" and are listed by `default_lines`. Record names stay plain
    text so the template's autoescaping is the only place they are escaped."""
    prefix = f"{CHOICE_LABELS[MessagingFlag.INHERIT]}:"
    if not _agree(values):
        return prefix
    sources = {(value.source, value.source_name) for value in values}
    if len(sources) == 1:
        return f"{prefix} {_value_phrase(values[0])}"
    return f"{prefix} {CHOICE_LABELS[MessagingFlag(values[0].value)]}"


def default_lines(values: list[InheritedValue]) -> list[str]:
    """One plain-text line per context when the contexts disagree, such as
    "Cohort A: Open, from cohort Cohort A"; empty when `describe_default` says it all."""
    if _agree(values):
        return []
    return [f"{value.context}: {_value_phrase(value)}" for value in values]


class MessagingSettingsForm(forms.Form):
    """One radio group per flag for one owner: use the default, open or closed."""

    def __init__(
        self,
        owner: MessagingConfigOwner,
        flags: tuple[str, ...],
        data: QueryDict | None = None,
        files: MultiValueDict[str, UploadedFile] | None = None,
    ) -> None:
        super().__init__(data, files)
        stored = stored_flags(owner, flags)
        #: The per-context lines under each flag's Use default choice, for flags
        #: whose contexts disagree.
        self.default_lines: dict[str, list[str]] = {}
        for flag in flags:
            inherited = inherited_values(owner, flag)
            self.default_lines[flag] = default_lines(inherited)
            self.fields[flag] = forms.ChoiceField(
                label=FLAG_LABELS[flag],
                widget=forms.RadioSelect,
                choices=[
                    (
                        MessagingFlag.INHERIT.value,
                        describe_default(inherited),
                    ),
                    (MessagingFlag.OPEN.value, CHOICE_LABELS[MessagingFlag.OPEN]),
                    (MessagingFlag.CLOSED.value, CHOICE_LABELS[MessagingFlag.CLOSED]),
                ],
                initial=stored[flag],
            )
