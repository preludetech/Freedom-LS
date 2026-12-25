"""Admin tests for the read-only course application changelist."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import cast

import pytest

from django.contrib import admin
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Permission
from django.db.models import Model
from django.test import Client, RequestFactory
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.course_applications.admin import (
    CLAIMED_APPLICANT_PROTECTED,
    AnonymousApplicantAdmin,
    CourseApplicationAdmin,
)
from freedom_ls.course_applications.claims import update_applicant_email
from freedom_ls.course_applications.factories import (
    AnonymousApplicantFactory,
    CourseApplicationFactory,
)
from freedom_ls.course_applications.models import (
    AnonymousApplicant,
    CourseApplication,
)
from freedom_ls.course_applications.tests.helpers import (
    UnverifiedApplication,
    gated_course_with_form,
    unverified_application_with_file,
)
from freedom_ls.form_engine.admin import applicant_label
from freedom_ls.form_engine.factories import (
    FormProgressFactory,
    QuestionAnswerFactory,
    QuestionAnswerFileFactory,
)
from freedom_ls.form_engine.models import (
    FormProgress,
    FormQuestion,
    QuestionAnswer,
    QuestionAnswerFile,
)
from freedom_ls.site_aware_models.admin_filters import InclusiveRangeDateTimeFilter
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.site_context import site_context

pytestmark = pytest.mark.django_db

CHANGELIST = "admin:freedom_ls_course_applications_courseapplication_changelist"
ADD = "admin:freedom_ls_course_applications_courseapplication_add"
CHANGE = "admin:freedom_ls_course_applications_courseapplication_change"
DELETE = "admin:freedom_ls_course_applications_courseapplication_delete"
EXPORT = "admin:freedom_ls_course_applications_courseapplication_export"


def _draft() -> CourseApplication:
    return cast(
        CourseApplication,
        CourseApplicationFactory(form_progress=FormProgressFactory()),
    )


def _submitted() -> CourseApplication:
    return cast(
        CourseApplication,
        CourseApplicationFactory(
            form_progress=FormProgressFactory(completed_time=timezone.now())
        ),
    )


def test_changelist_lists_drafts_and_submitted(staff_client):
    draft = _draft()
    submitted = _submitted()

    response = staff_client.get(reverse(CHANGELIST))

    assert response.status_code == 200
    content = response.content.decode()
    assert draft.applicant_email in content
    assert submitted.applicant_email in content


def test_is_submitted_column(mock_site_context):
    model_admin = CourseApplicationAdmin(CourseApplication, None)

    assert model_admin.is_submitted(_draft()) is False
    assert model_admin.is_submitted(_submitted()) is True
    assert model_admin.is_submitted(CourseApplicationFactory()) is True


def test_add_view_is_forbidden(staff_client):
    assert staff_client.get(reverse(ADD)).status_code == 403


def test_delete_view_is_forbidden_and_row_remains(staff_client):
    application = _submitted()
    url = reverse(DELETE, args=[application.pk])

    assert staff_client.get(url).status_code == 403
    assert staff_client.post(url, {"post": "yes"}).status_code == 403
    assert CourseApplication.objects.filter(pk=application.pk).exists()


def test_change_page_is_view_only(staff_client):
    application = _submitted()
    url = reverse(CHANGE, args=[application.pk])

    response = staff_client.get(url)

    assert response.status_code == 200
    content = response.content.decode()
    assert 'name="_save"' not in content
    assert 'name="_continue"' not in content
    assert staff_client.post(url, {}).status_code == 403


def test_staff_with_view_permission_can_open_changelist(mock_site_context):
    staff = UserFactory(is_staff=True)
    staff.user_permissions.add(
        Permission.objects.get(codename="view_courseapplication")
    )
    client = Client()
    client.force_login(staff)

    assert client.get(reverse(CHANGELIST)).status_code == 200


def test_staff_without_view_permission_cannot_open_changelist(mock_site_context):
    client = Client()
    client.force_login(UserFactory(is_staff=True))

    assert client.get(reverse(CHANGELIST)).status_code == 403


def _answered_application() -> tuple[CourseApplication, str]:
    """A submitted application with one text answer, one skipped question and
    one uploaded file; returns it and the file's download URL."""
    course, form = gated_course_with_form()
    progress = FormProgressFactory(form=form, completed_time=timezone.now())
    application = cast(
        CourseApplication,
        CourseApplicationFactory(
            user=progress.user, course=course, form_progress=progress
        ),
    )
    name = FormQuestion.objects.get(form_page__form=form, question="Your name")
    QuestionAnswerFactory(
        form_progress=progress, question=name, text_answer="Ada Lovelace"
    )
    upload = FormQuestion.objects.get(form_page__form=form, type="file_upload")
    answer_file = QuestionAnswerFileFactory(
        answer=QuestionAnswerFactory(form_progress=progress, question=upload),
        original_filename="id-scan.png",
    )
    download_url = reverse(
        "admin:freedom_ls_form_engine_questionanswerfile_download",
        args=[answer_file.pk],
    )
    return application, download_url


