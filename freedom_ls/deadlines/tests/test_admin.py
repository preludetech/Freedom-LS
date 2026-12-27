from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from lxml import html

from django.contrib import admin
from django.contrib.admin.widgets import AutocompleteSelect
from django.contrib.sites.models import Site
from django.db import connection
from django.forms import Select
from django.http import HttpResponse
from django.test import Client, RequestFactory
from django.test.utils import CaptureQueriesContext
from django.urls import NoReverseMatch, reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.writer import subject_key
from freedom_ls.content_engine.factories import (
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    Topic,
)
from freedom_ls.content_engine.tests.helpers import collection_item_for
from freedom_ls.deadlines.admin import (
    CohortCourseRegistrationDeadlineConfigAdmin,
    CoursePauseInline,
    DeadlineExtensionInline,
    LearnerCourseRegistrationDeadlineConfigAdmin,
    ReadOnlyInline,
    _policy_value_text,
)
from freedom_ls.deadlines.factories import (
    CohortCourseRegistrationDeadlineConfigFactory,
    CohortDeadlineConfigFactory,
    CourseDeadlineConfigFactory,
    CoursePauseFactory,
    DeadlineExtensionFactory,
    LearnerCourseRegistrationDeadlineConfigFactory,
    LearnerDeadlineOverrideFactory,
    OrganisationDeadlineConfigFactory,
    SiteDeadlineConfigFactory,
)
from freedom_ls.deadlines.models import (
    CONFIG_FIELDS,
    CohortCourseRegistrationDeadlineConfig,
    CourseDeadlineConfig,
    CoursePause,
    DeadlineExtension,
    DeadlineKind,
    LearnerCourseRegistrationDeadlineConfig,
    LearnerDeadlineOverride,
    SiteDeadlineConfig,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    LearnerCourseRegistrationFactory,
)
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.site_aware_models.factories import (
    SiteAwareFactory,
    SiteTimeZoneConfigFactory,
)
from freedom_ls.site_aware_models.tests.site_context import site_context
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.retire import retire


def _queries_on(captured: CaptureQueriesContext, table: str) -> int:
    return sum(1 for query in captured.captured_queries if table in query["sql"])


def _hooks(client: Client, record: CourseProgress, testid: str, **data: str) -> list:
    """The elements of the record's admin page carrying the hook and `data-*` values."""
    return _elements(_progress_page(client, record), testid, **data)


def _elements(response: HttpResponse, testid: str, **data: str) -> list:
    """The elements of a rendered page carrying the hook and `data-*` values."""
    page = html.fromstring(response.content)
    conditions = "".join(
        f"[@data-{name.replace('_', '-')}='{value}']" for name, value in data.items()
    )
    found: list = page.xpath(f"//*[@data-testid='{testid}']{conditions}")
    return found


PROGRESS_CHANGE_URL_NAME = "admin:freedom_ls_learner_progress_courseprogress_change"


def _record_with_item() -> tuple[CourseProgress, ContentCollectionItem]:
    course: Course = CourseFactory()
    topic = TopicFactory(title="Reading")
    course.items.create(child=topic, order=0)
    record: CourseProgress = CourseProgressFactory(course=course)
    return record, collection_item_for(course, topic)


def _progress_page(client: Client, record: CourseProgress):
    return client.get(reverse(PROGRESS_CHANGE_URL_NAME, args=[record.pk]))


@pytest.mark.django_db
def test_effective_deadlines_lists_items_sources_and_the_time_limit_end(
    staff_client, mock_site_context
) -> None:
    SiteTimeZoneConfigFactory(time_zone="Africa/Johannesburg")
    record, item = _record_with_item()
    Course.objects.filter(pk=record.course_id).update(time_limit_days=30)
    LearnerDeadlineOverrideFactory(
        course_progress=record,
        collection_item=item,
        kind=DeadlineKind.FIXED,
        due_date="2026-03-14",
        due_time="17:00",
        due_days_after_registration=None,
    )

    [item_line] = _hooks(staff_client, record, "effective-deadline", target="item")
    [limit_line] = _hooks(
        staff_client, record, "effective-deadline", target="time_limit"
    )
    assert item_line.get("data-source") == "learner"
    assert "Reading" in item_line.text_content()
    assert "14 Mar 2026, 17:00 SAST" in item_line.text_content()
    assert limit_line.get("data-source") == "content"


