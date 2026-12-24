from collections.abc import Mapping, Sequence
from typing import cast

from panel_framework.forms import ReasonForm

from django import forms
from django.core.files.uploadedfile import UploadedFile
from django.db.models import Model, QuerySet
from django.http import QueryDict
from django.utils.datastructures import MultiValueDict

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import REASON_LENGTH as AUDIT_REASON_LENGTH
from freedom_ls.content_comments.models import (
    QUOTE_CONTEXT_LENGTH,
    QUOTE_LENGTH,
    TEXT_LENGTH,
    ContentComment,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.forms import (
    ExtensionFieldsForm,
    check_extension_choice,
    days_field,
    extend_target_fields,
)
from freedom_ls.deadlines.models import MAX_EXTENSION_DAYS, ExtensionTarget
from freedom_ls.learner_management.learner_actions import LearnerEntry
from freedom_ls.learner_management.models import (
    Cohort,
    Learner,
)
from freedom_ls.learner_management.queries import (
    registerable_courses_for,
    registerable_courses_for_learner,
)
from freedom_ls.organisations.forms import INVALID_IMAGE_MESSAGE
from freedom_ls.organisations.models import Organisation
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


class ContentCommentForm(forms.Form):
    """A comment on what a preview shows. Only the text is asked for: the
    quote and the text around it are read from the educator's selection."""

    use_required_attribute = False

    text = forms.CharField(
        label="Comment",
        max_length=TEXT_LENGTH,
        widget=LineBreakNormalisingTextarea(
            attrs={"rows": 3, "placeholder": "Add a comment"}
        ),
    )
    tags = forms.MultipleChoiceField(
        choices=ContentComment.Tag.choices,
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    quote = forms.CharField(
        required=False,
        max_length=QUOTE_LENGTH,
        strip=False,
        widget=forms.HiddenInput,
    )
    quote_prefix = forms.CharField(
        required=False,
        max_length=QUOTE_CONTEXT_LENGTH,
        strip=False,
        widget=forms.HiddenInput,
    )
    quote_suffix = forms.CharField(
        required=False,
        max_length=QUOTE_CONTEXT_LENGTH,
        strip=False,
        widget=forms.HiddenInput,
    )


class ContentCommentReplyForm(forms.Form):
    """A reply to one comment."""

    use_required_attribute = False

    text = forms.CharField(
        label="Reply",
        max_length=TEXT_LENGTH,
        widget=LineBreakNormalisingTextarea(attrs={"rows": 2, "placeholder": "Reply"}),
    )


class TriageBoxForm(forms.Form):
    """The box under a comment thread. Its text is optional here because each
    button asks for what it needs: a reply needs text, a resolve a note."""

    use_required_attribute = False

    body = forms.CharField(
        required=False,
        max_length=TEXT_LENGTH,
        widget=LineBreakNormalisingTextarea(attrs={"rows": 3}),
    )


class OrganisationAboutForm(forms.ModelForm):
    """The organisation's bio. The name is never a field here: it is the
    organisation's identity and has its own panel."""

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

#: Where each logo shows, one short line under its label.
LOGO_USES = {
    "logo": "Course pages and the report cover.",
    "logo_on_dark": "Dark surfaces, such as the report cover band.",
    "profile_logo": "Course cards, in a circle.",
}


def logo_requirements(field_name: str) -> list[tuple[str, str]]:
    """What a logo file must be, as label and value pairs for the Change
    dialog, read from the validators so the two cannot disagree."""
    requirements = [
        ("Formats", "PNG, JPEG, WebP"),
        ("Max size", f"{MAX_BYTES // (1024 * 1024)} MiB"),
        ("Min size", f"{MIN_WIDTH} \N{MULTIPLICATION SIGN} {MIN_HEIGHT} px"),
    ]
    if field_name == "profile_logo":
        requirements.append(
            ("Shape", "Square, 128 \N{MULTIPLICATION SIGN} 128 px or more")
        )
    return requirements


class OrganisationLogoForm(forms.ModelForm):
    """One of the organisation's logos, chosen in its Change dialog. The
    input is the drop zone's native file input, and a file is required:
    removing a logo is its own action."""

    use_required_attribute = False
    field_name: str

    class Meta:
        model = Organisation
        fields: list[str] = []

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        files: MultiValueDict[str, UploadedFile] | None = None,
        *,
        instance: Organisation | None = None,
    ) -> None:
        super().__init__(data, files, instance=instance)
        field = self.fields[self.field_name]
        field.required = True
        field.label = LOGO_LABELS[self.field_name]
        field.help_text = ""
        field.widget = forms.FileInput(
            attrs={"accept": "image/png,image/jpeg,image/webp"}
        )
        field.error_messages["required"] = "Choose an image."
        # ImageField rejects a non-image before the model validators run, so
        # this is the only place the allowed formats can be named for that
        # case.
        field.error_messages["invalid_image"] = INVALID_IMAGE_MESSAGE

    def clean(self) -> dict[str, object] | None:
        cleaned_data = super().clean()
        # FileField.clean falls back to the stored file when nothing is
        # uploaded, so `required` alone lets an empty Save over a stored logo
        # through.
        if self.field_name not in self.files and self.field_name not in self.errors:
            self.add_error(
                self.field_name, self.fields[self.field_name].error_messages["required"]
            )
        return cleaned_data


def organisation_logo_form(field_name: str) -> type[OrganisationLogoForm]:
    """The Change form for one logo field."""
    meta = type("Meta", (OrganisationLogoForm.Meta,), {"fields": [field_name]})
    return type(
        f"OrganisationLogoForm_{field_name}",
        (OrganisationLogoForm,),
        {"Meta": meta, "field_name": field_name, "__module__": __name__},
    )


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


class ExtendDaysForm(ExtensionFieldsForm):
    """What to move and the days to add, for an extension over many learners at once.
    The days are required: such an extension has no date to work back from."""

    TARGET_CHOICES = (
        (ExtensionTarget.COURSE.value, ExtensionTarget.COURSE.label),
        (ExtensionTarget.TIME_LIMIT.value, ExtensionTarget.TIME_LIMIT.label),
    )

    def __init__(self, data: Mapping[str, str] | None = None) -> None:
        super().__init__(data)
        self.fields["target"] = forms.ChoiceField(
            choices=self.TARGET_CHOICES,
            label="Extend",
            initial=ExtensionTarget.COURSE.value,
            error_messages=choice_error("Extend"),
        )
        days = days_field()
        days.required = True
        days.error_messages["required"] = (
            f"Give between 1 and {MAX_EXTENSION_DAYS} days."
        )
        self.fields["days"] = days
        self.order_fields(["target", "days", "reason"])


class ExtendDeadlinesForm(CoursePickerForm, ExtendDaysForm):
    """Picks the course, then what to move on it and the days to add."""

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        *,
        queryset: QuerySet[Course],
        organisation: Organisation,
    ) -> None:
        super().__init__(data, queryset=queryset, organisation=organisation)
        self.order_fields(["course", "target", "days", "reason"])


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