def test_change_page_shows_the_answers_document(staff_client):
    application, _ = _answered_application()

    response = staff_client.get(reverse(CHANGE, args=[application.pk]))

    assert response.status_code == 200
    content = response.content.decode()
    assert "About you" in content
    assert "Supporting documents" in content
    assert "Ada Lovelace" in content
    assert "id-scan.png" in content
    rows = [row for group in response.context["answer_groups"] for row in group.rows]
    assert [row.is_asked for row in rows if row.answer is None] == [True, True, True]


def test_change_page_summary_links_to_user_and_sitting_and_shows_course_as_text(
    staff_client: Client,
) -> None:
    application, _ = _answered_application()
    assert application.form_progress is not None
    assert application.user is not None

    content = staff_client.get(reverse(CHANGE, args=[application.pk])).content.decode()

    for name, obj in [
        ("freedom_ls_accounts_user_change", application.user),
        ("freedom_ls_form_engine_formprogress_change", application.form_progress),
    ]:
        assert f'href="{reverse(f"admin:{name}", args=[obj.pk])}"' in content
    assert application.course.title in content
    assert "freedom_ls_content_engine/course" not in content


def test_change_page_summary_is_plain_text_for_a_reader_who_cannot_open_the_links(
    mock_site_context,
):
    application, download_url = _answered_application()
    assert application.form_progress is not None
    assert application.user is not None
    staff = UserFactory(is_staff=True)
    staff.user_permissions.add(
        Permission.objects.get(codename="view_courseapplication")
    )
    client = Client()
    client.force_login(staff)

    content = client.get(reverse(CHANGE, args=[application.pk])).content.decode()

    assert application.applicant_email in content
    assert application.course.title in content
    assert str(application.form_progress) in content
    for name, obj in [
        ("freedom_ls_accounts_user_change", application.user),
        ("freedom_ls_form_engine_formprogress_change", application.form_progress),
    ]:
        assert reverse(f"admin:{name}", args=[obj.pk]) not in content
    assert "id-scan.png" in content
    assert download_url not in content


def test_change_page_of_an_application_with_no_form_has_no_answers_section(
    staff_client,
):
    application = CourseApplicationFactory()

    content = staff_client.get(reverse(CHANGE, args=[application.pk])).content.decode()

    assert 'aria-label="Answers"' not in content


def _application_sitting_change_url(application: CourseApplication) -> str:
    assert application.form_progress is not None
    return reverse(
        "admin:freedom_ls_form_engine_formprogress_change",
        args=[application.form_progress.pk],
    )


def test_form_progress_change_page_links_to_its_application(staff_client):
    application, _ = _answered_application()
    content = staff_client.get(
        _application_sitting_change_url(application)
    ).content.decode()

    assert application.course.title in content
    assert f'href="{reverse(CHANGE, args=[application.pk])}"' in content