@pytest.mark.django_db
def test_effective_deadlines_still_lists_a_deadline_on_a_retired_collection_item(
    staff_client: Client, mock_site_context: object
) -> None:
    record, item = _record_with_item()
    LearnerDeadlineOverrideFactory(
        course_progress=record,
        collection_item=item,
        kind=DeadlineKind.FIXED,
        due_date="2026-03-14",
        due_time="17:00",
        due_days_after_registration=None,
    )
    retire(Topic.objects.get(pk=item.child_id))

    [line] = _hooks(staff_client, record, "effective-deadline", target="item")
    assert "14 Mar 2026, 17:00" in line.text_content()


@pytest.mark.django_db
def test_effective_deadlines_escapes_an_author_title(
    staff_client, mock_site_context
) -> None:
    record, item = _record_with_item()
    assert item.child is not None
    type(item.child).objects.filter(pk=item.child.pk).update(
        title="<script>alert(1)</script>"
    )
    item.due_days_after_registration = 5
    item.save()

    body = _progress_page(staff_client, record).content.decode()

    assert "<script>alert(1)</script>" not in body
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in body


def _progress_page_query_count(client: Client, record: CourseProgress) -> int:
    with CaptureQueriesContext(connection) as queries:
        response = _progress_page(client, record)
    assert response.status_code == 200
    return len(queries)


SITE_CONFIG_ADD = "admin:freedom_ls_deadlines_sitedeadlineconfig_add"
COURSE_CONFIG_ADD = "admin:freedom_ls_deadlines_coursedeadlineconfig_add"
INHERIT_POST = {
    "mark_overdue": "inherit",
    "close_items": "inherit",
    "end_course_access": "inherit",
    "notify_educators": "inherit",
    "grace_window": "",
    "after_access_ended": "inherit",
    "learners_may_pause": "inherit",
    "max_pauses": "",
    "max_pause_days": "",
    "reminder_days_before": "",
}


@pytest.mark.django_db
def test_site_config_add_with_every_select_at_inherit_stores_inherit_and_none(
    staff_client, mock_site_context
) -> None:
    response = staff_client.post(reverse(SITE_CONFIG_ADD), INHERIT_POST)

    row = SiteDeadlineConfig.objects.get()
    assert response.status_code == 302
    assert row.close_items == "inherit"
    assert row.grace_window is None
    assert (row.max_pauses, row.max_pause_days) == (None, None)
    assert row.reminder_days_before is None


@pytest.mark.django_db
def test_second_site_config_post_is_a_form_error_and_creates_no_row(
    staff_client, mock_site_context
) -> None:
    SiteDeadlineConfigFactory()

    response = staff_client.post(reverse(SITE_CONFIG_ADD), INHERIT_POST)

    assert response.status_code == 200
    assert response.context["adminform"].form.non_field_errors()
    assert SiteDeadlineConfig.objects.count() == 1


@pytest.mark.django_db
def test_course_config_post_for_another_sites_course_is_refused(
    staff_client, mock_site_context
) -> None:
    other_site = SiteFactory()
    with site_context(other_site):
        foreign_course = CourseFactory()

    response = staff_client.post(
        reverse(COURSE_CONFIG_ADD), {**INHERIT_POST, "course": str(foreign_course.pk)}
    )

    assert response.status_code == 200
    assert response.context["adminform"].form.errors["course"]
    assert CourseDeadlineConfig.objects.count() == 0


@pytest.mark.django_db
def test_the_course_progress_page_lists_each_setting_with_its_value_and_layer(
    staff_client, mock_site_context
) -> None:
    record, _ = _record_with_item()
    CourseDeadlineConfigFactory(
        course=record.course,
        close_items="on",
        reminder_days_before=[5, 2],
        max_pauses=2,
        max_pause_days=0,
    )

    elements = _hooks(staff_client, record, "deadline-policy-line")

    lines = {
        line.get("data-setting"): (line.get("data-value"), line.get("data-layer"))
        for line in elements
    }
    assert set(lines) == set(CONFIG_FIELDS)
    assert lines["close_items"] == ("On", "course")
    assert lines["mark_overdue"] == ("On", "settings")
    assert lines["reminder_days_before"] == ("5, 2", "course")
    assert lines["learners_may_pause"] == ("Off", "settings")
    assert lines["max_pauses"] == ("2", "course")
    assert lines["max_pause_days"] == ("No limit", "course")
    assert [
        line.get("data-setting")
        for line in elements
        if line.text_content().startswith(f"{line.get('data-setting')}:")
    ] == []


