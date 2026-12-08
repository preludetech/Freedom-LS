"""The progress admins render against the record-keyed models.

Every field name in a ModelAdmin is a string, so a stale one is a FieldError at
import or a 500 on the page -- never a type error. `CourseFormAttempt` reads
most of its columns through `form_progress`, which makes those paths
particularly easy to break from the form_engine side without noticing.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from django.contrib import admin
from django.contrib.auth.models import Permission
from django.contrib.sites.models import Site
from django.db.models import Model
from django.test import Client, RequestFactory
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.form_engine.factories import FormProgressFactory
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_progress.admin import (
    AutoExitAdmin,
    CourseProgressFormAttemptInline,
    CourseProgressItemInline,
    CourseProgressTopicInline,
    quiz_result,
)
from freedom_ls.learner_progress.factories import (
    AutoExitFactory,
    CourseFormAttemptFactory,
    CourseProgressFactory,
    ExtraAttemptEntryFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import (
    AutoExit,
    CourseFormAttempt,
    CourseProgress,
    ExtraAttemptEntry,
    TopicProgress,
)

pytestmark = pytest.mark.django_db

CHANGELIST_URL_NAMES = [
    "admin:freedom_ls_learner_progress_courseprogress_changelist",
    "admin:freedom_ls_learner_progress_topicprogress_changelist",
    "admin:freedom_ls_learner_progress_courseformattempt_changelist",
]


@pytest.fixture
def superuser_client(mock_site_context):
    client = Client()
    client.force_login(UserFactory(superuser=True))
    return client


@pytest.fixture
def progress_rows(mock_site_context):
    TopicProgressFactory()
    CourseProgressFactory()
    CourseFormAttemptFactory()


@pytest.mark.parametrize("url_name", CHANGELIST_URL_NAMES)
def test_changelist_search_resolves_its_field_paths(
    superuser_client, progress_rows, url_name
):
    """A search_fields path that no longer exists raises rather than filtering."""
    response = superuser_client.get(reverse(url_name), {"q": "nobody@example.com"})

    assert response.status_code == 200


def test_course_progress_status_filter_separates_the_three_states(superuser_client):
    completed = CourseProgressFactory(
        started_at=timezone.now(), completed_time=timezone.now()
    )
    in_progress = CourseProgressFactory(started_at=timezone.now())
    never_opened = CourseProgressFactory(started_at=None)
    url = reverse("admin:freedom_ls_learner_progress_courseprogress_changelist")

    def visible(status: str) -> list:
        response = superuser_client.get(url, {"status": status})
        return [row.pk for row in response.context["cl"].result_list]

    assert visible("complete") == [completed.pk]
    assert visible("not_started") == [never_opened.pk]
    assert set(visible("incomplete")) == {in_progress.pk, never_opened.pk}


def test_course_progress_run_state_filter_returns_each_side(
    superuser_client: Client,
) -> None:
    earlier = CourseProgressFactory(learner_registration__superseded_at=timezone.now())
    current = CourseProgressFactory()
    url = reverse("admin:freedom_ls_learner_progress_courseprogress_changelist")

    def visible(run_state: str) -> list:
        response = superuser_client.get(url, {"run_state": run_state})
        assert response.status_code == 200
        return [row.pk for row in response.context["cl"].result_list]

    assert visible("earlier") == [earlier.pk]
    assert visible("current") == [current.pk]


def test_course_progress_change_page_carries_the_item_panels(superuser_client):
    """The topics and form attempts behind one record, on the record's page."""
    record = CourseProgressFactory()
    topic_record = TopicProgressFactory(course_progress=record)
    attempt = CourseFormAttemptFactory(course_progress=record)

    response = superuser_client.get(
        reverse(
            "admin:freedom_ls_learner_progress_courseprogress_change", args=[record.pk]
        )
    )

    assert response.status_code == 200
    inline_models = {
        formset.formset.model for formset in response.context["inline_admin_formsets"]
    }
    assert {TopicProgress, CourseFormAttempt} <= inline_models
    body = response.content.decode()
    assert topic_record.topic.title in body
    assert str(attempt.form_progress.form) in body


