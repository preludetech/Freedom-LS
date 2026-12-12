"""The declaration page a learner signs before each attempt at a declaration quiz,
and form_start's hand-off to it."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import cast

import lxml.html
import pytest
import time_machine
from pytest_django.fixtures import SettingsWrapper

from django.http import HttpResponse
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.content_engine.tests.helpers import collection_item_for
from freedom_ls.deadlines.actions import resume_course
from freedom_ls.deadlines.factories import (
    CourseDeadlineConfigFactory,
    CoursePauseFactory,
)
from freedom_ls.form_engine.declarations import declaration_text_hash
from freedom_ls.form_engine.factories import (
    FormDeclarationFactory,
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormDeclaration,
    FormProgress,
    FormQuestion,
    FormStrategy,
)
from freedom_ls.learner_interface.tests.helpers import (
    course_with_form,
    form_attempt,
    set_due_date,
    topic_completion,
)
from freedom_ls.learner_management.tests.helpers import register_user_for_course
from freedom_ls.learner_progress.attempts import (
    START_REUSE_WINDOW,
    get_latest_incomplete,
)
from freedom_ls.learner_progress.models import CourseFormAttempt
from freedom_ls.learner_progress.tests.helpers import course_progress_record

AFTER_CLOSE = datetime(2020, 1, 10, 12, 0, tzinfo=UTC)


def _declaration_quiz(
    *, submit_on_exit: bool = False, declaration_text: str = "", **fields: object
) -> Form:
    """A one-page quiz that asks for a declaration before every attempt."""
    form: Form = FormFactory(
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=70,
        requires_declaration=True,
        declaration_text=declaration_text,
        submit_on_exit=submit_on_exit,
        **fields,
    )
    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(form_page=page, type="multiple_choice", order=0)
    QuestionOptionFactory(question=question, correct=True)
    QuestionOptionFactory(question=question, correct=False)
    return form


def _kwargs(course: Course, index: int = 1) -> dict[str, object]:
    return {"course_slug": course.slug, "index": index}


def _declaration_url(course: Course, index: int = 1) -> str:
    return reverse("learner_interface:form_declaration", kwargs=_kwargs(course, index))


def _start_url(course: Course, index: int = 1) -> str:
    return reverse("learner_interface:form_start", kwargs=_kwargs(course, index))


def _page_one_url(course: Course, index: int = 1) -> str:
    return reverse(
        "learner_interface:form_fill_page",
        kwargs={**_kwargs(course, index), "page_number": 1},
    )


def _signature(form: Form, **overrides: str) -> dict[str, str]:
    return {
        "agreed": "on",
        "typed_name": "Thandi Nkosi",
        "text_hash": declaration_text_hash(form.effective_declaration_text()),
        **overrides,
    }


@pytest.fixture
def declaration_course(
    mock_site_context: object, client: Client
) -> tuple[Course, Form, User]:
    """A registered, logged-in learner's course whose only item is a declaration quiz."""
    user: User = UserFactory()
    form = _declaration_quiz()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    return course, form, user


def _location(response: HttpResponse) -> str:
    return cast("str", response["Location"])


def _sittings() -> tuple[int, int, int]:
    return (
        FormProgress.objects.count(),
        CourseFormAttempt.objects.count(),
        FormDeclaration.objects.count(),
    )


