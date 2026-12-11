from collections.abc import Mapping, Sequence
from typing import cast

from panel_framework.actions import CHOOSE_AGAIN_MESSAGE
from panel_framework.forms import ReasonForm
from panel_framework.widgets import PanelClearableFileInput

from django import forms
from django.core.files.uploadedfile import UploadedFile
from django.db.models import Model, QuerySet
from django.http import QueryDict
from django.utils.datastructures import MultiValueDict

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import REASON_LENGTH as AUDIT_REASON_LENGTH
from freedom_ls.content_engine.models import Course
from freedom_ls.learner_management.learner_actions import LearnerEntry
from freedom_ls.learner_management.models import (
    Cohort,
    Learner,
)
from freedom_ls.learner_management.queries import (
    ORGANISATION_ROLES,
    registerable_courses_for,
    registerable_courses_for_learner,
)
from freedom_ls.organisations.forms import INVALID_IMAGE_MESSAGE
from freedom_ls.organisations.models import LOGO_FIELD_NAMES, Organisation
from freedom_ls.organisations.validators import (
    MAX_BYTES,
    MIN_HEIGHT,
    MIN_WIDTH,
)
from freedom_ls.site_aware_models.forms import ConstraintValidationFormMixin


def choice_error(label: str) -> dict[str, str]:
    """The `error_messages` for a picker field. Django's own messages quote
    the submitted value, which for a stale pick is a bare id: invalid_choice
    for a pick not in the queryset, invalid_pk_value for one a multiple
    choice field cannot even cast to a key."""
    message = f"Choose a {label.lower()} from the list."
    return {"invalid_choice": message, "invalid_pk_value": message}


class LineBreakNormalisingTextarea(forms.Textarea):
    """A textarea whose submitted value uses ``\\n`` for every line break.

    Browsers submit each break as ``\\r\\n``, which would count as two characters
    against a field's ``max_length`` while the browser counts one.
    """

    def value_from_datadict(
        self,
        data: Mapping[str, object],
        files: MultiValueDict[str, UploadedFile],
        name: str,
    ) -> str | None:
        value = super().value_from_datadict(data, files, name)
        if not isinstance(value, str):
            return None
        return value.replace("\r\n", "\n").replace("\r", "\n")


class OrganisationAboutForm(forms.ModelForm):
    """The organisation's bio. The name is never a field here: it is the
    organisation's identity and is changed only in the admin."""

    use_required_attribute = False

    class Meta:
        model = Organisation
        fields = ["bio"]
        widgets = {
            "bio": LineBreakNormalisingTextarea(attrs={"rows": 4, "maxlength": 500})
        }


LOGO_LABELS = {
    "logo": "Logo for light backgrounds",
    "logo_on_dark": "Logo for dark backgrounds",
    "profile_logo": "Profile logo",
}

LOGO_FILE_RULES = (
    f"PNG, JPEG or WebP, up to {MAX_BYTES // (1024 * 1024)} MiB, "
    f"at least {MIN_WIDTH} by {MIN_HEIGHT} pixels."
)


class OrganisationLogosForm(forms.ModelForm):
    """The organisation's three logos. The inputs are the drop zones' native
    file inputs; ticking a field's Remove checkbox clears it."""

    use_required_attribute = False

    class Meta:
        model = Organisation
        fields = list(LOGO_FIELD_NAMES)
        widgets = dict.fromkeys(LOGO_FIELD_NAMES, PanelClearableFileInput)
        labels = LOGO_LABELS

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        files: MultiValueDict[str, UploadedFile] | None = None,
        *,
        instance: Organisation | None = None,
    ) -> None:
        super().__init__(data, files, instance=instance)
        for name in LOGO_FIELD_NAMES:
            field = self.fields[name]
            # ImageField rejects a non-image before the model validators run,
            # so this is the only place the allowed formats can be named for
            # that case.
            field.error_messages["invalid_image"] = INVALID_IMAGE_MESSAGE
            field.help_text = f"{field.help_text} {LOGO_FILE_RULES}"

    def ask_to_choose_again(self) -> None:
        """A re-render cannot keep a chosen file, so every chosen file that
        was not itself refused asks to be chosen again."""
        for name in LOGO_FIELD_NAMES:
            if name in self.files and name not in self.errors:
                self.add_error(name, CHOOSE_AGAIN_MESSAGE)