def test_quiz_result_reports_a_pass_a_fail_and_neither(
    mock_site_context, course_with_scored_quiz, sit_quiz
):
    """Only a scored quiz has a result; every other attempt has none.

    `FormProgress.quiz_percentage` raises rather than returning nothing for the
    other cases, so this is what keeps the column off the error path.
    """
    course, form, question, right, wrong = course_with_scored_quiz()
    record = CourseProgressFactory(course=course)

    passed = sit_quiz(record, form, question, right)
    failed = sit_quiz(record, form, question, wrong)
    unscored = CourseFormAttemptFactory(course_progress=record).form_progress

    assert quiz_result(passed) == "100% passed"
    assert quiz_result(failed) == "0% failed"
    assert quiz_result(unscored) is None


def test_quiz_result_reports_the_moderated_pair_once_a_mark_moderation_exists(
    mock_site_context, course_with_scored_quiz, sit_quiz
):
    course, form, question, _right, wrong = course_with_scored_quiz()
    record = CourseProgressFactory(course=course)
    attempt = sit_quiz(record, form, question, wrong)
    attempt.moderated_scores = {"score": 1, "max_score": 1}
    attempt.save()

    assert quiz_result(attempt) == "100% passed"


def test_form_progress_changelist_says_which_course_an_attempt_was_sat_in(
    superuser_client,
):
    """Exercised through form_engine's changelist because the relation it reads
    is this app's: a form can be sat outside any course, and the absence of a
    CourseFormAttempt is exactly what records that."""
    in_course = CourseFormAttemptFactory()
    standalone = FormProgressFactory()

    response = superuser_client.get(
        reverse("admin:freedom_ls_form_engine_formprogress_changelist")
    )

    rows = {row.pk: row for row in response.context["cl"].result_list}
    admin_class = response.context["cl"].model_admin
    assert admin_class.in_course(rows[in_course.form_progress_id]) == str(
        in_course.course_progress.course
    )
    assert admin_class.in_course(rows[standalone.pk]) is None


PROGRESS_FACTORIES = {
    "courseprogress": CourseProgressFactory,
    "topicprogress": TopicProgressFactory,
    "courseformattempt": CourseFormAttemptFactory,
}


def _progress_url(model_name: str, view: str, *args: object) -> str:
    return reverse(f"admin:freedom_ls_learner_progress_{model_name}_{view}", args=args)


@pytest.mark.parametrize("model_name", PROGRESS_FACTORIES)
def test_the_progress_changelist_opens_for_a_superuser_and_lists_the_row(
    superuser_client: Client, model_name: str
) -> None:
    row = PROGRESS_FACTORIES[model_name]()

    response = superuser_client.get(_progress_url(model_name, "changelist"))

    assert response.status_code == 200
    assert [r.pk for r in response.context["cl"].result_list] == [row.pk]


@pytest.mark.parametrize("model_name", PROGRESS_FACTORIES)
def test_the_progress_change_page_has_no_save_button(
    superuser_client: Client, model_name: str
) -> None:
    row = PROGRESS_FACTORIES[model_name]()

    response = superuser_client.get(_progress_url(model_name, "change", row.pk))

    assert response.status_code == 200
    assert 'name="_save"' not in response.content.decode()


@pytest.mark.parametrize("model_name", PROGRESS_FACTORIES)
def test_a_superuser_cannot_open_the_progress_add_page(
    superuser_client: Client, model_name: str
) -> None:
    response = superuser_client.get(_progress_url(model_name, "add"))

    assert response.status_code == 403