def test_form_progress_change_page_shows_application_as_text_without_view_permission(
    mock_site_context,
):
    application, _ = _answered_application()
    staff = UserFactory(is_staff=True)
    staff.user_permissions.add(Permission.objects.get(codename="view_formprogress"))
    client = Client()
    client.force_login(staff)

    response = client.get(_application_sitting_change_url(application))

    [(_label, value)] = response.context["summary_rows"]
    assert application.course.title in value
    assert reverse(CHANGE, args=[application.pk]) not in response.content.decode()


def test_state_filter_narrows_the_changelist_to_that_state(
    staff_client: Client,
) -> None:
    approved = CourseApplicationFactory(approved=True)
    CourseApplicationFactory(withdrawn=True)
    CourseApplicationFactory()

    response = staff_client.get(reverse(CHANGELIST), {"state__exact": "approved"})

    assert response.status_code == 200
    assert [row.pk for row in response.context["cl"].result_list] == [approved.pk]


def test_course_filter_returns_only_that_courses_applications(staff_client):
    wanted = CourseApplicationFactory()
    CourseApplicationFactory()

    response = staff_client.get(
        reverse(CHANGELIST), {"course__id__exact": wanted.course.pk}
    )

    assert [row.pk for row in response.context["cl"].result_list] == [wanted.pk]


def test_search_by_last_name_and_course_title(staff_client):
    application = CourseApplicationFactory(
        user=UserFactory(last_name="Zyxwvuts"),
        course=CourseApplicationFactory().course,
    )
    CourseApplicationFactory()

    for term in ("Zyxwvuts", application.course.title):
        response = staff_client.get(reverse(CHANGELIST), {"q": term})
        pks = {row.pk for row in response.context["cl"].result_list}
        assert application.pk in pks


def test_created_date_range_with_only_date_boxes_narrows_the_list(staff_client):
    old = CourseApplicationFactory()
    recent = CourseApplicationFactory()
    CourseApplication.objects.filter(pk=old.pk).update(
        created_at=timezone.now() - timezone.timedelta(days=30)
    )
    day = timezone.localdate(recent.created_at)

    response = staff_client.get(
        reverse(CHANGELIST),
        {"created_at_from_0": day.isoformat(), "created_at_to_0": day.isoformat()},
    )

    assert [row.pk for row in response.context["cl"].result_list] == [recent.pk]


def test_change_page_submitted_time_is_formatted_like_created_at(staff_client):
    application = _submitted()
    application.submitted_at = datetime(2026, 10, 5, 19, 29, 6, 975164, tzinfo=UTC)
    application.save(update_fields=["submitted_at"])

    response = staff_client.get(reverse(CHANGE, args=[application.pk]))

    content = response.content.decode()
    assert "Oct. 5, 2026, 7:29 p.m." in content
    assert "19:29:06.975164" not in content


def test_created_date_range_with_blank_times_shows_no_time_errors(staff_client):
    """A date-only range leaves both time boxes empty, which is not an error."""
    recent = CourseApplicationFactory()
    day = timezone.localdate(recent.created_at).isoformat()

    response = staff_client.get(
        reverse(CHANGELIST), {"created_at_from_0": day, "created_at_to_0": day}
    )

    changelist = response.context["cl"]
    [date_range] = [
        spec
        for spec in changelist.filter_specs
        if isinstance(spec, InclusiveRangeDateTimeFilter)
    ]
    [choice] = date_range.choices(changelist)
    assert (choice["form"].is_bound, choice["form"].errors) == (True, {})


def test_changelist_shows_an_anonymous_applications_email(staff_client):
    application = CourseApplicationFactory(anonymous=True)

    response = staff_client.get(reverse(CHANGELIST))

    assert response.status_code == 200
    assert application.anonymous_applicant.email in response.content.decode()


def test_change_page_shows_an_anonymous_applications_email(staff_client):
    application = CourseApplicationFactory(anonymous=True)

    response = staff_client.get(reverse(CHANGE, args=[application.pk]))

    assert response.status_code == 200
    assert application.anonymous_applicant.email in response.content.decode()


# ---------------------------------------------------------------------------
# Unverified applicants
# ---------------------------------------------------------------------------