@pytest.mark.django_db
def test_the_course_progress_page_shows_when_access_ends(
    staff_client, mock_site_context
) -> None:
    SiteTimeZoneConfigFactory(time_zone="Africa/Johannesburg")
    record, _ = _record_with_item()
    Course.objects.filter(pk=record.course_id).update(time_limit_days=30)
    CourseDeadlineConfigFactory(course=record.course, end_course_access="on")

    [line] = _hooks(staff_client, record, "deadline-policy-access-ends")
    assert "SAST" in line.text_content()


@pytest.mark.django_db
def test_the_course_progress_page_has_no_access_end_line_when_access_does_not_end(
    staff_client, mock_site_context
) -> None:
    record, _ = _record_with_item()
    Course.objects.filter(pk=record.course_id).update(time_limit_days=30)

    assert _hooks(staff_client, record, "deadline-policy-access-ends") == []


@pytest.mark.django_db
@pytest.mark.parametrize(
    "model_name",
    [
        "sitedeadlineconfig",
        "organisationdeadlineconfig",
        "coursedeadlineconfig",
        "cohortdeadlineconfig",
        "cohortcourseregistrationdeadlineconfig",
        "learnercourseregistrationdeadlineconfig",
    ],
)
def test_a_negative_grace_window_is_a_field_error_on_every_config_admin(
    staff_client, mock_site_context, model_name
) -> None:
    """A negative grace window used to surface only as the raw constraint name."""
    url = reverse(f"admin:freedom_ls_deadlines_{model_name}_add")

    response = staff_client.post(url, {**INHERIT_POST, "grace_window": "-1 00:00:00"})

    assert response.status_code == 200
    assert response.context["adminform"].form.has_error(
        "grace_window", code="negative_grace_window"
    )


@pytest.mark.django_db
def test_effective_deadlines_marks_a_shifted_deadline_with_the_days_it_moved(
    staff_client, mock_site_context
) -> None:
    SiteTimeZoneConfigFactory(time_zone="Africa/Johannesburg")
    record, item = _record_with_item()
    item.due_date = date(2026, 3, 14)
    item.save()
    CoursePauseFactory(
        course_progress=record,
        started_at=timezone.now() - timedelta(days=2, hours=1),
        ended_at=timezone.now() - timedelta(hours=1),
    )

    [line] = _hooks(staff_client, record, "effective-deadline")
    assert "+3 days" in line.text_content()


@pytest.mark.django_db
def test_effective_deadlines_writes_a_one_day_shift_in_the_singular(
    staff_client, mock_site_context
) -> None:
    record, item = _record_with_item()
    item.due_date = date(2026, 3, 14)
    item.save()
    CoursePauseFactory(
        course_progress=record,
        started_at=timezone.now() - timedelta(hours=23),
        ended_at=timezone.now() - timedelta(hours=1),
    )

    [line] = _hooks(staff_client, record, "effective-deadline")
    assert "+1 day" in line.text_content()
    assert "+1 days" not in line.text_content()


@pytest.mark.django_db
def test_the_paused_line_names_the_start_in_the_site_zone_and_the_planned_resume(
    staff_client, mock_site_context
) -> None:
    SiteTimeZoneConfigFactory(time_zone="Africa/Johannesburg")
    record, _ = _record_with_item()
    CoursePauseFactory(
        course_progress=record,
        started_at=datetime(2026, 11, 10, 23, 34, tzinfo=UTC),
        planned_resume_on=date(2999, 1, 5),
    )

    [line] = _hooks(staff_client, record, "paused-line")

    # The database returns the start in UTC, where it is still the 10th.
    assert "11 Nov 2026, 01:34 SAST" in line.text_content()
    assert line.get("data-planned-resume") == "2999-01-05"
    assert "5 Jan 2999" in line.text_content()


