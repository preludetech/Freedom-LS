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
from freedom_ls.messaging_policy.editing import (
    KEEP_ROLES,
    KeepRoles,
    role_names,
    stored_flags,
    stored_offered_roles,
)
from freedom_ls.messaging_policy.inherited import (
    InheritedValue,
    MessagingConfigOwner,
    inherited_values,
)
from freedom_ls.messaging_policy.models import (
    FLAG_LABELS,
    FLAG_NAMES,
    OFFERED_ROLES_LABEL,
    MessagingFlag,
    SiteMessagingConfig,
    organisation_controllable_roles,
)
from freedom_ls.messaging_policy.policy import offered_roles_for
from freedom_ls.organisations.models import Organisation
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
SOURCE_PHRASES = {"site": "site", "settings": "platform default"}


def _source_phrase(value: InheritedValue) -> str:
    if value.source in SOURCE_PHRASES:
        return SOURCE_PHRASES[value.source]
    if value.source_name == value.context:
        # The line already opens with this record's name.
        return value.source
    return f"{value.source} {value.source_name}"


def _agree(values: list[InheritedValue]) -> bool:
    return len({value.value for value in values}) == 1


def _value_phrase(value: InheritedValue) -> str:
    return f"{CHOICE_LABELS[MessagingFlag(value.value)]} ({_source_phrase(value)})"


def describe_default(values: list[InheritedValue]) -> str:
    """What "Use default" means for a flag, as plain text after "Default:".
    One value, or several contexts that agree, reads "Open (organisation
    Acme)", naming the source only when every context shares it. Contexts
    that disagree give an empty string and are listed by `default_lines`.
    Record names stay plain text so the template's autoescaping is the only
    place they are escaped."""
    if not _agree(values):
        return ""
    sources = {(value.source, value.source_name) for value in values}
    if len(sources) == 1:
        return _value_phrase(values[0])
    return CHOICE_LABELS[MessagingFlag(values[0].value)]


def default_lines(values: list[InheritedValue]) -> list[str]:
    """One plain-text line per context when the contexts disagree, such as
    "Cohort A: Open (cohort Cohort A)"; empty when `describe_default` says it all."""
    if _agree(values):
        return []
    return [f"{value.context}: {_value_phrase(value)}" for value in values]


class MessagingSettingsForm(forms.Form):
    """One select per flag for one owner: use the default, open or closed.
    `defaults` and `default_lines` say what the default is for each flag."""

    def __init__(
        self,
        owner: MessagingConfigOwner,
        flags: tuple[str, ...],
        data: QueryDict | None = None,
        files: MultiValueDict[str, UploadedFile] | None = None,
    ) -> None:
        super().__init__(data, files)
        stored = stored_flags(owner, flags)
        self.defaults: dict[str, str] = {}
        self.default_lines: dict[str, list[str]] = {}
        for flag in flags:
            inherited = inherited_values(owner, flag)
            self.defaults[flag] = describe_default(inherited)
            self.default_lines[flag] = default_lines(inherited)
            self.fields[flag] = forms.ChoiceField(
                label=FLAG_LABELS[flag],
                choices=[
                    (choice.value, CHOICE_LABELS[choice]) for choice in MessagingFlag
                ],
                initial=stored[flag],
            )


ROLES_MODE_DEFAULT = "default"
ROLES_MODE_CHOOSE = "choose"


def default_offered_roles(organisation: Organisation) -> str:
    """What "Use default" offers an organisation's learners, among the roles
    the organisation could choose, as "Cohort admin (site)"."""
    site_config = SiteMessagingConfig.objects.filter(
        site_id=organisation.site_id
    ).first()
    site = organisation.site
    offered = offered_roles_for(site, site_config) & organisation_controllable_roles(
        site
    )
    source = (
        "site"
        if site_config is not None and site_config.offered_educator_roles is not None
        else "settings"
    )
    return f"{role_names(site.name, sorted(offered))} ({SOURCE_PHRASES[source]})"


class OrganisationMessagingSettingsForm(MessagingSettingsForm):
    """The organisation's flags, and which of the roles it controls its
    learners may message: the default, or the roles it ticks."""

    def __init__(
        self,
        owner: MessagingConfigOwner,
        flags: tuple[str, ...],
        data: QueryDict | None = None,
        files: MultiValueDict[str, UploadedFile] | None = None,
    ) -> None:
        super().__init__(owner, flags, data, files)
        organisation = cast(Organisation, owner)
        site = organisation.site
        role_config = get_role_config(site.name)
        stored = stored_offered_roles(organisation)
        self.roles_default = default_offered_roles(organisation)
        self.fields["offered_educator_roles_mode"] = forms.ChoiceField(
            label=OFFERED_ROLES_LABEL,
            widget=forms.RadioSelect,
            choices=[
                (ROLES_MODE_DEFAULT, "Use default"),
                (ROLES_MODE_CHOOSE, "Choose roles"),
            ],
            initial=ROLES_MODE_DEFAULT if stored is None else ROLES_MODE_CHOOSE,
            # A post without the row (a save of the flags alone) keeps the
            # stored roles.
            required=False,
        )
        self.fields["offered_educator_roles"] = forms.MultipleChoiceField(
            label="Roles",
            widget=forms.CheckboxSelectMultiple,
            required=False,
            choices=[
                (key, role_config[key].display_name)
                for key in sorted(
                    organisation_controllable_roles(site),
                    key=lambda key: role_config[key].display_name,
                )
            ],
            initial=stored or [],
        )

    @property
    def offered_roles(self) -> list[str] | None | KeepRoles:
        """The roles to store: None for the default, KEEP_ROLES when the post
        left the row out."""
        mode = self.cleaned_data.get("offered_educator_roles_mode")
        if mode == ROLES_MODE_DEFAULT:
            return None
        if mode == ROLES_MODE_CHOOSE:
            return list(self.cleaned_data["offered_educator_roles"])
        return KEEP_ROLES