class ChangeLearnerEmailForm(forms.Form):
    """A new address for a learner's pending account."""

    # See CohortForm: the server's 422 path must see an empty submit.
    use_required_attribute = False

    email = forms.EmailField(
        label="Email",
        max_length=User._meta.get_field("email").max_length,
        help_text=(
            "We send a new setup email to this address. Any earlier setup link "
            "stops working."
        ),
    )

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        files: MultiValueDict[str, UploadedFile] | None = None,
        *,
        current_email: str,
    ) -> None:
        super().__init__(data, files, initial={"email": current_email})
        self._current_email = current_email

    def clean_email(self) -> str:
        email: str = self.cleaned_data["email"]
        if email.lower() == self._current_email.lower():
            raise forms.ValidationError(
                "This is already their email address.", code="unchanged"
            )
        return email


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


#: The longest a first or last name can be, as the user model's columns hold.
STAFF_NAME_MAX_LENGTH = 150


class StaffNamesForm(forms.Form):
    """The optional names of an account the role screen creates."""

    first_name = forms.CharField(
        max_length=STAFF_NAME_MAX_LENGTH, required=False, label="First name"
    )
    last_name = forms.CharField(
        max_length=STAFF_NAME_MAX_LENGTH, required=False, label="Last name"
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


class ExtendDeadlineReasonForm(EducatorReasonForm):
    """The reason dialog plus what to extend and by how much."""

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        *,
        target_choices: Sequence[tuple[str, str]],
        initial_target: str,
        required: bool = False,
        choices: Sequence[tuple[str, str]] = (),
    ) -> None:
        super().__init__(data, required=required, choices=choices)
        self.fields.update(extend_target_fields(target_choices))
        self.fields["target"].initial = initial_target
        self.order_fields(["target", "days", "requested_date", "reason"])

    def clean(self) -> dict[str, object]:
        cleaned_data = super().clean() or {}
        if not self.errors:
            check_extension_choice(cleaned_data)
        return cleaned_data


class PauseCourseReasonForm(EducatorReasonForm):
    """The reason dialog plus the date the pause should end on, when there is one."""

    def __init__(
        self,
        data: Mapping[str, str] | None = None,
        *,
        zone_name: str,
        required: bool = False,
        choices: Sequence[tuple[str, str]] = (),
    ) -> None:
        super().__init__(data, required=required, choices=choices)
        self.fields["planned_resume_on"] = forms.DateField(
            required=False,
            label=f"Resume on (optional, {zone_name})",
            help_text="The course resumes at the start of this day. Leave it empty to resume it by hand.",
            widget=forms.DateInput(attrs={"type": "date"}),
        )
        self.order_fields(["planned_resume_on", "reason"])