def _record_with_pauses(count: int) -> CourseProgress:
    record: CourseProgress = CourseProgressFactory()
    start = timezone.now() - timedelta(days=count * 3)
    for index in range(count):
        CoursePauseFactory(
            course_progress=record,
            started_at=start + timedelta(days=index * 3),
            ended_at=start + timedelta(days=index * 3 + 1),
            started_by=UserFactory(),
            ended_by=UserFactory(),
        )
    return record


@pytest.mark.django_db
def test_the_pause_inline_query_count_does_not_grow_with_pauses(
    staff_client, mock_site_context
) -> None:
    few = _record_with_pauses(1)
    many = _record_with_pauses(8)
    # The first render fills the content type cache, which would count against `many`.
    _progress_page_query_count(staff_client, few)

    assert _progress_page_query_count(staff_client, many) == _progress_page_query_count(
        staff_client, few
    )


@pytest.mark.django_db
def test_the_pause_changelist_stays_under_a_query_bound_for_many_rows(
    staff_client, mock_site_context, django_assert_max_num_queries
) -> None:
    for _ in range(12):
        CoursePauseFactory(started_by=UserFactory())
    url = reverse("admin:freedom_ls_deadlines_coursepause_changelist")

    with django_assert_max_num_queries(25):
        response = staff_client.get(url)

    assert response.status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("state", "expected"), [("paused", ["open"]), ("ended", ["ended"])]
)
def test_the_pause_changelist_filters_by_state(
    staff_client, mock_site_context, state, expected
) -> None:
    CoursePauseFactory(reason="open")
    CoursePauseFactory(reason="ended", ended_at=timezone.now())
    url = reverse("admin:freedom_ls_deadlines_coursepause_changelist")

    response = staff_client.get(url, {"state": state})

    assert [p.reason for p in response.context["cl"].result_list] == expected


@pytest.mark.django_db
def test_the_pause_admin_allows_no_add_or_delete(
    staff_client, mock_site_context
) -> None:
    pause: CoursePause = CoursePauseFactory()

    add = staff_client.get(reverse("admin:freedom_ls_deadlines_coursepause_add"))
    delete = staff_client.post(
        reverse("admin:freedom_ls_deadlines_coursepause_delete", args=[pause.pk]),
        {"post": "yes"},
    )

    assert (add.status_code, delete.status_code) == (403, 403)


@pytest.mark.django_db
def test_an_open_pause_page_offers_resume(staff_client, mock_site_context) -> None:
    pause: CoursePause = CoursePauseFactory()

    response = staff_client.get(
        reverse("admin:freedom_ls_deadlines_coursepause_change", args=[pause.pk])
    )

    assert [a["title"] for a in response.context["actions_detail"]] == ["Resume course"]


@pytest.mark.django_db
def test_an_ended_pause_page_offers_no_resume(staff_client, mock_site_context) -> None:
    pause: CoursePause = CoursePauseFactory(ended_at=timezone.now())

    response = staff_client.get(
        reverse("admin:freedom_ls_deadlines_coursepause_change", args=[pause.pk])
    )

    assert response.context["actions_detail"] == []


@pytest.mark.django_db
def test_the_pause_page_stays_read_only(staff_client, mock_site_context) -> None:
    pause: CoursePause = CoursePauseFactory()

    response = staff_client.post(
        reverse("admin:freedom_ls_deadlines_coursepause_change", args=[pause.pk]),
        {"reason": "Edited by hand."},
    )

    pause.refresh_from_db()
    assert response.status_code == 403
    assert pause.reason == "Learner on leave."


@pytest.mark.django_db
def test_effective_deadlines_marks_an_extended_deadline_with_the_days_added(
    staff_client, mock_site_context
) -> None:
    record, item = _record_with_item()
    item.due_date = date(2026, 3, 14)
    item.save()
    DeadlineExtensionFactory(
        course_progress=record,
        target_kind="collection_item",
        collection_item=item,
        days=5,
    )

    [line] = _hooks(staff_client, record, "effective-deadline")
    assert "+5 days" in line.text_content()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("state", "expected"), [("active", ["kept"]), ("revoked", ["taken back"])]
)
def test_the_extension_changelist_filters_by_state(
    staff_client, mock_site_context, state, expected
) -> None:
    DeadlineExtensionFactory(reason="kept")
    DeadlineExtensionFactory(reason="taken back", revoked_at=timezone.now())
    url = reverse("admin:freedom_ls_deadlines_deadlineextension_changelist")

    response = staff_client.get(url, {"state": state})

    assert [e.reason for e in response.context["cl"].result_list] == expected