@pytest.mark.parametrize("model_name", PROGRESS_FACTORIES)
def test_a_superuser_cannot_change_a_progress_row(
    superuser_client: Client, model_name: str
) -> None:
    row = PROGRESS_FACTORIES[model_name]()
    before = type(row)._base_manager.values().get(pk=row.pk)

    response = superuser_client.post(
        _progress_url(model_name, "change", row.pk), {"progress_percentage": "50"}
    )

    assert response.status_code == 403
    assert type(row)._base_manager.values().get(pk=row.pk) == before


@pytest.mark.parametrize("model_name", PROGRESS_FACTORIES)
def test_a_superuser_cannot_delete_a_progress_row(
    superuser_client: Client, model_name: str
) -> None:
    row = PROGRESS_FACTORIES[model_name]()

    response = superuser_client.post(
        _progress_url(model_name, "delete", row.pk), {"post": "yes"}
    )

    assert response.status_code == 403
    assert type(row)._base_manager.filter(pk=row.pk).exists()


@pytest.mark.parametrize("model_name", PROGRESS_FACTORIES)
def test_the_progress_admin_offers_no_delete_selected_action(
    superuser_client: Client, rf: RequestFactory, model_name: str
) -> None:
    request = rf.get("/")
    request.user = UserFactory(superuser=True)
    model = PROGRESS_FACTORIES[model_name]._meta.model

    actions = admin.site.get_model_admin(model).get_actions(request)

    assert "delete_selected" not in actions


@pytest.mark.parametrize("model_name", PROGRESS_FACTORIES)
def test_posting_delete_selected_to_the_changelist_leaves_the_row(
    superuser_client: Client, model_name: str
) -> None:
    row = PROGRESS_FACTORIES[model_name]()

    response = superuser_client.post(
        _progress_url(model_name, "changelist"),
        {"action": "delete_selected", "_selected_action": [row.pk], "index": 0},
    )

    assert response.status_code == 200
    assert type(row)._base_manager.filter(pk=row.pk).exists()


def test_posting_a_learning_seconds_value_to_the_topic_progress_change_form_leaves_it(
    superuser_client: Client,
) -> None:
    row = TopicProgressFactory(learning_seconds=120)

    superuser_client.post(
        _progress_url("topicprogress", "change", row.pk), {"learning_seconds": "9999"}
    )

    row.refresh_from_db()
    assert row.learning_seconds == 120


def test_the_course_progress_topics_panel_shows_a_rows_learning_seconds(
    superuser_client: Client,
) -> None:
    record = CourseProgressFactory()
    TopicProgressFactory(course_progress=record, learning_seconds=4321)

    response = superuser_client.get(
        _progress_url("courseprogress", "change", record.pk)
    )

    assert "4321" in response.content.decode()


@pytest.fixture
def course_progress_admin() -> admin.ModelAdmin:
    return admin.site.get_model_admin(CourseProgress)


@pytest.mark.parametrize(
    "inline_class", [CourseProgressTopicInline, CourseProgressFormAttemptInline]
)
def test_the_item_inlines_deny_add(
    rf: RequestFactory,
    mock_site_context: Site,
    course_progress_admin: admin.ModelAdmin,
    inline_class: type[CourseProgressItemInline],
) -> None:
    request = rf.get("/")
    request.user = UserFactory(superuser=True)
    inline = inline_class(course_progress_admin.model, admin.site)

    assert inline.has_add_permission(request) is False


@pytest.mark.parametrize(
    "inline_class", [CourseProgressTopicInline, CourseProgressFormAttemptInline]
)
def test_the_item_inlines_deny_change(
    rf: RequestFactory,
    mock_site_context: Site,
    course_progress_admin: admin.ModelAdmin,
    inline_class: type[CourseProgressItemInline],
) -> None:
    request = rf.get("/")
    request.user = UserFactory(superuser=True)
    inline = inline_class(course_progress_admin.model, admin.site)

    assert inline.has_change_permission(request) is False