class CourseChoiceField(forms.ModelChoiceField):
    """A course picker whose options read as `organisation` sees each course:
    a course another organisation owns names its owner."""

    def __init__(
        self,
        organisation: Organisation,
        queryset: QuerySet[Course],
        *,
        label: str | None = None,
        error_messages: dict[str, str] | None = None,
    ) -> None:
        super().__init__(
            queryset=queryset.prefetch_related("organisations"),
            label=label,
            error_messages=error_messages,
        )
        self.organisation = organisation

    def label_from_instance(self, obj: Model) -> str:
        return cast(Course, obj).label_for(self.organisation)


class LearnerImportForm(forms.Form):
    file = forms.FileField(
        label="CSV file",
        widget=forms.ClearableFileInput(
            attrs={
                "accept": ".csv,text/csv",
                "aria-describedby": "import-file-limits",
                "class": "sr-only",
            }
        ),
    )


class BulkTargetPickerForm(forms.Form):
    """Picks the one target a bulk action applies to, from every target the
    user may act on in the organisation. `field_name` names the field, such as
    "cohort"; a course target uses CoursePickerForm."""

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        *,
        field_name: str,
        queryset: QuerySet,
        label: str,
    ) -> None:
        super().__init__(data)
        self.fields[field_name] = forms.ModelChoiceField(
            queryset=queryset, label=label, error_messages=choice_error(label)
        )


def course_target(course: Course, organisation: Organisation) -> dict[str, object]:
    """A picked course with the label `organisation` reads it by, as both the
    preview and a stored run's replay hand it to the confirmation prose."""
    return {"course": course, "course_label": course.label_for(organisation)}


class CoursePickerForm(forms.Form):
    """Picks the one course a bulk action applies to, its options and the
    chosen course labelled as `organisation` sees them."""

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        *,
        queryset: QuerySet[Course],
        organisation: Organisation,
    ) -> None:
        super().__init__(data)
        self.fields["course"] = CourseChoiceField(
            organisation,
            queryset,
            label="Course",
            error_messages=choice_error("Course"),
        )
        self.organisation = organisation

    def clean(self) -> dict[str, object] | None:
        cleaned = super().clean()
        course = self.cleaned_data.get("course")
        if isinstance(course, Course):
            self.cleaned_data.update(course_target(course, self.organisation))
        return cleaned


class CohortForm(ConstraintValidationFormMixin):
    """Form for a cohort's editable fields.

    ``organisation`` and ``site`` are both un-excluded so
    ``unique_cohort_name_per_organisation`` is checked while cleaning rather
    than failing at the database. Un-excluding ``site`` is safe even though
    neither it nor ``organisation`` is rendered here: SiteAwareModelBase.full_clean()
    fills ``site`` from the current request before validation runs, and the
    view attaches ``organisation`` to the instance before the form validates.
    """

    constraint_fields = ("organisation", "site")
    # An empty submit has to reach the server so the 422 error summary and
    # field error render; the browser's native bubble would swallow it.
    use_required_attribute = False

    class Meta:
        model = Cohort
        fields = ["name"]


class LearnerNameForm(forms.ModelForm):
    """A learner's first and last name, edited on their user."""

    # See CohortForm: the server's 422 path must see an empty submit.
    use_required_attribute = False

    class Meta:
        model = User
        fields = ["first_name", "last_name"]


class CohortCourseRegistrationForm(forms.Form):
    """The course picker for registering a cohort. The chosen course goes to
    register_cohort_for_course, which owns the reuse of an inactive row."""

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        files: MultiValueDict[str, UploadedFile] | None = None,
        *,
        cohort: Cohort,
    ) -> None:
        super().__init__(data, files)
        self.fields["course"] = CourseChoiceField(
            cohort.organisation, registerable_courses_for(cohort)
        )