@pytest.mark.django_db
def test_the_extension_changelist_stays_under_a_query_bound_for_many_rows(
    staff_client, mock_site_context, django_assert_max_num_queries
) -> None:
    for _ in range(12):
        DeadlineExtensionFactory(set_by=UserFactory())
    url = reverse("admin:freedom_ls_deadlines_deadlineextension_changelist")

    with django_assert_max_num_queries(25):
        response = staff_client.get(url)

    assert response.status_code == 200


@pytest.mark.django_db
def test_the_extension_admin_allows_no_add_or_delete(
    staff_client, mock_site_context
) -> None:
    extension: DeadlineExtension = DeadlineExtensionFactory()

    add = staff_client.get(reverse("admin:freedom_ls_deadlines_deadlineextension_add"))
    delete = staff_client.post(
        reverse(
            "admin:freedom_ls_deadlines_deadlineextension_delete", args=[extension.pk]
        ),
        {"post": "yes"},
    )

    assert (add.status_code, delete.status_code) == (403, 403)


@pytest.mark.parametrize(
    ("field", "value", "text"),
    [
        ("max_pauses", 0, "No limit"),
        ("max_pauses", 3, "3"),
        ("learners_may_pause", True, "On"),
        ("learners_may_pause", False, "Off"),
    ],
)
def test_policy_value_text_renders_a_zero_limit_as_no_limit(field, value, text) -> None:
    assert _policy_value_text(field, value) == text


@pytest.mark.django_db
def test_the_progress_page_resolves_deadlines_once_per_record_instance(
    staff_client, mock_site_context
) -> None:
    record, _ = _record_with_item()
    CoursePauseFactory(course_progress=record)

    with CaptureQueriesContext(connection) as captured:
        _progress_page(staff_client, record)

    # The read-only fields are rendered several times from two record instances, and each
    # instance resolves the deadlines once.
    assert _queries_on(captured, CoursePause._meta.db_table) == 2
    assert _queries_on(captured, DeadlineExtension._meta.db_table) == 2


@pytest.mark.django_db
def test_a_progress_page_for_a_malformed_id_redirects_rather_than_failing(
    staff_client, mock_site_context
) -> None:
    response = staff_client.get(reverse(PROGRESS_CHANGE_URL_NAME, args=["not-a-uuid"]))

    assert response.status_code == 302


@pytest.mark.django_db
def test_the_course_progress_page_shows_pauses_and_extensions_read_only(
    staff_client: Client, mock_site_context: Site
) -> None:
    record, _ = _record_with_item()
    CoursePauseFactory(course_progress=record, reason="Medical leave")
    DeadlineExtensionFactory(
        course_progress=record,
        reason="Was ill",
        revoked_at=timezone.now(),
        revoked_by=UserFactory(),
        revoked_reason="Granted by mistake",
    )

    response = _progress_page(staff_client, record)

    assert response.status_code == 200
    body = response.content.decode()
    assert "Medical leave" in body
    assert "Was ill" in body
    assert "Granted by mistake" in body
    [paused_line] = _elements(response, "paused-line")
    assert paused_line.get("data-planned-resume") is None
    assert len(_elements(response, "no-effective-deadlines")) == 1
    assert _elements(response, "effective-deadline") == []
    inlines = {
        inline.opts.model for inline in response.context["inline_admin_formsets"]
    }
    assert {CoursePause, DeadlineExtension} <= set(inlines)
    assert LearnerDeadlineOverride not in inlines
    assert response.context["actions_detail"] == []


@pytest.mark.parametrize("action", ["pause", "resume", "extend"])
def test_the_course_progress_admin_has_no_pause_resume_or_extend_url(
    action: str,
) -> None:
    with pytest.raises(NoReverseMatch):
        reverse(
            f"admin:freedom_ls_learner_progress_courseprogress_{action}",
            args=["00000000-0000-0000-0000-000000000000"],
        )