@pytest.mark.parametrize(
    "inline_class", [CourseProgressTopicInline, CourseProgressFormAttemptInline]
)
def test_the_item_inlines_deny_delete(
    rf: RequestFactory,
    mock_site_context: Site,
    course_progress_admin: admin.ModelAdmin,
    inline_class: type[CourseProgressItemInline],
) -> None:
    request = rf.get("/")
    request.user = UserFactory(superuser=True)
    inline = inline_class(course_progress_admin.model, admin.site)

    assert inline.has_delete_permission(request) is False


@pytest.mark.parametrize(
    ("model_name", "lookup", "chosen"),
    [
        ("topicprogress", "topic__id__exact", lambda row: row.topic_id),
        ("courseprogress", "course__id__exact", lambda row: row.course_id),
        (
            "courseformattempt",
            "form_progress__form__id__exact",
            lambda row: row.form_progress.form_id,
        ),
    ],
)
def test_the_changelist_filters_to_the_chosen_topic_course_or_form(
    superuser_client: Client,
    model_name: str,
    lookup: str,
    chosen: Callable[[Model], object],
) -> None:
    wanted = PROGRESS_FACTORIES[model_name]()
    PROGRESS_FACTORIES[model_name]()

    response = superuser_client.get(
        _progress_url(model_name, "changelist"), {lookup: str(chosen(wanted))}
    )

    assert response.status_code == 200
    assert [r.pk for r in response.context["cl"].result_list] == [wanted.pk]


@pytest.mark.parametrize(
    ("model_name", "learner_of"),
    [
        ("topicprogress", lambda row: row.course_progress.learner),
        ("courseprogress", lambda row: row.learner),
        ("courseformattempt", lambda row: row.course_progress.learner),
    ],
)
def test_search_by_email_finds_only_that_learners_rows(
    superuser_client: Client, model_name: str, learner_of: Callable[[Model], Learner]
) -> None:
    wanted = PROGRESS_FACTORIES[model_name]()
    PROGRESS_FACTORIES[model_name]()

    response = superuser_client.get(
        _progress_url(model_name, "changelist"),
        {"q": learner_of(wanted).user.email},
    )

    assert [r.pk for r in response.context["cl"].result_list] == [wanted.pk]


@pytest.mark.parametrize(
    ("model_name", "lookup"),
    [
        ("topicprogress", "course_progress__learner__id__exact"),
        ("courseformattempt", "course_progress__learner__id__exact"),
    ],
)
def test_the_changelist_refuses_a_learner_filter(
    superuser_client: Client, progress_rows: None, model_name: str, lookup: str
) -> None:
    response = superuser_client.get(
        _progress_url(model_name, "changelist"), {lookup: "1"}
    )

    assert response.status_code == 400


LEARNER_CHANGELIST = "admin:freedom_ls_learner_management_learner_changelist"


def test_learner_admin_offers_no_add_change_or_delete(superuser_client: Client) -> None:
    learner = LearnerFactory()

    add = superuser_client.get(
        reverse("admin:freedom_ls_learner_management_learner_add")
    )
    delete = superuser_client.get(
        reverse("admin:freedom_ls_learner_management_learner_delete", args=[learner.pk])
    )
    change = superuser_client.post(
        reverse(
            "admin:freedom_ls_learner_management_learner_change", args=[learner.pk]
        ),
        {"is_active": ""},
    )

    assert add.status_code == 403
    assert delete.status_code == 403
    assert change.status_code == 403
    assert Learner.objects.get(pk=learner.pk).is_active is True


def test_learner_changelist_searches_by_email(superuser_client: Client) -> None:
    wanted = LearnerFactory(user=UserFactory(email="wanted@example.com"))
    LearnerFactory(user=UserFactory(email="other@example.com"))

    response = superuser_client.get(reverse(LEARNER_CHANGELIST), {"q": "wanted@"})

    assert list(response.context["cl"].result_list) == [wanted]