class LearnerCourseRegistrationForm(forms.Form):
    """The course picker for registering a learner. The chosen course goes to
    register_for_course, which owns the reuse of an inactive row."""

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        files: MultiValueDict[str, UploadedFile] | None = None,
        *,
        learner: Learner,
    ) -> None:
        super().__init__(data, files)
        self.fields["course"] = CourseChoiceField(
            learner.organisation, registerable_courses_for_learner(learner)
        )


class CohortPickerForm(forms.Form):
    """Picks one cohort from the queryset the action offers. The field is
    named `cohort` unless `field_name` says otherwise."""

    cohort = forms.ModelChoiceField(
        queryset=Cohort.objects.none(), error_messages=choice_error("cohort")
    )

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        files: MultiValueDict[str, UploadedFile] | None = None,
        *,
        queryset: QuerySet[Cohort],
        field_name: str = "cohort",
    ) -> None:
        super().__init__(data, files)
        self.fields[field_name] = self.fields.pop("cohort")
        cast(forms.ModelChoiceField, self.fields[field_name]).queryset = queryset


def _learner_label(learner: Learner) -> str:
    """A learner's display name, which falls back to their email."""
    return learner.user.display_name


class LearnerChoiceField(forms.ModelChoiceField):
    """Labels each learner by their display name, which falls back to their
    email."""

    def label_from_instance(self, obj: Learner) -> str:
        return _learner_label(obj)


class LearnerMultipleChoiceField(forms.ModelMultipleChoiceField):
    """Labels each learner by their display name, which falls back to their
    email."""

    def label_from_instance(self, obj: Learner) -> str:
        return _learner_label(obj)


class SingleLearnerPickerForm(forms.Form):
    """Picks one learner from the queryset the action offers."""

    learner = LearnerChoiceField(
        queryset=Learner.objects.none(), error_messages=choice_error("learner")
    )

    def __init__(
        self,
        data: QueryDict | None = None,
        files: MultiValueDict[str, UploadedFile] | None = None,
        *,
        queryset: QuerySet[Learner],
    ) -> None:
        super().__init__(data, files)
        cast(LearnerChoiceField, self.fields["learner"]).queryset = queryset


class LearnerPickerForm(forms.Form):
    """Picks any number of learners from the queryset the action offers."""

    learners = LearnerMultipleChoiceField(
        queryset=Learner.objects.none(),
        widget=forms.SelectMultiple,
        error_messages=choice_error("learner"),
    )

    def __init__(
        self,
        data: QueryDict | None = None,
        files: MultiValueDict[str, UploadedFile] | None = None,
        *,
        queryset: QuerySet[Learner],
    ) -> None:
        super().__init__(data, files)
        cast(LearnerMultipleChoiceField, self.fields["learners"]).queryset = queryset


class AddLearnerForm(forms.Form):
    """One learner: an email address, an optional name and an optional
    cohort. A list of people is the file import, not this form."""

    email = forms.EmailField(label="Email address")
    first_name = forms.CharField(required=False, max_length=200)
    last_name = forms.CharField(required=False, max_length=200)
    cohort = forms.ModelChoiceField(queryset=Cohort.objects.none(), required=False)

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        files: MultiValueDict[str, UploadedFile] | None = None,
        *,
        cohorts: QuerySet[Cohort],
        preset: Cohort | None = None,
    ) -> None:
        super().__init__(data, files)
        cohort_field = cast(forms.ModelChoiceField, self.fields["cohort"])
        cohort_field.queryset = cohorts
        if preset is not None:
            cohort_field.widget = forms.HiddenInput()
            cohort_field.initial = preset.pk

    def entry(self) -> LearnerEntry:
        """The validated person, for add_learner."""
        return LearnerEntry(
            self.cleaned_data["email"].strip(),
            self.cleaned_data["first_name"].strip(),
            self.cleaned_data["last_name"].strip(),
        )


class StaffEmailForm(forms.Form):
    """The email step: one address, looked up before anything is chosen."""

    email = forms.EmailField(label="Email address")


