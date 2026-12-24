"""Tests for the educator interface's forms."""

from __future__ import annotations

import pytest

from django.contrib.sites.models import Site
from django.http import QueryDict
from django.utils.datastructures import MultiValueDict

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import REASON_LENGTH as AUDIT_REASON_LENGTH
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import CourseVisibility
from freedom_ls.deadlines.models import MAX_EXTENSION_DAYS
from freedom_ls.educator_interface.forms import (
    AddLearnerForm,
    CohortCourseRegistrationForm,
    CohortForm,
    ContentCommentForm,
    ContentCommentReplyForm,
    EducatorReasonForm,
    ExtendDeadlineReasonForm,
    ExtendDeadlinesForm,
    ExtraAttemptsReasonForm,
    LearnerNameForm,
    LearnerPickerForm,
    LineBreakNormalisingTextarea,
    SingleLearnerPickerForm,
    StaffNamesForm,
    TriageBoxForm,
    choice_error,
    logo_requirements,
    organisation_logo_form,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import LearnerEntry
from freedom_ls.learner_management.models import Cohort, Learner
from freedom_ls.learner_management.queries import (
    registerable_courses,
    registerable_courses_for,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.forms import INVALID_IMAGE_MESSAGE
from freedom_ls.organisations.models import LOGO_FIELD_NAMES


@pytest.mark.django_db
def test_registration_form_offers_only_the_registerable_courses(mock_site_context):
    cohort = CohortFactory()
    CourseFactory(visibility=CourseVisibility.COMING_SOON)
    CohortCourseRegistrationFactory(cohort=cohort, is_active=True)
    open_course = CourseFactory()

    form = CohortCourseRegistrationForm(cohort=cohort)

    assert list(form.fields["course"].queryset) == [open_course]
    assert list(form.fields["course"].queryset) == list(
        registerable_courses_for(cohort)
    )


@pytest.mark.django_db
def test_registration_form_rejects_a_coming_soon_course(mock_site_context):
    cohort = CohortFactory()
    course = CourseFactory(visibility=CourseVisibility.COMING_SOON)

    form = CohortCourseRegistrationForm({"course": str(course.pk)}, cohort=cohort)

    assert form.is_valid() is False
    assert "course" in form.errors


@pytest.mark.django_db
def test_registration_form_accepts_a_published_course(mock_site_context):
    cohort = CohortFactory()
    course = CourseFactory()

    form = CohortCourseRegistrationForm({"course": str(course.pk)}, cohort=cohort)

    assert form.is_valid() is True


def test_choice_error_names_the_lowercased_choice() -> None:
    assert choice_error("Course") == {
        "invalid_choice": "Choose a course from the list.",
        "invalid_pk_value": "Choose a course from the list.",
    }


@pytest.mark.django_db
def test_learner_picker_form_keeps_a_malformed_id_out_of_its_error() -> None:
    data = QueryDict(mutable=True)
    data.setlist("learners", ["not-a-uuid"])
    form = LearnerPickerForm(data, queryset=Learner.objects.all())

    assert form.is_valid() is False
    assert form.errors["learners"] == ["Choose a learner from the list."]


def _add_form(data: dict[str, str]) -> AddLearnerForm:
    return AddLearnerForm(data, cohorts=Cohort.objects.none())


@pytest.mark.django_db
def test_add_learner_form_builds_the_entry_from_email_and_names():
    form = _add_form(
        {"email": " ada@example.com ", "first_name": "Ada", "last_name": "Lovelace"}
    )

    assert form.is_valid()
    assert form.entry() == LearnerEntry("ada@example.com", "Ada", "Lovelace")


@pytest.mark.django_db
def test_add_learner_form_needs_only_the_email():
    form = _add_form({"email": "bob@example.com"})

    assert form.is_valid()
    assert form.entry() == LearnerEntry("bob@example.com")


@pytest.mark.django_db
def test_add_learner_form_refuses_an_empty_email():
    form = _add_form({"email": " "})

    assert form.is_valid() is False
    assert "email" in form.errors


@pytest.mark.django_db
def test_add_learner_form_refuses_an_invalid_address():
    form = _add_form({"email": "not-an-email"})

    assert form.is_valid() is False
    assert "email" in form.errors


@pytest.mark.django_db
def test_learner_picker_labels_each_learner_by_display_name(mock_site_context):
    named = LearnerFactory(
        user__first_name="Ada",
        user__last_name="Lovelace",
        user__email="ada@example.com",
    )
    unnamed = LearnerFactory(
        user__first_name="", user__last_name="", user__email="pick@example.com"
    )

    form = LearnerPickerForm(
        queryset=Learner.objects.filter(pk__in=[named.pk, unnamed.pk])
    )

    labels = {label for _, label in form.fields["learners"].choices}
    assert labels == {"Ada Lovelace", "pick@example.com"}


@pytest.mark.django_db
def test_single_learner_picker_labels_each_learner_by_display_name(
    mock_site_context: Site,
) -> None:
    named = LearnerFactory(
        user__first_name="Ada",
        user__last_name="Lovelace",
        user__email="ada@example.com",
    )
    unnamed = LearnerFactory(
        user__first_name="", user__last_name="", user__email="solo@example.com"
    )

    form = SingleLearnerPickerForm(
        queryset=Learner.objects.filter(pk__in=[named.pk, unnamed.pk])
    )

    labels = {label for value, label in form.fields["learner"].choices if value}
    assert labels == {"Ada Lovelace", "solo@example.com"}


@pytest.mark.django_db
def test_single_learner_picker_rejects_a_learner_outside_its_queryset(
    mock_site_context: Site,
) -> None:
    listed = LearnerFactory()
    unlisted = LearnerFactory()

    form = SingleLearnerPickerForm(
        QueryDict(f"learner={unlisted.pk}"),
        queryset=Learner.objects.filter(pk=listed.pk),
    )

    assert form.is_valid() is False
    assert form.errors["learner"] == ["Choose a learner from the list."]


def test_the_staff_names_form_accepts_no_names() -> None:
    assert StaffNamesForm({}).is_valid()


def test_the_staff_names_form_accepts_both_names() -> None:
    form = StaffNamesForm({"first_name": "Ada", "last_name": "Lovelace"})

    assert form.is_valid()
    assert form.cleaned_data == {"first_name": "Ada", "last_name": "Lovelace"}


def test_the_staff_names_form_refuses_a_name_longer_than_the_user_columns_hold() -> (
    None
):
    form = StaffNamesForm({"first_name": "x" * 151})

    assert "first_name" in form.errors


def test_the_educator_reason_form_takes_what_the_audit_log_column_holds() -> None:
    assert EducatorReasonForm({"reason": "x" * AUDIT_REASON_LENGTH}).is_valid()


def test_the_educator_reason_form_refuses_more_than_the_audit_log_column_holds() -> (
    None
):
    form = EducatorReasonForm({"reason": "x" * (AUDIT_REASON_LENGTH + 1)})

    assert "reason" in form.errors


def test_the_educator_reason_form_shows_the_history_help_text() -> None:
    field = EducatorReasonForm().fields["reason"]

    assert field.label == "Reason (optional)"
    assert field.help_text == "Only staff can see this. It is shown in the history."


BOUND = "Give between 1 and 5 extra attempts."


def _extra_attempts_form(
    data: dict[str, str] | None, *, offer_start_now: bool = False
) -> ExtraAttemptsReasonForm:
    return ExtraAttemptsReasonForm(
        data,
        required=True,
        max_count=5,
        initial_count=1,
        bound_message=BOUND,
        offer_start_now=offer_start_now,
    )


def test_the_extra_attempts_form_offers_start_now_between_the_number_and_the_reason() -> (
    None
):
    form = _extra_attempts_form(None, offer_start_now=True)

    assert list(form.fields) == ["count", "start_now", "reason"]
    assert form.fields["start_now"].label == "Let them start now"
    assert not form.fields["start_now"].required


def test_the_extra_attempts_form_reads_a_ticked_start_now() -> None:
    form = _extra_attempts_form(
        {"count": "1", "start_now": "on", "reason": "Power cut"}, offer_start_now=True
    )

    assert form.is_valid()
    assert form.cleaned_data["start_now"] is True


def test_the_extra_attempts_form_lists_the_number_above_the_reason() -> None:
    assert list(_extra_attempts_form(None).fields) == ["count", "reason"]


def test_the_extra_attempts_form_starts_at_the_initial_count() -> None:
    assert _extra_attempts_form(None).fields["count"].initial == 1


def test_the_extra_attempts_form_accepts_a_count_within_bounds_and_a_reason() -> None:
    form = _extra_attempts_form({"count": "5", "reason": "Power cut"})

    assert form.is_valid()
    assert form.cleaned_data["count"] == 5


@pytest.mark.parametrize("count", ["0", "6", "", "two"])
def test_the_extra_attempts_form_words_every_count_error_as_the_bound(
    count: str,
) -> None:
    form = _extra_attempts_form({"count": count, "reason": "Power cut"})

    assert form.errors["count"] == [BOUND]


def test_the_extra_attempts_input_has_no_native_min_or_max() -> None:
    """The browser used to block an out-of-range count with its own bubble.

    The server's bound message never showed, so the input carries no min or max.
    """
    html = str(_extra_attempts_form(None)["count"])

    assert "min=" not in html
    assert "max=" not in html


def test_the_extra_attempts_form_requires_the_reason() -> None:
    form = _extra_attempts_form({"count": "1", "reason": " "})

    assert "reason" in form.errors


@pytest.mark.django_db
def test_registration_form_option_names_the_owner_of_a_shared_course(
    mock_site_context,
):
    """A shared course read the same as the organisation's own in the picker."""
    cohort = CohortFactory(organisation=OrganisationFactory(name="Harbour College"))
    shared = CourseFactory(title="Workplace Safety Essentials", slug="safety-shared")
    shared.organisations.add(OrganisationFactory(name="Northwind Logistics"))
    shared.shared_with.add(cohort.organisation)

    form = CohortCourseRegistrationForm(cohort=cohort)

    assert [label for value, label in form.fields["course"].choices if value] == [
        "Workplace Safety Essentials (Northwind Logistics)"
    ]


@pytest.mark.parametrize("form_class", [CohortForm, LearnerNameForm])
def test_name_forms_render_no_native_required_attribute(form_class):
    """An empty submit must reach the server's 422 path. The forms used to
    render `required`, so the browser's own bubble blocked the request and
    the framework's error summary and field error never appeared."""
    html = str(form_class())

    assert "required" not in html


def test_line_break_normalising_textarea_rewrites_windows_and_old_mac_breaks() -> None:
    widget = LineBreakNormalisingTextarea()

    value = widget.value_from_datadict({"bio": "a\r\nb\rc\nd"}, MultiValueDict(), "bio")

    assert value == "a\nb\nc\nd"


def test_line_break_normalising_textarea_returns_none_for_a_missing_value() -> None:
    widget = LineBreakNormalisingTextarea()

    assert widget.value_from_datadict({}, MultiValueDict(), "bio") is None


@pytest.mark.parametrize("field_name", LOGO_FIELD_NAMES)
def test_a_logo_form_holds_its_one_field_and_names_the_formats_for_a_non_image(
    field_name: str,
) -> None:
    form = organisation_logo_form(field_name)()

    assert list(form.fields) == [field_name]
    assert form.fields[field_name].error_messages["invalid_image"] == (
        INVALID_IMAGE_MESSAGE
    )
    assert form.fields[field_name].help_text == ""


@pytest.mark.django_db
def test_a_logo_form_with_no_file_asks_for_one(mock_site_context: Site) -> None:
    organisation = OrganisationFactory()

    form = organisation_logo_form("logo")(
        QueryDict(), MultiValueDict(), instance=organisation
    )

    assert form.errors["logo"] == ["Choose an image."]


def test_logo_labels_name_the_surface_each_logo_is_for() -> None:
    assert organisation_logo_form("logo_on_dark")().fields["logo_on_dark"].label == (
        "Logo for dark backgrounds"
    )


def test_logo_requirements_are_label_and_value_pairs_from_the_validators() -> None:
    assert logo_requirements("logo") == [
        ("Formats", "PNG, JPEG, WebP"),
        ("Max size", "2 MiB"),
        ("Min size", "64 \N{MULTIPLICATION SIGN} 32 px"),
    ]
    assert logo_requirements("profile_logo")[-1] == (
        "Shape",
        "Square, 128 \N{MULTIPLICATION SIGN} 128 px or more",
    )


def _extend_deadlines_form(**fields: str) -> ExtendDeadlinesForm:
    organisation = OrganisationFactory()
    course = CourseFactory()
    return ExtendDeadlinesForm(
        {"course": str(course.pk), "target": "course", "days": "3", **fields},
        queryset=registerable_courses(organisation),
        organisation=organisation,
    )


@pytest.mark.django_db
@pytest.mark.usefixtures("mock_site_context")
class TestExtendDeadlinesForm:
    def test_it_accepts_each_target_with_days_in_range(self) -> None:
        for target in ("course", "time_limit"):
            for days in ("1", str(MAX_EXTENSION_DAYS)):
                form = _extend_deadlines_form(target=target, days=days)
                assert form.is_valid(), form.errors

    @pytest.mark.parametrize("days", ["0", str(MAX_EXTENSION_DAYS + 1), ""])
    def test_it_refuses_days_outside_the_range_or_missing(self, days: str) -> None:
        form = _extend_deadlines_form(days=days)

        assert not form.is_valid()
        assert form.errors["days"] == [f"Give between 1 and {MAX_EXTENSION_DAYS} days."]

    @pytest.mark.parametrize("target", ["collection_item", "nonsense", ""])
    def test_it_refuses_a_target_outside_course_and_time_limit(
        self, target: str
    ) -> None:
        form = _extend_deadlines_form(target=target)

        assert not form.is_valid()
        assert "target" in form.errors


@pytest.mark.parametrize(
    ("posted", "used", "dropped"),
    [
        ({"days": "3", "requested_date": "x"}, "days", "requested_date"),
        (
            {"extend_by": "date", "days": "-5", "requested_date": "2026-04-01"},
            "requested_date",
            "days",
        ),
    ],
    ids=["days", "date"],
)
def test_the_extend_dialog_form_reads_one_way_to_extend(
    posted: dict[str, str], used: str, dropped: str
) -> None:
    form = ExtendDeadlineReasonForm(
        {"target": "time_limit", **posted},
        target_choices=[("time_limit", "Time limit")],
        initial_target="time_limit",
    )

    assert form.errors == {}
    assert form.cleaned_data[used] is not None
    assert form.cleaned_data[dropped] is None
    # One radio stays checked when the dialog renders again.
    assert form["extend_by"].value() == posted.get("extend_by", "days")


def _comment_form(**overrides: object) -> ContentCommentForm:
    data = {"text": "A typo.", **overrides}
    return ContentCommentForm(data=data)


def test_a_comment_needs_only_its_text() -> None:
    assert _comment_form().is_valid()
    assert set(_comment_form(text=" ").errors) == {"text"}


def test_a_comment_takes_any_number_of_the_four_tags() -> None:
    tags = ["unclear", "error", "outdated", "urgent"]
    form = _comment_form(tags=tags)

    assert form.is_valid()
    assert form.cleaned_data["tags"] == tags
    assert "tags" in _comment_form(tags=["nonsense"]).errors


def test_a_comment_keeps_the_spaces_around_its_quote() -> None:
    form = _comment_form(quote="word", quote_prefix="before ", quote_suffix=" after")

    assert form.is_valid()
    assert form.cleaned_data["quote_prefix"] == "before "
    assert form.cleaned_data["quote_suffix"] == " after"


@pytest.mark.parametrize(("field", "limit"), [("text", 4000), ("quote", 2000)])
def test_a_comment_field_takes_exactly_its_limit(field: str, limit: int) -> None:
    assert _comment_form(**{field: "x" * limit}).is_valid()
    assert field in _comment_form(**{field: "x" * (limit + 1)}).errors


def test_a_comment_counts_a_windows_line_break_as_one_character() -> None:
    text = "\r\n".join(["x"] * 2000)

    assert len(text) > 4000
    assert _comment_form(text=text).is_valid()


def test_the_comment_form_renders_no_native_required_attribute() -> None:
    assert "required" not in str(ContentCommentForm())


def test_a_reply_form_needs_text() -> None:
    assert set(ContentCommentReplyForm(data={"text": " "}).errors) == {"text"}


def test_a_reply_form_with_text_is_valid() -> None:
    assert ContentCommentReplyForm(data={"text": "Fixed."}).is_valid()


def test_a_reply_longer_than_the_limit_is_refused() -> None:
    form = ContentCommentReplyForm(data={"text": "x" * 4001})

    assert "text" in form.errors


def test_a_triage_box_longer_than_the_limit_is_refused() -> None:
    form = TriageBoxForm(data={"body": "x" * 4001})

    assert "body" in form.errors


def test_an_empty_triage_box_is_valid() -> None:
    assert TriageBoxForm(data={"body": ""}).is_valid()


@pytest.mark.django_db
def test_saving_a_learner_name_keeps_an_email_changed_since_the_form_loaded(
    mock_site_context: Site,
):
    user = UserFactory(email="typo@example.com")
    form = LearnerNameForm(
        {"first_name": "Grace", "last_name": "Hopper"}, instance=user
    )
    assert form.is_valid()
    User.objects.filter(pk=user.pk).update(email="right@example.com")

    form.save()

    stored = User.objects.get(pk=user.pk)
    assert (stored.email, stored.display_name) == ("right@example.com", "Grace Hopper")