APPLICANT_CHANGELIST = (
    "admin:freedom_ls_course_applications_anonymousapplicant_changelist"
)
APPLICANT_ADD = "admin:freedom_ls_course_applications_anonymousapplicant_add"
APPLICANT_DELETE = "admin:freedom_ls_course_applications_anonymousapplicant_delete"
FORM_PROGRESS_CHANGELIST = "admin:freedom_ls_form_engine_formprogress_changelist"
ANSWER_FILE_CHANGELIST = "admin:freedom_ls_form_engine_questionanswerfile_changelist"


def _admin_request(user: User):
    request = RequestFactory().get("/")
    request.user = user
    return request


def test_email_verified_column_is_false_for_an_anonymous_application(
    mock_site_context,
):
    model_admin = CourseApplicationAdmin(CourseApplication, None)

    assert model_admin.is_email_verified(CourseApplicationFactory(anonymous=True)) is (
        False
    )


def test_email_verified_column_is_true_for_a_signed_in_application(
    mock_site_context,
):
    model_admin = CourseApplicationAdmin(CourseApplication, None)

    assert model_admin.is_email_verified(CourseApplicationFactory()) is True


def test_unverified_filter_narrows_to_anonymous_applications(staff_client):
    anonymous = CourseApplicationFactory(anonymous=True)
    CourseApplicationFactory()

    response = staff_client.get(reverse(CHANGELIST), {"email_verified": "unverified"})

    assert [row.pk for row in response.context["cl"].result_list] == [anonymous.pk]


def test_verified_filter_narrows_to_signed_in_applications(staff_client):
    CourseApplicationFactory(anonymous=True)
    verified = CourseApplicationFactory()

    response = staff_client.get(reverse(CHANGELIST), {"email_verified": "verified"})

    assert [row.pk for row in response.context["cl"].result_list] == [verified.pk]


def test_search_by_the_anonymous_email_finds_the_application(staff_client):
    wanted = CourseApplicationFactory(anonymous=True)
    CourseApplicationFactory(anonymous=True)

    response = staff_client.get(
        reverse(CHANGELIST), {"q": wanted.anonymous_applicant.email}
    )

    assert [row.pk for row in response.context["cl"].result_list] == [wanted.pk]


def test_change_page_summary_starts_with_the_unverified_email(staff_client):
    application = CourseApplicationFactory(anonymous=True)

    response = staff_client.get(reverse(CHANGE, args=[application.pk]))

    assert response.context["summary_rows"][0] == (
        "Unverified email",
        application.anonymous_applicant.email,
    )


def test_change_page_summary_of_a_signed_in_application_has_no_unverified_row(
    staff_client,
):
    application = CourseApplicationFactory()

    response = staff_client.get(reverse(CHANGE, args=[application.pk]))

    assert response.context["summary_rows"][0][0] == "Applicant"


def test_changelist_of_ten_anonymous_applications_stays_under_a_query_bound(
    staff_client, django_assert_max_num_queries
):
    for _ in range(10):
        CourseApplicationFactory(anonymous=True)

    with django_assert_max_num_queries(25):
        response = staff_client.get(reverse(CHANGELIST))

    assert response.status_code == 200


@pytest.mark.parametrize(
    ("model", "sitting_of"),
    [
        (FormProgress, lambda row: row),
        (QuestionAnswerFile, lambda row: row.answer.form_progress),
    ],
)
def test_sitting_changelists_fetch_each_anonymous_applicant_with_its_row(
    mock_site_context,
    django_assert_num_queries,
    model: type[Model],
    sitting_of: Callable[[Model], FormProgress],
):
    applications = CourseApplicationFactory.create_batch(3, anonymous_draft=True)
    for application in applications:
        QuestionAnswerFileFactory(answer__form_progress=application.form_progress)
    request = RequestFactory().get("/")
    request.user = UserFactory(superuser=True)

    # Read the rows before anything renders them: rendering caches each relation.
    changelist = admin.site._registry[model].get_changelist_instance(request)
    rows = list(changelist.result_list)

    with django_assert_num_queries(0):
        labels = {applicant_label(sitting_of(row)) for row in rows}
    assert labels == {
        f"Unverified: {application.anonymous_applicant.email}"
        for application in applications
    }