# Asked of the inline itself: the progress page is read-only, so it reports every inline
# permission as refused whatever the inline says.
@pytest.mark.django_db
@pytest.mark.parametrize("inline_class", [CoursePauseInline, DeadlineExtensionInline])
def test_the_deadline_inlines_deny_add_change_and_delete(
    rf: RequestFactory, inline_class: type[ReadOnlyInline], mock_site_context: Site
) -> None:
    request = rf.get("/")
    request.user = UserFactory(superuser=True)

    inline = inline_class(CourseProgress, admin.site)

    assert (
        inline.has_add_permission(request),
        inline.has_change_permission(request),
        inline.has_delete_permission(request),
    ) == (False, False, False)


SUBJECT_FIRST_CASES = [
    ("organisationdeadlineconfig", "organisation"),
    ("coursedeadlineconfig", "course"),
    ("cohortdeadlineconfig", "cohort"),
    ("cohortcourseregistrationdeadlineconfig", "cohort_registration"),
]


@pytest.mark.django_db
@pytest.mark.parametrize(("model_name", "subject"), SUBJECT_FIRST_CASES)
def test_the_config_add_form_shows_the_subject_field_first_and_no_site_field(
    staff_client: Client, mock_site_context: Site, model_name: str, subject: str
) -> None:
    response = staff_client.get(reverse(f"admin:freedom_ls_deadlines_{model_name}_add"))

    form = response.context["adminform"].form
    fields = list(form.fields)
    assert fields[0] == subject
    assert "site" not in fields
    widget = form.fields[subject].widget.widget
    assert isinstance(widget, Select)
    # Organisations are searched; the other subjects are picked from a plain list.
    assert isinstance(widget, AutocompleteSelect) is (subject == "organisation")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("model_name", "subject", "factory"),
    [
        (
            "organisationdeadlineconfig",
            "organisation",
            OrganisationDeadlineConfigFactory,
        ),
        ("coursedeadlineconfig", "course", CourseDeadlineConfigFactory),
        ("cohortdeadlineconfig", "cohort", CohortDeadlineConfigFactory),
        (
            "cohortcourseregistrationdeadlineconfig",
            "cohort_registration",
            CohortCourseRegistrationDeadlineConfigFactory,
        ),
    ],
)
def test_the_config_change_form_shows_the_subject_field_first(
    staff_client: Client,
    mock_site_context: Site,
    model_name: str,
    subject: str,
    factory: type,
) -> None:
    config = factory()

    response = staff_client.get(
        reverse(f"admin:freedom_ls_deadlines_{model_name}_change", args=[config.pk])
    )

    assert next(iter(response.context["adminform"].form.fields)) == subject


def _page_query_count(client: Client, url: str) -> int:
    """Queries one GET of the page runs, after a warm-up request has filled the
    per-process caches the admin reads."""
    client.get(url)
    with CaptureQueriesContext(connection) as queries:
        client.get(url)
    return len(queries.captured_queries)


@pytest.mark.django_db
def test_the_cohort_registration_picker_query_count_does_not_grow_with_registrations(
    staff_client: Client, mock_site_context: Site
) -> None:
    url = reverse(
        "admin:freedom_ls_deadlines_cohortcourseregistrationdeadlineconfig_add"
    )
    CohortCourseRegistrationFactory.create_batch(2)
    few = _page_query_count(staff_client, url)
    CohortCourseRegistrationFactory.create_batch(10)

    many = _page_query_count(staff_client, url)

    assert many == few


@pytest.mark.django_db
def test_the_learner_registration_config_saves_for_the_typed_email_and_course(
    staff_client: Client, mock_site_context: Site
) -> None:
    registration = LearnerCourseRegistrationFactory()
    url = reverse(
        "admin:freedom_ls_deadlines_learnercourseregistrationdeadlineconfig_add"
    )

    response = staff_client.post(
        url,
        {
            **INHERIT_POST,
            "learner_email": registration.learner.user.email.upper(),
            "course": str(registration.course.pk),
        },
    )

    assert response.status_code == 302
    config = LearnerCourseRegistrationDeadlineConfig.objects.get()
    assert config.learner_registration == registration