def test_learner_changelist_filters_by_organisation_and_status(
    superuser_client: Client,
) -> None:
    active = LearnerFactory()
    inactive = LearnerFactory(is_active=False)

    by_organisation = superuser_client.get(
        reverse(LEARNER_CHANGELIST), {"organisation__id__exact": active.organisation_id}
    )
    by_status = superuser_client.get(
        reverse(LEARNER_CHANGELIST), {"is_active__exact": "0"}
    )

    assert list(by_organisation.context["cl"].result_list) == [active]
    assert list(by_status.context["cl"].result_list) == [inactive]


def test_learner_changelist_offers_force_delete_to_a_superuser(
    superuser_client: Client,
) -> None:
    LearnerFactory()

    response = superuser_client.get(reverse(LEARNER_CHANGELIST))

    assert "Force delete selected learners" in response.content.decode()


def test_learner_change_page_offers_force_delete_to_a_superuser(
    superuser_client: Client,
) -> None:
    learner = LearnerFactory()

    response = superuser_client.get(
        reverse("admin:freedom_ls_learner_management_learner_change", args=[learner.pk])
    )

    assert response.status_code == 200
    assert "Force delete" in response.content.decode()


def test_learner_admin_hides_force_delete_from_staff(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    # Staff holding every learner permission: the admin still shows no action.
    user = UserFactory(staff=True)
    user.user_permissions.add(
        *Permission.objects.filter(
            content_type__app_label="freedom_ls_learner_management",
            content_type__model="learner",
        )
    )
    client = logged_in_client(user)
    learner = LearnerFactory()

    changelist = client.get(reverse(LEARNER_CHANGELIST))
    change = client.get(
        reverse("admin:freedom_ls_learner_management_learner_change", args=[learner.pk])
    )

    assert "Force delete" not in changelist.content.decode()
    assert "Force delete" not in change.content.decode()


def test_auto_exit_admin_lists_rows_and_offers_no_add_change_or_delete(
    superuser_client: Client,
) -> None:
    auto_exit = AutoExitFactory()
    prefix = "admin:freedom_ls_learner_progress_autoexit"

    listing = superuser_client.get(reverse(f"{prefix}_changelist"))
    add = superuser_client.get(reverse(f"{prefix}_add"))
    delete = superuser_client.get(reverse(f"{prefix}_delete", args=[auto_exit.pk]))
    change = superuser_client.post(
        reverse(f"{prefix}_change", args=[auto_exit.pk]), {"exit": "logout"}
    )

    assert listing.status_code == 200
    assert auto_exit.course_progress.learner.user.email in listing.content.decode()
    assert add.status_code == 403
    assert delete.status_code == 403
    assert change.status_code == 403
    assert AutoExit.objects.get(pk=auto_exit.pk).exit == auto_exit.exit


def test_auto_exit_admin_names_the_page_without_its_internal_order(
    mock_site_context,
) -> None:
    auto_exit = AutoExitFactory(
        course_progress__course=CourseFactory(title="Safety course"),
        collection_item__child_object=TopicFactory(title="Start here"),
        collection_item__order=3,
    )

    page = AutoExitAdmin(AutoExit, admin.site).page(auto_exit)

    assert page == "Safety course - Start here"


def test_extra_attempt_entry_admin_lists_rows_and_offers_no_add_change_or_delete(
    superuser_client: Client,
) -> None:
    entry = ExtraAttemptEntryFactory(actor_label="Educator Example")
    prefix = "admin:freedom_ls_learner_progress_extraattemptentry"

    listing = superuser_client.get(reverse(f"{prefix}_changelist"))
    add = superuser_client.get(reverse(f"{prefix}_add"))
    delete = superuser_client.get(reverse(f"{prefix}_delete", args=[entry.pk]))
    change = superuser_client.post(
        reverse(f"{prefix}_change", args=[entry.pk]), {"count": "9"}
    )

    assert listing.status_code == 200
    assert "Educator Example" in listing.content.decode()
    assert add.status_code == 403
    assert delete.status_code == 403
    assert change.status_code == 403
    assert ExtraAttemptEntry.objects.get(pk=entry.pk).count == entry.count