def test_applicant_admin_denies_add(mock_site_context):
    model_admin = AnonymousApplicantAdmin(AnonymousApplicant, None)

    request = _admin_request(UserFactory(superuser=True))

    assert model_admin.has_add_permission(request) is False


def test_applicant_admin_denies_change(mock_site_context):
    model_admin = AnonymousApplicantAdmin(AnonymousApplicant, None)
    applicant = AnonymousApplicantFactory()

    request = _admin_request(UserFactory(superuser=True))

    assert model_admin.has_change_permission(request, applicant) is False


def test_applicant_admin_allows_delete(mock_site_context):
    model_admin = AnonymousApplicantAdmin(AnonymousApplicant, None)
    applicant = AnonymousApplicantFactory()

    request = _admin_request(UserFactory(superuser=True))

    assert model_admin.has_delete_permission(request, applicant) is True


def test_applicant_admin_denies_delete_of_a_claimed_applicant(mock_site_context):
    model_admin = AnonymousApplicantAdmin(AnonymousApplicant, None)
    applicant = AnonymousApplicantFactory(user=UserFactory(), claimed_at=timezone.now())

    request = _admin_request(UserFactory(superuser=True))

    assert model_admin.has_delete_permission(request, applicant) is False


def _claimed(unverified):
    """Hand an unverified application to a user, the way a claim does."""
    user = UserFactory()
    unverified.application.user = user
    unverified.application.save()
    unverified.applicant.user = user
    unverified.applicant.claimed_at = timezone.now()
    unverified.applicant.save()
    unverified.sitting.user = user
    unverified.sitting.save()
    return unverified


def test_deleting_a_claimed_applicant_is_refused(staff_client):
    claimed = _claimed(unverified_application_with_file())
    url = reverse(APPLICANT_DELETE, args=[claimed.applicant.pk])

    response = staff_client.post(url, {"post": "yes"})

    assert response.status_code == 403


def test_deleting_a_claimed_applicant_leaves_the_users_application(staff_client):
    claimed = _claimed(unverified_application_with_file())
    url = reverse(APPLICANT_DELETE, args=[claimed.applicant.pk])

    staff_client.post(url, {"post": "yes"})

    assert CourseApplication.objects.filter(pk=claimed.application.pk).exists()


def test_bulk_delete_with_a_claimed_applicant_deletes_nothing(staff_client):
    unclaimed = unverified_application_with_file()
    claimed = _claimed(unverified_application_with_file())

    staff_client.post(
        reverse(APPLICANT_CHANGELIST),
        {
            "action": "delete_selected",
            "_selected_action": [
                str(unclaimed.applicant.pk),
                str(claimed.applicant.pk),
            ],
            "post": "yes",
        },
    )

    assert (
        CourseApplication.objects.filter(
            pk__in=[unclaimed.application.pk, claimed.application.pk]
        ).count()
        == 2
    )


def test_bulk_delete_confirmation_names_the_claimed_applicant_as_protected(
    staff_client,
):
    claimed = _claimed(unverified_application_with_file())

    response = staff_client.post(
        reverse(APPLICANT_CHANGELIST),
        {"action": "delete_selected", "_selected_action": [str(claimed.applicant.pk)]},
    )

    assert (
        CLAIMED_APPLICANT_PROTECTED.format(applicant=claimed.applicant)
        in response.context["protected"]
    )


def test_deleting_an_applicant_keeps_their_address_out_of_the_admin_log(staff_client):
    unverified = unverified_application_with_file()
    url = reverse(APPLICANT_DELETE, args=[unverified.applicant.pk])

    staff_client.post(url, {"post": "yes"})

    entry = LogEntry.objects.get(object_id=str(unverified.applicant.pk))
    assert unverified.applicant.email not in entry.object_repr