@pytest.mark.django_db
def test_course_config_post_saves_the_course_with_blank_days_as_none(
    staff_client: Client, mock_site_context: Site
) -> None:
    course = CourseFactory()

    response = staff_client.post(
        reverse(COURSE_CONFIG_ADD), {**INHERIT_POST, "course": str(course.pk)}
    )

    assert response.status_code == 302
    row = CourseDeadlineConfig.objects.get()
    assert row.course == course
    # None inherits; an empty list would switch the early reminders off.
    assert row.reminder_days_before is None


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("factory", "admin_url_name"),
    [
        (CoursePauseFactory, "admin:freedom_ls_deadlines_coursepause_changelist"),
        (
            DeadlineExtensionFactory,
            "admin:freedom_ls_deadlines_deadlineextension_changelist",
        ),
    ],
)
def test_the_changelist_filters_to_the_rows_of_one_course(
    staff_client: Client,
    mock_site_context: Site,
    factory: type[SiteAwareFactory],
    admin_url_name: str,
) -> None:
    wanted = factory()
    factory()

    response = staff_client.get(
        reverse(admin_url_name),
        {"course_progress__course__id__exact": wanted.course_progress.course_id},
    )

    assert response.status_code == 200
    assert [row.pk for row in response.context["cl"].result_list] == [wanted.pk]


@pytest.mark.django_db
def test_a_cohort_config_edit_writes_an_entry_under_the_cohort_and_its_organisation(
    staff_client: Client, mock_site_context: Site
) -> None:
    config = CohortDeadlineConfigFactory()

    staff_client.post(
        reverse(
            "admin:freedom_ls_deadlines_cohortdeadlineconfig_change", args=[config.pk]
        ),
        {**INHERIT_POST, "cohort": str(config.cohort.pk), "close_items": "on"},
    )

    entry = AuditLogEntry.objects.get(action="record.changed")
    assert (entry.organisation, entry.subjects) == (
        config.cohort.organisation,
        [subject_key(config), subject_key(config.cohort)],
    )


@pytest.mark.django_db
def test_a_cohort_registration_config_entry_belongs_to_the_registrations_cohort(
    mock_site_context: Site,
) -> None:
    config = CohortCourseRegistrationDeadlineConfigFactory()
    cohort = config.cohort_registration.cohort
    model_admin = CohortCourseRegistrationDeadlineConfigAdmin(
        CohortCourseRegistrationDeadlineConfig, admin.site
    )

    assert (
        model_admin.audit_organisation(config),
        list(model_admin.audit_subjects(config)),
    ) == (cohort.organisation, [cohort])


@pytest.mark.django_db
def test_a_learner_registration_config_entry_belongs_to_the_learner(
    mock_site_context: Site,
) -> None:
    config = LearnerCourseRegistrationDeadlineConfigFactory()
    learner = config.learner_registration.learner
    model_admin = LearnerCourseRegistrationDeadlineConfigAdmin(
        LearnerCourseRegistrationDeadlineConfig, admin.site
    )

    assert (
        model_admin.audit_organisation(config),
        list(model_admin.audit_subjects(config)),
    ) == (learner.organisation, [learner])


@pytest.mark.django_db
def test_a_learner_config_entry_names_the_learner_without_their_email(
    mock_site_context,
):
    config = LearnerCourseRegistrationDeadlineConfigFactory(
        learner_registration__learner__user__first_name="Ann",
        learner_registration__learner__user__last_name="Lee",
    )
    model_admin = LearnerCourseRegistrationDeadlineConfigAdmin(
        LearnerCourseRegistrationDeadlineConfig, admin.site
    )

    label = model_admin.audit_target_label(config)

    registration = config.learner_registration
    assert "Ann Lee" in label
    assert registration.course.title in label
    assert registration.learner.user.email not in label


@pytest.mark.django_db
def test_the_organisation_autocomplete_answers(
    mock_site_context: Site, staff_client: Client
) -> None:
    organisation = OrganisationFactory(name="Acme")

    response = staff_client.get(
        reverse("admin:autocomplete"),
        {
            "term": "Acm",
            "app_label": "freedom_ls_deadlines",
            "model_name": "organisationdeadlineconfig",
            "field_name": "organisation",
        },
    )

    assert response.status_code == 200
    assert [row["id"] for row in response.json()["results"]] == [str(organisation.pk)]