class AddStaffMemberForm(forms.Form):
    """The role step and the submit.

    On a GET the choices are what the grantor may give; on a POST they are
    every staff role and every cohort of the organisation, so a submitted
    choice outside the grantor's reach reaches the permission check and is
    refused as a denial rather than as a form error.
    """

    email = forms.EmailField(widget=forms.HiddenInput)
    first_name = forms.CharField(max_length=150, required=False, label="First name")
    last_name = forms.CharField(max_length=150, required=False, label="Last name")
    role = forms.ChoiceField(widget=forms.RadioSelect)
    cohorts = forms.ModelMultipleChoiceField(
        queryset=Cohort.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        *,
        roles: list[tuple[str, str]],
        cohorts: QuerySet[Cohort],
        preset: Cohort | None = None,
        new_account: bool = False,
        allow_no_role: bool = False,
    ) -> None:
        if preset is not None and isinstance(data, QueryDict):
            data = data.copy()
            data.setlist("cohorts", [str(preset.pk)])
        super().__init__(data)
        if not new_account:
            del self.fields["first_name"]
            del self.fields["last_name"]
        role_field = cast(forms.ChoiceField, self.fields["role"])
        self.allow_no_role = allow_no_role
        if allow_no_role:
            role_field.required = False
            roles = [("", "No roles yet"), *roles]
        role_field.choices = roles
        cohort_field = cast(forms.ModelMultipleChoiceField, self.fields["cohorts"])
        cohort_field.queryset = cohorts
        if preset is not None:
            cohort_field.widget = forms.MultipleHiddenInput()
            cohort_field.initial = [preset.pk]

    def clean(self) -> dict[str, object]:
        cleaned = super().clean() or {}
        if self.allow_no_role and cleaned.get("role") == "":
            cleaned["cohorts"] = Cohort.objects.none()
            return cleaned
        if cleaned.get("role") in ORGANISATION_ROLES:
            cleaned["cohorts"] = Cohort.objects.none()
        elif cleaned.get("role") and not cleaned.get("cohorts"):
            self.add_error("cohorts", "Choose at least one cohort.")
        return cleaned


class ChangeRoleForm(forms.Form):
    """The role a staff member should hold on a cohort instead of the one
    they hold now, among the `roles` offered as (key, display name) pairs."""

    new_role = forms.ChoiceField(widget=forms.RadioSelect, label="Role")

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        *,
        roles: list[tuple[str, str]],
    ) -> None:
        super().__init__(data)
        cast(forms.ChoiceField, self.fields["new_role"]).choices = roles


class CohortSetForm(forms.Form):
    """The cohorts a role should cover after the change, among the ones
    offered. An empty selection is valid: it means remove the role."""

    cohorts = forms.ModelMultipleChoiceField(
        queryset=Cohort.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )


class EducatorReasonForm(ReasonForm):
    """The reason dialog's form, with the help text that tells an educator who
    sees the reason."""

    reason_help_text = "Only staff can see this. It is shown in the history."
    # The audit log's own limit, so a reason the dialog accepts always fits.
    reason_max_length = AUDIT_REASON_LENGTH


class ExtraAttemptsReasonForm(EducatorReasonForm):
    """The reason dialog plus how many extra attempts the change covers."""

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        *,
        required: bool = False,
        choices: Sequence[tuple[str, str]] = (),
        max_count: int,
        initial_count: int,
        bound_message: str,
        offer_start_now: bool = False,
    ) -> None:
        super().__init__(data, required=required, choices=choices)
        self.fields["count"] = forms.IntegerField(
            label="Extra attempts",
            min_value=1,
            max_value=max_count,
            initial=initial_count,
            # One message for every way a count can be wrong, so the field
            # says what range is allowed rather than quoting the value typed.
            error_messages=dict.fromkeys(
                ("required", "invalid", "min_value", "max_value"), bound_message
            ),
        )
        # Without min and max on the input, an out-of-range count reaches the
        # server and gets the bound message instead of the browser's bubble.
        count_attrs = self.fields["count"].widget.attrs
        count_attrs.pop("min", None)
        count_attrs.pop("max", None)
        if offer_start_now:
            self.fields["start_now"] = forms.BooleanField(
                required=False, label="Let them start now"
            )
        self.order_fields(["count", "start_now", "reason"])
