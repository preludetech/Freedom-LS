"""The server applies the presence rule on the learner's next request."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.parse import quote

import pytest
import time_machine

from django.contrib.messages.storage.session import SessionStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpResponse, QueryDict
from django.test import Client, RequestFactory
from django.urls import include, path, reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.conditions import current_path
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import Form, FormProgress, FormQuestion, FormStrategy
from freedom_ls.form_engine.paging import resume_page_number
from freedom_ls.learner_interface.middleware import (
    UNCHECKED_URL_NAMES,
    PresenceMiddleware,
)
from freedom_ls.learner_interface.presence import last_interaction_for
from freedom_ls.learner_interface.tests.helpers import form_attempt
from freedom_ls.learner_progress.factories import LastInteractionFactory
from freedom_ls.learner_progress.models import (
    AutoExit,
    AutoExitTrigger,
    LastInteraction,
    TopicProgress,
)
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.tests.images import png_bytes

STAMPED_AT = datetime(2026, 5, 4, 10, 0, tzinfo=UTC)
# 150s timeout, 15s server tolerance.
PAST_TOLERANCE = STAMPED_AT + timedelta(seconds=151 + 15)
INSIDE_TOLERANCE = STAMPED_AT + timedelta(seconds=150 + 14)


def _learner(
    *, exit: PresenceExit = PresenceExit.DASHBOARD, stamped: bool = True
) -> tuple[Course, User, Client]:
    """A learner on the first of two placements: an enforced topic then a plain one."""
    course: Course = CourseFactory()
    enforced = course.items.create(
        child=TopicFactory(presence_timeout_seconds=150), order=0
    )
    course.items.create(child=TopicFactory(), order=1)
    user: User = UserFactory()
    record = course_progress_record(course, user)
    if stamped:
        LastInteractionFactory(
            user=user,
            last_interaction_at=STAMPED_AT,
            course_progress=record,
            collection_item=enforced,
            timeout_seconds=150,
            warning_seconds=60,
            exit=exit,
        )
    client = Client()
    client.force_login(user)
    return course, user, client


def _item_url(course: Course, index: int) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": index},
    )


def _urls(course: Course) -> dict[str, str]:
    return {
        "enforced": _item_url(course, 1),
        "unenforced": _item_url(course, 2),
        "dashboard": reverse("learner_interface:dashboard"),
    }


@pytest.mark.django_db
@pytest.mark.parametrize("target", ["enforced", "unenforced", "dashboard"])
def test_a_stale_navigation_writes_one_server_check_exit(
    mock_site_context, target: str
) -> None:
    course, _, client = _learner()

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        response = client.get(_urls(course)[target])

    assert response.status_code == 302
    assert response["Location"] == reverse("learner_interface:dashboard")
    assert AutoExit.objects.get().trigger == AutoExitTrigger.SERVER_CHECK


@pytest.mark.django_db
def test_a_navigation_after_an_exit_passes_through_and_writes_none(
    mock_site_context,
) -> None:
    course, _, client = _learner()
    with time_machine.travel(PAST_TOLERANCE, tick=False):
        client.get(_urls(course)["dashboard"])

    with time_machine.travel(PAST_TOLERANCE + timedelta(seconds=5), tick=False):
        response = client.get(_urls(course)["enforced"])

    assert response.status_code == 200
    assert AutoExit.objects.count() == 1


@pytest.mark.django_db
def test_a_stale_mark_complete_post_completes_nothing(mock_site_context) -> None:
    course, _, client = _learner()

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        client.post(_urls(course)["enforced"], {"mark_complete": ""})

    assert not TopicProgress.objects.filter(complete_time__isnull=False).exists()
    assert AutoExit.objects.count() == 1


@pytest.mark.django_db
def test_a_stale_boosted_request_gets_a_204_with_an_hx_redirect(
    mock_site_context,
) -> None:
    course, _, client = _learner()

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        response = client.get(
            _urls(course)["unenforced"],
            HTTP_HX_REQUEST="true",
            HTTP_HX_BOOSTED="true",
        )

    assert response.status_code == 204
    assert response["HX-Redirect"] == reverse("learner_interface:dashboard")


@pytest.mark.django_db
def test_a_record_inside_the_server_tolerance_is_not_exited(
    mock_site_context,
) -> None:
    course, _, client = _learner()

    with time_machine.travel(INSIDE_TOLERANCE, tick=False):
        response = client.get(_urls(course)["enforced"])

    assert response.status_code == 200
    assert not AutoExit.objects.exists()


@pytest.mark.django_db
def test_a_navigation_to_an_unenforced_page_clears_the_snapshot(
    mock_site_context,
) -> None:
    course, user, client = _learner()

    with time_machine.travel(STAMPED_AT + timedelta(seconds=30), tick=False):
        client.get(_urls(course)["unenforced"])

    cleared = last_interaction_for(user)
    assert cleared is not None
    assert (cleared.timeout_seconds, cleared.collection_item_id) == (None, None)


@pytest.mark.django_db
def test_an_enforced_page_is_not_storable_so_back_reloads_it(
    mock_site_context,
) -> None:
    """A history navigation served an enforced page from the HTTP cache, so the
    server never re-stamped the rule. Only enforced pages are marked no-store."""
    course, _user, client = _learner()

    with time_machine.travel(STAMPED_AT + timedelta(seconds=30), tick=False):
        enforced = client.get(_urls(course)["enforced"])
        unenforced = client.get(_urls(course)["unenforced"])

    assert "no-store" in enforced["Cache-Control"]
    assert "no-store" not in unenforced.get("Cache-Control", "")


@pytest.mark.django_db
def test_a_ruleless_record_is_no_exit_on_an_enforced_page(mock_site_context) -> None:
    course, user, client = _learner()
    LastInteraction._base_manager.filter(user=user).update(
        course_progress=None,
        collection_item=None,
        timeout_seconds=None,
        warning_seconds=None,
        exit=None,
    )

    with time_machine.travel(STAMPED_AT + timedelta(minutes=10), tick=False):
        response = client.get(_urls(course)["enforced"])

    assert response.status_code == 200
    assert not AutoExit.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "request_kwargs",
    [
        {"HTTP_HX_REQUEST": "true"},
        {"HTTP_SEC_FETCH_MODE": "navigate", "HTTP_SEC_FETCH_DEST": "iframe"},
    ],
    ids=["htmx_partial", "iframe"],
)
def test_a_get_that_is_not_a_navigation_is_not_checked(
    mock_site_context, request_kwargs: dict[str, str]
) -> None:
    course, _, client = _learner()

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        client.get(_urls(course)["unenforced"], **request_kwargs)

    assert not AutoExit.objects.exists()


@pytest.mark.django_db
def test_a_page_outside_the_learner_interface_is_not_checked(
    mock_site_context,
) -> None:
    _, _, client = _learner()

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        client.get(reverse("educator_interface:root"))

    assert not AutoExit.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "endpoint", ["record_presence_interaction", "presence_auto_exit"]
)
def test_the_ping_and_auto_exit_endpoints_are_not_server_checked(
    mock_site_context, endpoint: str
) -> None:
    course, _, client = _learner()
    url = reverse(
        f"learner_interface:{endpoint}",
        kwargs={"course_slug": course.slug, "index": 1},
    )

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        response = client.post(url)

    # The view answers for itself, in the JSON the page's script reads, rather
    # than the middleware's redirect.
    assert response.status_code == 200
    assert response["Content-Type"] == "application/json"


@pytest.mark.django_db
def test_a_learner_with_no_record_costs_one_read_and_no_write(
    mock_site_context, django_assert_max_num_queries
) -> None:
    course, _, client = _learner(stamped=False)
    url = _urls(course)["unenforced"]
    client.get(url)

    with django_assert_max_num_queries(40):
        client.get(url)

    assert not LastInteraction._base_manager.exists()


@pytest.mark.django_db
def test_an_anonymous_request_passes_untouched(mock_site_context) -> None:
    course, _, _ = _learner()

    response = Client().get(_urls(course)["unenforced"])

    assert not AutoExit.objects.exists()
    assert response.status_code != 204


@pytest.mark.django_db
def test_a_logout_rule_at_the_server_check_signs_out_to_the_login_page(
    mock_site_context,
) -> None:
    course, _, client = _learner(exit=PresenceExit.LOGOUT)
    course_home = reverse(
        "learner_interface:course_home", kwargs={"course_slug": course.slug}
    )

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        response = client.get(_urls(course)["enforced"])

    assert response["Location"] == (
        f"{reverse('account_login')}?next={quote(course_home, safe='/')}"
    )
    assert "_auth_user_id" not in client.session


def _quiz_learner(
    *, question_type: str = "multiple_choice", **form_fields: object
) -> tuple[Course, Form, FormProgress, FormQuestion, Client]:
    """A learner with an open sitting on a two-page quiz under a presence rule.

    The snapshot is stamped as the quiz's own placement, so the page is stale
    from PAST_TOLERANCE on.
    """
    form: Form = FormFactory(
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        presence_timeout_seconds=150,
        **form_fields,
    )
    first = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=first, type=question_type, order=0
    )
    if question_type == "multiple_choice":
        QuestionOptionFactory(question=question, correct=True, order=0)
        QuestionOptionFactory(question=question, correct=False, order=1)
    FormQuestionFactory(
        form_page=FormPageFactory(form=form, order=1), type="short_text", order=0
    )
    course: Course = CourseFactory()
    placement = course.items.create(child=form, order=0)
    user: User = UserFactory()
    record = course_progress_record(course, user)
    sitting = form_attempt(course, user, form)
    LastInteractionFactory(
        user=user,
        last_interaction_at=STAMPED_AT,
        course_progress=record,
        collection_item=placement,
        timeout_seconds=150,
        warning_seconds=60,
        exit=PresenceExit.DASHBOARD,
    )
    client = Client()
    client.force_login(user)
    return course, form, sitting, question, client


def _fill_url(course: Course) -> str:
    return reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
    )


@pytest.mark.django_db
def test_a_next_post_inside_the_rule_redirects_and_keeps_the_snapshot(
    mock_site_context,
) -> None:
    course, _, sitting, question, client = _quiz_learner()
    option = question.options.get(order=0)

    with time_machine.travel(INSIDE_TOLERANCE, tick=False):
        response = client.post(
            _fill_url(course), {f"question_{question.pk}": str(option.pk)}
        )

    assert response.status_code == 302
    assert sitting.answers.count() == 1
    kept = LastInteraction._base_manager.get(user=sitting.user)
    assert kept.timeout_seconds == 150


@pytest.mark.django_db
def test_a_stale_fill_page_post_saves_no_answer(mock_site_context) -> None:
    course, _, sitting, question, client = _quiz_learner()
    option = question.options.get(order=0)

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        response = client.post(
            _fill_url(course), {f"question_{question.pk}": str(option.pk)}
        )

    assert response.status_code == 302
    assert response["Location"] == reverse("learner_interface:dashboard")
    assert sitting.answers.count() == 0
    assert AutoExit.objects.count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize("action", ["upload", "remove"])
def test_a_stale_answer_file_save_writes_nothing_and_redirects(
    mock_site_context, action: str
) -> None:
    _, _, sitting, question, client = _quiz_learner(question_type="file_upload")
    url = reverse(
        f"form_engine:question_file_{action}",
        kwargs={"progress_pk": sitting.pk, "question_pk": question.pk},
    )

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        response = client.post(
            url,
            {"file": SimpleUploadedFile("id-scan.png", png_bytes())},
            HTTP_HX_REQUEST="true",
        )

    assert response.status_code == 204
    assert response["HX-Redirect"] == reverse("learner_interface:dashboard")
    assert sitting.answers.count() == 0
    assert AutoExit.objects.count() == 1


@pytest.mark.django_db
def test_an_answer_file_upload_inside_the_rule_is_saved(mock_site_context) -> None:
    _, _, sitting, question, client = _quiz_learner(question_type="file_upload")
    url = reverse(
        "form_engine:question_file_upload",
        kwargs={"progress_pk": sitting.pk, "question_pk": question.pk},
    )

    with time_machine.travel(INSIDE_TOLERANCE, tick=False):
        response = client.post(
            url,
            {"file": SimpleUploadedFile("id-scan.png", png_bytes())},
            HTTP_HX_REQUEST="true",
        )

    assert response.status_code == 200
    assert sitting.answers.count() == 1
    assert not AutoExit.objects.exists()


@pytest.mark.django_db
def test_a_stale_time_up_post_completes_the_sitting_as_expired_and_the_next_navigation_exits(
    mock_site_context,
) -> None:
    course, _, sitting, _, client = _quiz_learner(time_limit_minutes=1)
    FormProgress.objects.filter(pk=sitting.pk).update(start_time=STAMPED_AT)
    submit_url = reverse(
        "learner_interface:form_submit_and_exit",
        kwargs={"course_slug": course.slug, "index": 1},
    )

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        response = client.post(submit_url, {"time_up": ""})
        completed = FormProgress.objects.get(pk=sitting.pk).completed_time
        next_page = client.get(_fill_url(course))

    assert response.status_code == 302
    assert completed is not None
    assert next_page["Location"] == reverse("learner_interface:dashboard")
    assert AutoExit.objects.get().trigger == AutoExitTrigger.SERVER_CHECK


@pytest.mark.django_db
def test_a_leave_and_save_after_an_auto_exit_is_turned_away_and_stores_nothing(
    mock_site_context,
) -> None:
    course, _, sitting, question, client = _quiz_learner()
    option = question.options.get(order=0)
    save_url = reverse(
        "learner_interface:form_save_and_exit",
        kwargs={"course_slug": course.slug, "index": 1},
    )

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        response = client.post(
            save_url, {"page_number": "1", f"question_{question.pk}": str(option.pk)}
        )

    assert (response["Location"], sitting.answers.count()) == (
        reverse("learner_interface:dashboard"),
        0,
    )
    assert AutoExit.objects.get().trigger == AutoExitTrigger.SERVER_CHECK


@pytest.mark.django_db
def test_an_exit_from_a_quiz_page_leaves_the_sitting_open_and_form_start_resumes_it(
    mock_site_context,
) -> None:
    course, _, sitting, question, client = _quiz_learner()
    option = question.options.get(order=0)
    sitting.save_answers([question], _post({f"question_{question.pk}": str(option.pk)}))
    resume_url = reverse(
        "learner_interface:form_fill_page",
        kwargs={
            "course_slug": course.slug,
            "index": 1,
            "page_number": resume_page_number(sitting, current_path(sitting)),
        },
    )

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        client.get(_fill_url(course))
        resumed = client.get(
            reverse(
                "learner_interface:form_start",
                kwargs={"course_slug": course.slug, "index": 1},
            )
        )

    sitting.refresh_from_db()
    assert sitting.completed_time is None
    assert sitting.answers.count() == 1
    assert resumed.status_code == 302
    assert resumed["Location"] == resume_url
    assert FormProgress.objects.filter(user=sitting.user).count() == 1


def _post(data: dict[str, str]) -> QueryDict:
    query = QueryDict(mutable=True)
    query.update(data)
    return query


# Every learner URL, mounted under a prefix the root URLconf does not have.
urlpatterns = [path("site/", include("freedom_ls.learner_interface.urls"))]


@pytest.mark.django_db
def test_a_request_routed_by_its_own_urlconf_is_checked_against_it(
    mock_site_context,
) -> None:
    course, user, _ = _learner()
    request = RequestFactory().get(f"/site/courses/{course.slug}/2/")
    request.user = user
    request.urlconf = __name__
    request.session = {}
    request._messages = SessionStorage(request)

    with time_machine.travel(PAST_TOLERANCE, tick=False):
        PresenceMiddleware(lambda request: HttpResponse())(request)

    assert AutoExit.objects.get().trigger == AutoExitTrigger.SERVER_CHECK


@pytest.mark.django_db
def test_a_navigation_clears_a_record_that_holds_a_placement_and_no_timeout(
    mock_site_context,
) -> None:
    course, user, client = _learner()
    LastInteraction._base_manager.filter(user=user).update(timeout_seconds=None)

    with time_machine.travel(STAMPED_AT + timedelta(seconds=30), tick=False):
        client.get(_urls(course)["unenforced"])

    cleared = last_interaction_for(user)
    assert cleared is not None
    assert cleared.collection_item_id is None


def test_save_and_exit_is_checked_for_a_stale_presence_clock() -> None:
    assert "form_save_and_exit" not in UNCHECKED_URL_NAMES