@pytest.mark.django_db
def test_form_start_on_a_declaration_quiz_with_no_open_sitting_redirects_to_the_declaration_and_writes_nothing(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, _form, _user = declaration_course

    response = client.get(_start_url(course))

    assert _location(response) == _declaration_url(course)
    assert _sittings() == (0, 0, 0)


@pytest.mark.django_db
def test_form_start_resumes_a_signed_open_sitting(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = declaration_course
    sitting = form_attempt(course, user, form)
    FormDeclarationFactory(form_progress=sitting)

    response = client.get(_start_url(course))

    assert _location(response) == _page_one_url(course)
    assert FormProgress.objects.get().pk == sitting.pk


@pytest.mark.django_db
def test_form_start_redirects_an_unsigned_open_sitting_to_the_declaration(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = declaration_course
    sitting = form_attempt(course, user, form)

    response = client.get(_start_url(course))

    assert _location(response) == _declaration_url(course)
    sitting.refresh_from_db()
    assert sitting.completed_time is None


def _signed_submit_on_exit_sitting(
    client: Client, *, answered: bool = True
) -> tuple[Course, FormProgress]:
    """A logged-in learner's signed sitting at a submit-on-exit declaration quiz,
    started longer ago than a double start."""
    user = UserFactory()
    form = _declaration_quiz(submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    sitting = form_attempt(course, user, form)
    FormDeclarationFactory(form_progress=sitting)
    if answered:
        QuestionAnswerFactory(
            form_progress=sitting,
            question=FormQuestion.objects.get(form_page__form=form),
        )
    FormProgress.objects.filter(pk=sitting.pk).update(
        start_time=timezone.now() - START_REUSE_WINDOW - timedelta(seconds=1)
    )
    return course, sitting


@pytest.mark.django_db
def test_form_start_submits_a_signed_submit_on_exit_sitting_the_learner_left(
    mock_site_context: object, client: Client
) -> None:
    course, sitting = _signed_submit_on_exit_sitting(client)

    response = client.get(_start_url(course))

    assert _location(response) == _declaration_url(course)
    sitting.refresh_from_db()
    assert sitting.completed_time is not None
    assert FormProgress.objects.count() == 1


@pytest.mark.django_db
def test_form_start_resumes_a_signed_submit_on_exit_sitting_on_a_double_start(
    mock_site_context: object, client: Client
) -> None:
    course, sitting = _signed_submit_on_exit_sitting(client, answered=False)
    FormProgress.objects.filter(pk=sitting.pk).update(start_time=timezone.now())

    response = client.get(_start_url(course))

    assert _location(response) == _page_one_url(course)
    sitting.refresh_from_db()
    assert sitting.completed_time is None


@pytest.mark.django_db
def test_form_start_keeps_a_signed_submit_on_exit_sitting_interrupted_by_a_pause(
    mock_site_context: object, client: Client
) -> None:
    course, sitting = _signed_submit_on_exit_sitting(client)
    record = course_progress_record(course, cast("User", sitting.user))
    CoursePauseFactory(course_progress=record, started_at=timezone.now())
    resume_course(record, actor=None, reason="Back")

    response = client.get(_start_url(course))

    assert _location(response) == _page_one_url(course)
    sitting.refresh_from_db()
    assert sitting.completed_time is None


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["get", "post"])
def test_the_declaration_page_sends_a_signed_open_sitting_to_form_start(
    mock_site_context: object, client: Client, method: str
) -> None:
    course, sitting = _signed_submit_on_exit_sitting(client)
    form = cast("Form", sitting.form)

    response = getattr(client, method)(_declaration_url(course), _signature(form))

    assert _location(response) == _start_url(course)
    sitting.refresh_from_db()
    assert sitting.completed_time is None
    assert _sittings() == (1, 1, 1)


@pytest.mark.django_db
def test_form_start_on_a_quiz_without_the_flag_starts_a_sitting_as_before(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    form = _declaration_quiz()
    form.requires_declaration = False
    form.save()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    response = client.get(_start_url(course))

    assert _location(response) == _page_one_url(course)
    assert _sittings() == (1, 1, 0)


@pytest.mark.django_db
def test_form_start_on_a_survey_starts_a_sitting_as_before(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    form = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
    FormPageFactory(form=form, order=0)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    response = client.get(_start_url(course))

    assert _location(response) == _page_one_url(course)
    assert _sittings() == (1, 1, 0)


@pytest.mark.django_db
def test_the_page_shows_the_effective_declaration_text(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, _user = declaration_course

    response = client.get(_declaration_url(course))

    document = lxml.html.fromstring(response.content)
    [shown] = document.xpath('//*[@data-testid="declaration-text"]')
    assert form.effective_declaration_text() in shown.text_content()


@pytest.mark.django_db
def test_the_declaration_paragraphs_are_spaced_apart(
    mock_site_context: object, client: Client
) -> None:
    """Paragraphs of the declaration text had no gap between them and read as one block."""
    user = UserFactory()
    form = _declaration_quiz(declaration_text="First paragraph.\n\nSecond paragraph.")
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    response = client.get(_declaration_url(course))

    document = lxml.html.fromstring(response.content)
    [shown] = document.xpath('//*[@data-testid="declaration-text"]')
    assert len(shown.xpath("./p")) == 2
    assert "space-y-4" in shown.get("class").split()


@pytest.mark.django_db
def test_the_back_link_sits_at_the_left_not_centred(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    """The back link inherited the column's text-centre and rendered centred above the heading."""
    course, _form, _user = declaration_course

    response = client.get(_declaration_url(course))

    document = lxml.html.fromstring(response.content)
    [heading] = document.xpath("//h1[ancestor::div[contains(@class, 'text-center')]]")
    link = heading.xpath("preceding::a[.//*[@aria-hidden]][1]")[0]
    assert "text-left" in link.getparent().get("class", "").split()


@pytest.mark.django_db
def test_the_declaration_footer_has_no_previous_button(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    """The footer repeated the back link as a Previous button; the back link is the only way back."""
    course, _form, _user = declaration_course

    response = client.get(_declaration_url(course))

    document = lxml.html.fromstring(response.content)
    assert not document.xpath("//*[@data-testid='previous-button']")
    assert document.xpath("//*[@data-testid='sign-declaration-button']")


@pytest.mark.django_db
def test_the_name_field_has_no_helper_text_about_what_is_stored(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    """A line about storing the name, time and IP address under the field confused learners."""
    course, _form, _user = declaration_course

    response = client.get(_declaration_url(course))

    document = lxml.html.fromstring(response.content)
    [name_input] = document.xpath("//*[@data-testid='declaration-typed-name']")
    assert name_input.get("aria-describedby") is None
    assert "IP address" not in document.text_content()


@pytest.mark.django_db
def test_the_page_escapes_the_authors_declaration_text(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    form = _declaration_quiz(declaration_text="Honest <script>alert(1)</script> work.")
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    response = client.get(_declaration_url(course))

    assert b"<script>alert(1)" not in response.content
    document = lxml.html.fromstring(response.content)
    [shown] = document.xpath('//*[@data-testid="declaration-text"]')
    assert "<script>alert(1)</script>" in shown.text_content()


@pytest.mark.django_db
def test_the_page_offers_an_empty_name_field_that_asks_the_browser_for_a_name(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, _form, _user = declaration_course

    response = client.get(_declaration_url(course))

    document = lxml.html.fromstring(response.content)
    [name_input] = document.xpath('//*[@data-testid="declaration-typed-name"]')
    assert name_input.get("autocomplete") == "name"
    assert name_input.get("value") is None


@pytest.mark.django_db
def test_the_page_carries_the_hash_of_the_text_it_shows(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, _user = declaration_course

    response = client.get(_declaration_url(course))

    document = lxml.html.fromstring(response.content)
    [hidden] = document.xpath('//input[@name="text_hash"]')
    assert hidden.get("value") == declaration_text_hash(
        form.effective_declaration_text()
    )


@pytest.mark.django_db
def test_a_valid_signature_stores_the_declaration_as_rendered_and_opens_page_one(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = declaration_course

    response = client.post(
        _declaration_url(course),
        _signature(form, typed_name="  Thandi Nkosi "),
        REMOTE_ADDR="203.0.113.7",
    )

    assert _location(response) == _page_one_url(course)
    declaration = FormDeclaration.objects.get()
    assert declaration.declaration_text == form.effective_declaration_text()
    assert declaration.typed_name == "  Thandi Nkosi "
    assert declaration.ip_address == "203.0.113.7"
    assert declaration.form_progress.user == user
    assert declaration.site_id == declaration.form_progress.site_id


@pytest.mark.django_db
def test_a_valid_signature_writes_the_served_paper(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, _user = declaration_course

    client.post(_declaration_url(course), _signature(form))

    assert FormProgress.objects.get().served_paper is not None


@pytest.mark.django_db
def test_a_repeated_post_of_one_signature_stores_one_declaration(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, _user = declaration_course

    client.post(_declaration_url(course), _signature(form))
    client.post(_declaration_url(course), _signature(form))

    assert _sittings() == (1, 1, 1)


@pytest.mark.django_db
def test_try_again_after_a_completed_attempt_asks_for_a_second_signature(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = declaration_course
    client.post(_declaration_url(course), _signature(form))
    first = FormProgress.objects.get()
    first.complete()

    response = client.get(_start_url(course))
    assert _location(response) == _declaration_url(course)
    client.post(_declaration_url(course), _signature(form, typed_name="Thandi N"))

    assert FormDeclaration.objects.count() == 2
    second = get_latest_incomplete(
        course_progress_record(course, user), collection_item_for(course, form)
    )
    assert second is not None
    assert second.pk != first.pk
    assert second.declaration.typed_name == "Thandi N"


@pytest.mark.django_db
def test_a_paused_submit_on_exit_sitting_signed_through_the_declaration_is_kept(
    mock_site_context: object,
) -> None:
    user = UserFactory()
    course = CourseFactory()
    course.items.create(child=TopicFactory(), order=0)
    form = _declaration_quiz(submit_on_exit=True)
    course.items.create(child=form, order=1)
    record = course_progress_record(course, user)
    sitting = form_attempt(course, user, form)
    FormProgress.objects.filter(pk=sitting.pk).update(
        start_time=timezone.now() - START_REUSE_WINDOW - timedelta(seconds=1)
    )
    CoursePauseFactory(course_progress=record, started_at=timezone.now())
    resume_course(record, actor=None, reason="Back")
    client = Client()
    client.force_login(user)
    topic_completion(
        course, user, course.viewable_items()[0], complete_time=timezone.now()
    )

    client.post(_declaration_url(course, 2), _signature(form))

    sitting.refresh_from_db()
    assert sitting.completed_time is None
    assert FormDeclaration.objects.get().form_progress == sitting


@pytest.mark.django_db
def test_a_missing_trusted_proxy_header_still_starts_the_attempt_with_a_null_ip(
    declaration_course: tuple[Course, Form, User],
    client: Client,
    settings: SettingsWrapper,
) -> None:
    course, form, _user = declaration_course
    settings.TRUSTED_PROXY_IP_HEADER = "X-Real-IP"

    response = client.post(_declaration_url(course), _signature(form))

    assert _location(response) == _page_one_url(course)
    assert FormDeclaration.objects.get().ip_address is None


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["get", "post"])
def test_a_blocked_item_is_redirected_as_form_start_redirects_it(
    mock_site_context: object, client: Client, method: str
) -> None:
    user = UserFactory()
    course = CourseFactory()
    course.items.create(child=TopicFactory(), order=0)
    form = _declaration_quiz()
    course.items.create(child=form, order=1)
    register_user_for_course(course, user)
    client.force_login(user)

    response = getattr(client, method)(_declaration_url(course, 2))

    assert _location(response) == _location(client.get(_start_url(course, 2)))
    assert _location(response) != _declaration_url(course, 2)
    assert _sittings() == (0, 0, 0)


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["get", "post"])
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_a_closed_item_is_redirected_as_form_start_redirects_it(
    mock_site_context: object, client: Client, method: str
) -> None:
    user = UserFactory()
    form = _declaration_quiz()
    course = course_with_form(form)
    register_user_for_course(course, user)
    set_due_date(course, form, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, close_items="on")
    client.force_login(user)

    response = getattr(client, method)(_declaration_url(course))

    assert _location(response) == _location(client.get(_start_url(course)))
    assert _location(response) != _declaration_url(course)
    assert _sittings() == (0, 0, 0)


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["get", "post"])
def test_a_learner_without_access_is_redirected_as_form_start_redirects_them(
    mock_site_context: object, client: Client, method: str
) -> None:
    form = _declaration_quiz()
    course = course_with_form(form)
    client.force_login(UserFactory())

    response = getattr(client, method)(_declaration_url(course))

    assert _location(response) == _location(client.get(_start_url(course)))
    assert _location(response) != _declaration_url(course)
    assert _sittings() == (0, 0, 0)


@pytest.mark.django_db
def test_a_quiz_without_the_flag_redirects_to_form_start(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    form = _declaration_quiz()
    form.requires_declaration = False
    form.save()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    response = client.get(_declaration_url(course))

    assert _location(response) == _start_url(course)


@pytest.mark.django_db
def test_a_survey_redirects_to_form_start(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    form = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    response = client.get(_declaration_url(course))

    assert _location(response) == _start_url(course)


def _rejected_page(
    declaration_course: tuple[Course, Form, User],
    client: Client,
    **overrides: str,
) -> tuple[int, lxml.html.HtmlElement]:
    course, form, _user = declaration_course
    response = client.post(_declaration_url(course), _signature(form, **overrides))
    return response.status_code, lxml.html.fromstring(response.content)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param({"agreed": ""}, id="unticked_box"),
        pytest.param({"typed_name": ""}, id="blank_name"),
        pytest.param({"typed_name": "   "}, id="whitespace_name"),
        pytest.param({"text_hash": "stale"}, id="stale_hash"),
    ],
)
def test_a_rejected_signature_returns_422_and_stores_nothing(
    declaration_course: tuple[Course, Form, User],
    client: Client,
    overrides: dict[str, str],
) -> None:
    status, _document = _rejected_page(declaration_course, client, **overrides)

    assert status == 422
    assert _sittings() == (0, 0, 0)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("overrides", "field_id", "error_id"),
    [
        pytest.param({"agreed": ""}, "id_agreed", "agreed-error", id="unticked_box"),
        pytest.param(
            {"typed_name": ""}, "id_typed_name", "typed_name-error", id="blank_name"
        ),
        pytest.param(
            {"typed_name": "   "},
            "id_typed_name",
            "typed_name-error",
            id="whitespace_name",
        ),
    ],
)
def test_a_field_error_is_linked_to_its_input_and_takes_focus(
    declaration_course: tuple[Course, Form, User],
    client: Client,
    overrides: dict[str, str],
    field_id: str,
    error_id: str,
) -> None:
    _response, document = _rejected_page(declaration_course, client, **overrides)

    [error] = document.xpath(f'//*[@id="{error_id}"]')
    assert error.text_content().strip()
    [field] = document.xpath(f'//*[@id="{field_id}"]')
    assert field.get("aria-invalid") == "true"
    assert error_id in field.get("aria-describedby").split()
    assert field.get("autofocus") is not None


@pytest.mark.django_db
def test_the_unticked_box_error_shares_a_group_with_its_tick_box(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    """The error used to be a separate form child, so a full section gap opened
    between the tick box and its error."""
    _response, document = _rejected_page(declaration_course, client, agreed="")

    [box] = document.xpath('//*[@id="id_agreed"]')
    [error] = document.xpath('//*[@id="agreed-error"]')
    group = error.getparent()
    assert group in box.iterancestors()
    assert group.tag != "form"


@pytest.mark.django_db
def test_the_first_field_in_error_alone_takes_focus(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    _response, document = _rejected_page(
        declaration_course, client, agreed="", typed_name=""
    )

    # The shell's own dialogs carry autofocus on their buttons; they only take
    # focus once opened, so the page's own focus is what is outside them.
    [focused] = document.xpath("//*[@autofocus][not(ancestor::dialog)]")
    assert focused.get("id") == "id_agreed"


@pytest.mark.django_db
def test_a_rejected_box_keeps_the_typed_name(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    _response, document = _rejected_page(declaration_course, client, agreed="")

    [name] = document.xpath('//*[@id="id_typed_name"]')
    assert name.get("value") == "Thandi Nkosi"


@pytest.mark.django_db
def test_a_rejected_name_keeps_the_box_ticked(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    _response, document = _rejected_page(declaration_course, client, typed_name=" ")

    [box] = document.xpath('//*[@id="id_agreed"]')
    assert box.get("checked") is not None


@pytest.mark.django_db
def test_a_stale_text_hash_explains_the_change_and_clears_both_fields(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    _course, form, _user = declaration_course

    _response, document = _rejected_page(declaration_course, client, text_hash="stale")

    assert document.xpath('//*[@data-testid="declaration-changed"]')
    [box] = document.xpath('//*[@id="id_agreed"]')
    [name] = document.xpath('//*[@id="id_typed_name"]')
    [hidden] = document.xpath('//input[@name="text_hash"]')
    assert box.get("checked") is None
    assert name.get("value") is None
    assert hidden.get("value") == declaration_text_hash(
        form.effective_declaration_text()
    )


@pytest.mark.django_db
def test_a_signature_without_a_text_hash_is_treated_as_a_changed_declaration(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, _user = declaration_course
    signature = _signature(form)
    del signature["text_hash"]

    response = client.post(_declaration_url(course), signature)

    assert response.status_code == 422
    document = lxml.html.fromstring(response.content)
    assert document.xpath('//*[@data-testid="declaration-changed"]')
    [hidden] = document.xpath('//input[@name="text_hash"]')
    assert hidden.get("value") == declaration_text_hash(
        form.effective_declaration_text()
    )
    assert _sittings() == (0, 0, 0)


@pytest.mark.django_db
def test_a_field_error_shows_no_changed_callout(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    _response, document = _rejected_page(declaration_course, client, agreed="")

    assert not document.xpath('//*[@data-testid="declaration-changed"]')


def _exit_url(course: Course, index: int = 1) -> str:
    return reverse(
        "learner_interface:form_submit_and_exit", kwargs=_kwargs(course, index)
    )


def _answer_post(form: Form) -> dict[str, str]:
    question = FormQuestion.objects.get(form_page__form=form)
    option = question.options.get(correct=True)
    return {f"question_{question.id}": str(option.pk)}


@pytest.mark.django_db
def test_form_fill_page_get_sends_an_unsigned_sitting_to_the_declaration_and_writes_nothing(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = declaration_course
    sitting = form_attempt(course, user, form)

    response = client.get(_page_one_url(course))

    assert _location(response) == _declaration_url(course)
    sitting.refresh_from_db()
    assert sitting.served_paper is None
    assert sitting.completed_time is None


@pytest.mark.django_db
def test_form_fill_page_post_on_an_unsigned_sitting_saves_no_answers(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = declaration_course
    sitting = form_attempt(course, user, form)

    response = client.post(_page_one_url(course), _answer_post(form))

    assert _location(response) == _declaration_url(course)
    sitting.refresh_from_db()
    assert sitting.served_paper is None
    assert sitting.completed_time is None
    assert not sitting.answers.exists()


@pytest.mark.django_db
def test_form_save_and_exit_saves_nothing_for_an_unsigned_sitting(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    form = _declaration_quiz(submit_on_exit=False)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    sitting = form_attempt(course, user, form)

    response = client.post(
        reverse("learner_interface:form_save_and_exit", kwargs=_kwargs(course)),
        {"page_number": "1", **_answer_post(form)},
    )

    assert _location(response) == _declaration_url(course)
    sitting.refresh_from_db()
    assert sitting.completed_time is None
    assert sitting.served_paper is None
    assert not sitting.answers.exists()


@pytest.mark.django_db
def test_form_submit_and_exit_sends_an_unsigned_sitting_to_the_declaration(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    form = _declaration_quiz(submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    sitting = form_attempt(course, user, form)

    response = client.post(_exit_url(course))

    assert _location(response) == _declaration_url(course)
    sitting.refresh_from_db()
    assert sitting.completed_time is None
    assert sitting.served_paper is None


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_form_submit_and_exit_finalises_an_unsigned_sitting_of_a_closed_quiz(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    form = _declaration_quiz(submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    set_due_date(course, form, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, close_items="on")
    client.force_login(user)
    sitting = form_attempt(course, user, form)

    client.post(_exit_url(course))

    sitting.refresh_from_db()
    assert sitting.completed_time is not None
    assert FormDeclaration.objects.count() == 0


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 9, 1, 10, 0, tzinfo=UTC), tick=False)
def test_form_submit_and_exit_finalises_an_unsigned_sitting_after_access_ended(
    mock_site_context: object,
) -> None:
    user = UserFactory()
    course = CourseFactory(time_limit_days=30)
    form = _declaration_quiz(submit_on_exit=True)
    course.items.create(child=form, order=0)
    CourseDeadlineConfigFactory(course=course, end_course_access="on")
    course_progress_record(
        course, user, created_at=datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
    )
    sitting = form_attempt(course, user, form)
    client = Client()
    client.force_login(user)

    client.post(_exit_url(course))

    sitting.refresh_from_db()
    assert sitting.completed_time is not None
    assert FormDeclaration.objects.count() == 0


@pytest.mark.django_db
def test_signing_from_continue_form_keeps_the_unsigned_sitting(
    declaration_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = declaration_course
    sitting = form_attempt(course, user, form)
    start_time = sitting.start_time

    client.post(_declaration_url(course), _signature(form))

    kept = FormProgress.objects.get()
    assert kept.pk == sitting.pk
    assert kept.start_time == start_time
    assert FormDeclaration.objects.get().form_progress == kept


@pytest.mark.django_db
def test_a_signed_sitting_goes_through_both_routes(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    form = _declaration_quiz(submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    sitting = form_attempt(course, user, form)
    FormDeclarationFactory(form_progress=sitting)

    page = client.get(_page_one_url(course))
    exit_response = client.post(_exit_url(course))

    assert page.status_code == 200
    assert _location(exit_response) == reverse(
        "learner_interface:course_form_complete", kwargs=_kwargs(course)
    )
    sitting.refresh_from_db()
    assert sitting.completed_time is not None