def test_applicant_changelist_searches_by_email(staff_client):
    wanted = AnonymousApplicantFactory(email="findme@example.com")
    AnonymousApplicantFactory()

    response = staff_client.get(reverse(APPLICANT_CHANGELIST), {"q": "findme"})

    assert [row.pk for row in response.context["cl"].result_list] == [wanted.pk]


def test_applicant_admin_is_claimed_column_follows_claimed_at(mock_site_context):
    model_admin = AnonymousApplicantAdmin(AnonymousApplicant, None)
    claimed = AnonymousApplicantFactory(claimed_at=timezone.now())

    assert model_admin.is_claimed(claimed) is True


def test_applicant_admin_is_claimed_column_is_false_before_a_claim(mock_site_context):
    model_admin = AnonymousApplicantAdmin(AnonymousApplicant, None)

    assert model_admin.is_claimed(AnonymousApplicantFactory()) is False


def test_deleting_an_applicant_removes_the_application(staff_client):
    unverified = unverified_application_with_file()
    url = reverse(APPLICANT_DELETE, args=[unverified.applicant.pk])

    response = staff_client.post(url, {"post": "yes"})

    assert response.status_code == 302
    assert not CourseApplication.objects.filter(pk=unverified.application.pk).exists()


def test_deleting_an_applicant_removes_the_sitting_and_its_answers(staff_client):
    unverified = unverified_application_with_file()
    progress_pk = unverified.sitting.pk
    url = reverse(APPLICANT_DELETE, args=[unverified.applicant.pk])

    staff_client.post(url, {"post": "yes"})

    assert not FormProgress.objects.filter(pk=progress_pk).exists()
    assert not QuestionAnswer.objects.filter(form_progress_id=progress_pk).exists()


def test_deleting_an_applicant_removes_the_stored_file(
    staff_client, django_capture_on_commit_callbacks
):
    unverified = unverified_application_with_file()
    answer_file = QuestionAnswerFile.objects.get(
        answer__form_progress=unverified.sitting
    )
    storage, name = answer_file.file.storage, answer_file.file.name
    url = reverse(APPLICANT_DELETE, args=[unverified.applicant.pk])

    with django_capture_on_commit_callbacks(execute=True):
        staff_client.post(url, {"post": "yes"})

    assert not storage.exists(name)


def test_delete_confirmation_page_loads_for_an_applicant_with_an_application(
    staff_client,
):
    unverified = unverified_application_with_file()
    url = reverse(APPLICANT_DELETE, args=[unverified.applicant.pk])

    response = staff_client.get(url)

    assert response.status_code == 200


def test_bulk_delete_removes_both_applicants_applications(staff_client):
    first = unverified_application_with_file()
    second = unverified_application_with_file()

    staff_client.post(
        reverse(APPLICANT_CHANGELIST),
        {
            "action": "delete_selected",
            "_selected_action": [
                str(first.applicant.pk),
                str(second.applicant.pk),
            ],
            "post": "yes",
        },
    )

    assert not CourseApplication.objects.filter(
        pk__in=[first.application.pk, second.application.pk]
    ).exists()


def test_bulk_delete_removes_both_applicants_sittings(staff_client):
    first = unverified_application_with_file()
    second = unverified_application_with_file()
    sitting_pks = [first.sitting.pk, second.sitting.pk]

    staff_client.post(
        reverse(APPLICANT_CHANGELIST),
        {
            "action": "delete_selected",
            "_selected_action": [
                str(first.applicant.pk),
                str(second.applicant.pk),
            ],
            "post": "yes",
        },
    )

    assert not FormProgress.objects.filter(pk__in=sitting_pks).exists()


def test_form_progress_changelist_labels_an_unverified_sitting(staff_client):
    unverified = unverified_application_with_file()

    response = staff_client.get(reverse(FORM_PROGRESS_CHANGELIST))

    assert f"Unverified: {unverified.applicant.email}" in response.content.decode()


def test_form_progress_changelist_of_ten_unverified_sittings_stays_under_a_query_bound(
    staff_client, django_assert_max_num_queries
):
    for _ in range(10):
        unverified_application_with_file()

    with django_assert_max_num_queries(25):
        response = staff_client.get(reverse(FORM_PROGRESS_CHANGELIST))

    assert response.status_code == 200


def test_form_progress_change_page_summary_has_the_unverified_email(staff_client):
    unverified = unverified_application_with_file()

    response = staff_client.get(_application_sitting_change_url(unverified.application))

    assert (
        "Unverified email",
        unverified.applicant.email,
    ) in response.context["summary_rows"]


def test_answer_file_changelist_labels_an_unverified_sitting(staff_client):
    unverified = unverified_application_with_file()

    response = staff_client.get(reverse(ANSWER_FILE_CHANGELIST))

    assert f"Unverified: {unverified.applicant.email}" in response.content.decode()


def test_answer_file_changelist_of_ten_unverified_files_stays_under_a_query_bound(
    staff_client, django_assert_max_num_queries
):
    for _ in range(10):
        unverified_application_with_file()

    with django_assert_max_num_queries(25):
        response = staff_client.get(reverse(ANSWER_FILE_CHANGELIST))

    assert response.status_code == 200


def test_changelist_shows_a_changed_address_as_unverified(staff_client):
    application = CourseApplicationFactory(anonymous=True)
    update_applicant_email(application.anonymous_applicant, "corrected@example.com")

    response = staff_client.get(reverse(CHANGELIST))

    row = response.context["cl"].result_list[0]
    assert (
        row.applicant_email,
        CourseApplicationAdmin(CourseApplication, None).is_email_verified(row),
    ) == ("corrected@example.com", False)


def test_changelist_offers_the_export_action_and_button(staff_client):
    response = staff_client.get(reverse(CHANGELIST))

    assert b"export_admin_action" in response.content
    assert reverse(EXPORT).encode() in response.content


def test_export_honours_the_course_filter(staff_client):
    wanted = CourseApplicationFactory()
    other = CourseApplicationFactory()

    response = staff_client.get(
        reverse(EXPORT), {"course__id__exact": wanted.course.pk}
    )

    body = response.content.decode("utf-8-sig")
    assert wanted.applicant_email in body
    assert other.applicant_email not in body


def test_export_honours_the_state_filter(staff_client: Client) -> None:
    withdrawn = CourseApplicationFactory(withdrawn=True)
    submitted = CourseApplicationFactory()

    response = staff_client.get(reverse(EXPORT), {"state__exact": "withdrawn"})

    body = response.content.decode("utf-8-sig")
    assert withdrawn.applicant_email in body
    assert submitted.applicant_email not in body


def test_export_returns_403_without_any_course_applications_permission(
    mock_site_context,
):
    client = Client()
    client.force_login(UserFactory(staff=True))

    assert client.get(reverse(EXPORT)).status_code == 403


def test_export_omits_a_user_held_application_on_another_site(staff_client, site):
    other_site = SiteFactory()
    with site_context(other_site):
        other = CourseApplicationFactory()

    response = staff_client.get(reverse(EXPORT))

    assert other.applicant_email not in response.content.decode("utf-8-sig")


def test_export_omits_an_anonymous_application_on_another_site(staff_client, site):
    other_site = SiteFactory()
    with site_context(other_site):
        other = CourseApplicationFactory(anonymous=True)

    response = staff_client.get(reverse(EXPORT))

    assert other.applicant_email not in response.content.decode("utf-8-sig")


def test_export_selected_carries_the_question_texts_and_an_answer(staff_client):
    course, form = gated_course_with_form()
    sitting = FormProgressFactory(form=form)
    application = CourseApplicationFactory(course=course, form_progress=sitting)
    question = FormQuestion.objects.get(form_page__form=form, question="Your name")
    QuestionAnswerFactory(
        form_progress=sitting, question=question, text_answer="Ada Lovelace"
    )

    response = staff_client.post(
        reverse(CHANGELIST),
        {
            "action": "export_admin_action",
            "select_across": "1",
            "index": "0",
            "_selected_action": [str(application.pk)],
        },
    )

    body = response.content.decode("utf-8-sig")
    assert "Your name" in body
    assert "Ada Lovelace" in body


def test_a_view_only_user_sees_on_the_change_page_the_answers_the_export_writes(
    mock_site_context,
):
    course, form = gated_course_with_form()
    sitting = FormProgressFactory(form=form)
    application = CourseApplicationFactory(course=course, form_progress=sitting)
    question = FormQuestion.objects.get(form_page__form=form, question="Your name")
    QuestionAnswerFactory(
        form_progress=sitting, question=question, text_answer="Ada Lovelace"
    )
    viewer = UserFactory(staff=True)
    viewer.user_permissions.add(
        Permission.objects.get(
            content_type__app_label="freedom_ls_course_applications",
            codename="view_courseapplication",
        )
    )
    client = Client()
    client.force_login(viewer)

    response = client.get(reverse(CHANGE, args=[application.pk]))

    assert "Ada Lovelace" in response.content.decode()


def test_applicant_course_filter_returns_only_that_courses_applicants(
    staff_client: Client,
) -> None:
    wanted = AnonymousApplicantFactory()
    AnonymousApplicantFactory()

    response = staff_client.get(
        reverse(APPLICANT_CHANGELIST), {"course__id__exact": wanted.course.pk}
    )

    assert response.status_code == 200
    assert [row.pk for row in response.context["cl"].result_list] == [wanted.pk]


FORCE_DELETE_USERS = "admin:freedom_ls_accounts_user_force_delete"


def _unclaimed_for(email: str) -> UnverifiedApplication:
    unverified = unverified_application_with_file()
    unverified.applicant.email = email
    unverified.applicant.save()
    return unverified


def _force_delete_url(user: User) -> str:
    return f"{reverse(FORCE_DELETE_USERS)}?ids={user.pk}"


def test_force_delete_page_lists_the_unclaimed_applicant_with_its_count(
    staff_client: Client,
) -> None:
    user = UserFactory(email="ada@example.com")
    _unclaimed_for("ada@example.com")

    response = staff_client.get(_force_delete_url(user))

    assert response.context["plan"].unlinked_counts() == {"anonymous applicants": 1}
    assert 'id="found-by-email"' in response.content.decode()


def test_force_delete_erases_the_unclaimed_applicant_application_and_sitting(
    staff_client: Client,
) -> None:
    user = UserFactory(email="ada@example.com")
    unverified = _unclaimed_for("ada@example.com")

    staff_client.post(
        _force_delete_url(user), {"ids": str(user.pk), "reason": "Erasure requested"}
    )

    assert not AnonymousApplicant.objects.filter(pk=unverified.applicant.pk).exists()
    assert not CourseApplication.objects.filter(pk=unverified.application.pk).exists()
    assert not FormProgress.objects.filter(pk=unverified.sitting.pk).exists()


def test_force_delete_counts_a_claimed_applicant_of_the_address_through_the_cascade(
    staff_client: Client,
) -> None:
    user = UserFactory(email="ada@example.com")
    claimed = _claimed(unverified_application_with_file())
    claimed.applicant.user = user
    claimed.applicant.email = "ada@example.com"
    claimed.applicant.save()

    response = staff_client.get(_force_delete_url(user))

    plan = response.context["plan"]
    assert plan.counts()["anonymous applicants"] == 1
    assert plan.unlinked == {}
    assert 'id="found-by-email"' not in response.content.decode()


def test_an_applicant_delete_stores_no_name_or_email_in_the_entry(staff_client):
    applicant = AnonymousApplicantFactory(
        email="erase.me@example.com", first_name="Zelda", last_name="Quimby"
    )

    staff_client.post(reverse(APPLICANT_DELETE, args=[applicant.pk]), {"post": "yes"})

    entry = AuditLogEntry.objects.get(action="record.deleted")
    stored = f"{entry.target_label} {entry.details} {entry.subjects}"
    assert entry.target_label == "Anonymous applicant"
    assert not any(personal in stored for personal in ("erase.me", "Zelda", "Quimby"))
