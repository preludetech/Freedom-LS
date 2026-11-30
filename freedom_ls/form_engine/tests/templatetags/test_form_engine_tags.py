from __future__ import annotations

import pytest

from django.contrib.sites.models import Site
from django.http import HttpRequest
from django.template import Context, Template
from django.template.loader import render_to_string
from django.test import RequestFactory

from freedom_ls.form_engine.conditions import SittingPath, served_path
from freedom_ls.form_engine.enums import QuestionType
from freedom_ls.form_engine.factories import (
    FormPageFactory,
    FormProgressFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
    served_paper_of,
)
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormQuestion,
    QuestionOption,
    save_question_version,
)
from freedom_ls.form_engine.templatetags.form_engine_tags import (
    answer_display,
    phone_field_state,
    question_options,
)
from freedom_ls.form_engine.tests.helpers import revise_to_version_two, versioned_quiz
from freedom_ls.form_engine.typed_answers import RejectedAnswer

# The `answer_display` filter: a stored answer rendered for a reader.


@pytest.mark.parametrize(
    ("question_type", "text_answer", "expected"),
    [
        (QuestionType.DATE, "1987-03-14", "March 14, 1987"),
        (QuestionType.TIME, "14:30", "2:30 p.m."),
        (QuestionType.SHORT_TEXT, "Freda", "Freda"),
        (QuestionType.PHONE, "+27821234567", "+27 82 123 4567"),
        (QuestionType.PHONE, "082 123 4567", "082 123 4567"),
    ],
)
def test_answer_display_delegates_to_format_answer(
    question_type: str, text_answer: str, expected: str
) -> None:
    assert answer_display(text_answer, question_type) == expected


def test_answer_display_falls_back_to_the_raw_string_when_it_will_not_parse() -> None:
    """A row written before `date` existed, or under a question whose `type`
    changed afterwards, still has to render as something.
    """
    assert answer_display("banana", QuestionType.DATE) == "banana"


def test_a_non_string_text_answer_renders_harmlessly_rather_than_raising() -> None:
    """A template variable never added to the context resolves to the empty
    string, not `None` -- the filter must not raise mid-render.
    """
    assert answer_display(None, QuestionType.DATE) == ""


def test_a_non_string_question_type_renders_the_raw_answer() -> None:
    assert answer_display("Freda", None) == "Freda"


def test_answer_display_renders_through_a_template() -> None:
    rendered = Template(
        "{% load form_engine_tags %}{{ text_answer|answer_display:question_type }}"
    ).render(Context({"text_answer": "1987-03-14", "question_type": QuestionType.DATE}))

    assert rendered == "March 14, 1987"


# `form_engine/question.html` is the one rendering of a question, shared by the
# exam runner and the application shell. These pin the type ladder: each type gets
# its own input, and an unhandled type is called out rather than rendering blank.


def _render(
    question: FormQuestion,
    rejected_answers: dict | None = None,
) -> str:
    return render_to_string(
        "form_engine/question.html",
        {
            "question": question,
            "existing_answers": {},
            "rejected_answers": rejected_answers or {},
        },
    )


@pytest.mark.django_db
def test_question_posts_the_version_it_was_rendered_on(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="short_text", order=0
    )
    version = save_question_version(question, [], "c1").version
    assert version is not None

    markup = render_to_string(
        "form_engine/question.html",
        {
            "question": question,
            "existing_answers": {},
            "rejected_answers": {},
            "rendered_versions": {question.id: version},
        },
    )

    assert f'name="rendered_version_{question.id}" value="{version.id}"' in markup


@pytest.mark.django_db
def test_read_only_question_posts_no_rendered_version(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="short_text", order=0
    )
    version = save_question_version(question, [], "c1").version

    markup = render_to_string(
        "form_engine/question.html",
        {
            "question": question,
            "existing_answers": {},
            "rejected_answers": {},
            "rendered_versions": {question.id: version},
            "read_only": True,
        },
    )

    assert "rendered_version_" not in markup


@pytest.mark.django_db
def test_file_question_sends_its_rendered_version_with_the_upload(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="file_upload", order=0
    )
    form_progress = FormProgressFactory(form=page.form)

    markup = render_to_string(
        "form_engine/question.html",
        {
            "question": question,
            "form_progress": form_progress,
            "existing_answers": {},
            "rejected_answers": {},
        },
    )

    assert f"hx-include=\"[name='rendered_version_{question.id}']\"" in markup


@pytest.mark.django_db
def test_number_question_renders_a_number_input(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, type="number", order=0)

    markup = _render(question)

    assert 'type="number"' in markup


@pytest.mark.django_db
def test_short_text_question_renders_a_text_input(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="short_text", order=0
    )

    markup = _render(question)

    assert 'type="text"' in markup


@pytest.mark.django_db
def test_unhandled_question_type_is_called_out(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="not_a_real_type", order=0
    )

    markup = _render(question)

    assert "ERROR! UNHANDLED FORM TYPE" in markup


@pytest.mark.django_db
def test_date_question_renders_a_date_input(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, type="date", order=0)

    markup = _render(question)

    assert 'type="date"' in markup


@pytest.mark.django_db
def test_time_question_renders_a_time_input(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, type="time", order=0)

    markup = _render(question)

    assert 'type="time"' in markup


@pytest.mark.django_db
def test_email_question_renders_an_email_input(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, type="email", order=0)

    markup = _render(question)

    assert 'type="email"' in markup


@pytest.mark.django_db
def test_url_question_renders_a_text_input_with_a_url_inputmode(mock_site_context):
    """A schemeless address is a valid answer -- `answer_error` prepends
    `https://` before validating, the way `forms.URLField` does -- but a native
    url input refuses to submit one, so nothing the server allows ever reaches
    it. The keyboard hint stays; the native check goes.
    """
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, type="url", order=0)

    markup = _render(question)

    assert 'type="text"' in markup
    assert 'inputmode="url"' in markup
    assert 'type="url"' not in markup


@pytest.mark.django_db
def test_phone_question_renders_a_tel_input(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, type="phone", order=0)

    markup = _render(question)

    assert 'type="tel"' in markup


def _phone_context(question: FormQuestion, **extra: object) -> Context:
    return Context({"question": question, "existing_answers": {}, **extra})


def _british_browser_request() -> HttpRequest:
    return RequestFactory().get("/", HTTP_ACCEPT_LANGUAGE="en-GB")


@pytest.mark.django_db
def test_phone_field_state_returns_the_rejected_country_and_text(mock_site_context):
    question = FormQuestionFactory(type="phone")
    rejected = RejectedAnswer(text="hello", message="m", country="ZA")

    state = phone_field_state(_phone_context(question, rejected=rejected))

    assert (state["country"], state["number"]) == ("ZA", "hello")


@pytest.mark.django_db
def test_phone_field_state_keeps_a_rejected_empty_country_empty(mock_site_context):
    question = FormQuestionFactory(type="phone")
    rejected = RejectedAnswer(text="082 123 4567", message="m", country="")

    state = phone_field_state(_phone_context(question, rejected=rejected))

    assert state["country"] == ""


@pytest.mark.django_db
def test_phone_field_state_shows_a_stored_legacy_answer_as_typed(mock_site_context):
    question = FormQuestionFactory(type="phone")
    answer = QuestionAnswerFactory(question=question, text_answer="082 123 4567")

    state = phone_field_state(
        _phone_context(question, existing_answers={question.id: answer})
    )

    assert (state["country"], state["number"]) == ("", "082 123 4567")


@pytest.mark.django_db
def test_phone_field_state_refills_the_country_and_the_number_after_its_calling_code(
    mock_site_context,
):
    question = FormQuestionFactory(type="phone")
    answer = QuestionAnswerFactory(question=question, text_answer="+27821234567")

    state = phone_field_state(
        _phone_context(question, existing_answers={question.id: answer})
    )

    assert (state["country"], state["number"]) == ("ZA", "82 123 4567")


@pytest.mark.django_db
def test_phone_field_state_prefers_a_rejected_answer_over_a_stored_one(
    mock_site_context,
):
    question = FormQuestionFactory(type="phone")
    answer = QuestionAnswerFactory(question=question, text_answer="+27821234567")
    rejected = RejectedAnswer(text="hello", message="m", country="GB")

    state = phone_field_state(
        _phone_context(
            question, rejected=rejected, existing_answers={question.id: answer}
        )
    )

    assert (state["country"], state["number"]) == ("GB", "hello")


@pytest.mark.django_db
def test_phone_field_state_keeps_a_rejected_country_over_stored_and_browser(
    mock_site_context,
):
    question = FormQuestionFactory(type="phone")
    answer = QuestionAnswerFactory(question=question, text_answer="+27821234567")
    rejected = RejectedAnswer(text="hello", message="m", country="FR")

    state = phone_field_state(
        _phone_context(
            question,
            rejected=rejected,
            existing_answers={question.id: answer},
            request=_british_browser_request(),
        )
    )

    assert state["country"] == "FR"


@pytest.mark.django_db
def test_phone_field_state_keeps_a_rejected_empty_country_over_the_browser(
    mock_site_context,
):
    question = FormQuestionFactory(type="phone")
    rejected = RejectedAnswer(text="082 123 4567", message="m", country="")

    state = phone_field_state(
        _phone_context(question, rejected=rejected, request=_british_browser_request())
    )

    assert state["country"] == ""


@pytest.mark.django_db
def test_phone_field_state_prefers_a_stored_country_over_the_browser(
    mock_site_context,
):
    question = FormQuestionFactory(type="phone")
    answer = QuestionAnswerFactory(question=question, text_answer="+27821234567")

    state = phone_field_state(
        _phone_context(
            question,
            existing_answers={question.id: answer},
            request=_british_browser_request(),
        )
    )

    assert state["country"] == "ZA"


@pytest.mark.django_db
def test_phone_field_state_preselects_the_browser_country_without_an_answer(
    mock_site_context,
):
    question = FormQuestionFactory(type="phone")

    state = phone_field_state(
        _phone_context(question, request=_british_browser_request())
    )

    assert (state["country"], state["number"]) == ("GB", "")


def _american_browser_post(question: FormQuestion, country: str) -> HttpRequest:
    return RequestFactory().post(
        "/",
        {f"phone_country_{question.id}": country, f"question_{question.id}": ""},
        HTTP_ACCEPT_LANGUAGE="en-US",
    )


@pytest.mark.django_db
def test_phone_field_state_keeps_the_submitted_country_beside_a_blank_number(
    mock_site_context: Site,
) -> None:
    question = FormQuestionFactory(type="phone")

    state = phone_field_state(
        _phone_context(question, request=_american_browser_post(question, "ZA"))
    )

    assert (state["country"], state["number"]) == ("ZA", "")


@pytest.mark.django_db
def test_phone_field_state_keeps_a_submitted_empty_country_over_the_browser(
    mock_site_context: Site,
) -> None:
    question = FormQuestionFactory(type="phone")

    state = phone_field_state(
        _phone_context(question, request=_american_browser_post(question, ""))
    )

    assert state["country"] == ""


@pytest.mark.django_db
def test_phone_field_state_takes_the_browser_country_on_a_post_from_another_page(
    mock_site_context: Site,
) -> None:
    question = FormQuestionFactory(type="phone")
    request = RequestFactory().post("/", {}, HTTP_ACCEPT_LANGUAGE="en-GB")

    state = phone_field_state(_phone_context(question, request=request))

    assert state["country"] == "GB"


@pytest.mark.django_db
def test_phone_field_state_leaves_a_legacy_answer_without_a_country(
    mock_site_context,
):
    question = FormQuestionFactory(type="phone")
    answer = QuestionAnswerFactory(question=question, text_answer="082 123 4567")

    state = phone_field_state(
        _phone_context(
            question,
            existing_answers={question.id: answer},
            request=_british_browser_request(),
        )
    )

    assert state["country"] == ""


@pytest.mark.django_db
def test_phone_field_state_without_a_request_selects_no_country(mock_site_context):
    question = FormQuestionFactory(type="phone")

    state = phone_field_state(_phone_context(question))

    assert state["country"] == ""


@pytest.mark.django_db
def test_phone_field_state_without_a_request_keeps_a_rejected_country(
    mock_site_context,
):
    question = FormQuestionFactory(type="phone")
    rejected = RejectedAnswer(text="hello", message="m", country="ZA")

    state = phone_field_state(_phone_context(question, rejected=rejected))

    assert state["country"] == "ZA"


@pytest.mark.django_db
def test_phone_question_renders_the_stored_country_as_selected(mock_site_context):
    question = FormQuestionFactory(type="phone")
    answer = QuestionAnswerFactory(question=question, text_answer="+27821234567")

    markup = render_to_string(
        "form_engine/question.html",
        {
            "question": question,
            "existing_answers": {question.id: answer},
            "rejected_answers": {},
        },
    )

    assert '<option value="ZA" selected>' in markup


@pytest.mark.django_db
def test_phone_question_renders_a_labelled_country_select(mock_site_context):
    question = FormQuestionFactory(type="phone")

    markup = _render(question)

    assert f'<label for="phone_country_{question.id}">Country</label>' in markup
    assert f'<select id="phone_country_{question.id}"' in markup
    assert f'name="phone_country_{question.id}"' in markup


@pytest.mark.django_db
def test_phone_country_select_name_is_outside_the_question_prefix(mock_site_context):
    question = FormQuestionFactory(type="phone")

    markup = _render(question)

    assert f'name="question_{question.id}"' in markup
    assert 'name="question_phone_country' not in markup


@pytest.mark.django_db
def test_phone_question_renders_a_labelled_number_input(mock_site_context):
    question = FormQuestionFactory(type="phone")

    markup = _render(question)

    assert f'<label for="question_{question.id}">Phone number</label>' in markup
    assert 'autocomplete="tel"' in markup


@pytest.mark.django_db
def test_phone_country_select_starts_on_an_empty_choose_a_country_option(
    mock_site_context,
):
    question = FormQuestionFactory(type="phone")

    markup = _render(question)

    assert '<option value="">Choose a country</option>' in markup


@pytest.mark.django_db
def test_read_only_phone_question_disables_both_controls(mock_site_context):
    question = FormQuestionFactory(type="phone")

    markup = render_to_string(
        "form_engine/question.html",
        {
            "question": question,
            "existing_answers": {},
            "rejected_answers": {},
            "read_only": True,
        },
    )

    assert markup.count("disabled") == 2


@pytest.mark.django_db
def test_rejected_phone_answer_points_the_number_input_at_the_error(
    mock_site_context,
):
    question = FormQuestionFactory(type="phone")
    rejected = RejectedAnswer(text="hello", message="Bad number", country="ZA")

    markup = _render(question, rejected_answers={question.id: rejected})

    assert (
        f'aria-describedby="question_{question.id}_hint question_{question.id}_error"'
        in markup
    )
    assert f'id="question_{question.id}_error"' in markup


@pytest.mark.django_db
def test_phone_number_input_is_described_by_its_example_hint(mock_site_context):
    question = FormQuestionFactory(type="phone")

    markup = _render(question)

    assert f'aria-describedby="question_{question.id}_hint"' in markup
    assert f'id="question_{question.id}_hint"' in markup


@pytest.mark.django_db
def test_phone_hint_shows_the_selected_country_example_without_javascript(
    mock_site_context,
):
    question = FormQuestionFactory(type="phone")
    answer = QuestionAnswerFactory(question=question, text_answer="+27821234567")

    markup = render_to_string(
        "form_engine/question.html",
        {
            "question": question,
            "existing_answers": {question.id: answer},
            "rejected_answers": {},
        },
    )

    assert '<span x-text="example">71 123 4567</span>' in markup


@pytest.mark.django_db
def test_phone_field_state_has_no_example_without_a_country(mock_site_context):
    question = FormQuestionFactory(type="phone")

    state = phone_field_state(_phone_context(question))

    assert state["example"] == ""


@pytest.mark.django_db
def test_phone_field_state_gives_the_example_for_the_selected_country(
    mock_site_context,
):
    question = FormQuestionFactory(type="phone")

    state = phone_field_state(
        _phone_context(question, request=_british_browser_request())
    )

    assert state["example"] == "7400 123456"


@pytest.mark.django_db
def test_dropdown_question_renders_a_select_with_its_options(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="dropdown", order=0
    )
    QuestionOptionFactory(question=question, text="Alpha", order=0)
    QuestionOptionFactory(question=question, text="Beta", order=1)

    markup = _render(question)

    assert f'<select id="question_{question.id}"' in markup
    assert ">Alpha</option>" in markup
    assert ">Beta</option>" in markup


@pytest.mark.django_db
def test_number_question_with_bounds_renders_min_and_max_attributes(
    mock_site_context,
):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="number", order=0, min="0", max="70"
    )

    markup = _render(question)

    assert 'min="0"' in markup
    assert 'max="70"' in markup


@pytest.mark.django_db
def test_a_whole_number_question_renders_a_step_of_one(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, type="number", order=0)

    markup = _render(question)

    assert 'step="1"' in markup


@pytest.mark.django_db
def test_a_number_question_allowing_decimals_renders_a_matching_step(
    mock_site_context,
):
    """Without it the browser's default step of 1 refuses the very decimals
    the author just allowed."""
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="number", order=0, decimal_places=2
    )

    markup = _render(question)

    assert 'step="0.01"' in markup


@pytest.mark.django_db
def test_a_non_number_question_renders_no_step(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="short_text", order=0
    )

    markup = _render(question)

    assert "step=" not in markup


@pytest.mark.django_db
def test_rejected_answer_renders_error_with_matching_aria_attributes(
    mock_site_context,
):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, type="email", order=0)
    rejected = RejectedAnswer(
        text="not-an-email", message="Enter a valid email address."
    )

    markup = _render(question, rejected_answers={question.id: rejected})

    error_id = f"question_{question.id}_error"
    assert f'aria-describedby="{error_id}"' in markup
    assert 'aria-invalid="true"' in markup
    assert f'id="{error_id}"' in markup
    assert rejected.message in markup


@pytest.mark.django_db
def test_rejected_answer_text_comes_back_in_the_input_value(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, type="email", order=0)
    rejected = RejectedAnswer(
        text="not-an-email", message="Enter a valid email address."
    )

    markup = _render(question, rejected_answers={question.id: rejected})

    assert 'value="not-an-email"' in markup


@pytest.mark.django_db
def test_no_error_rendered_when_rejected_answers_is_empty(mock_site_context):
    page = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, type="email", order=0)

    markup = _render(question, rejected_answers={})

    assert "aria-invalid" not in markup
    assert f"question_{question.id}_error" not in markup


@pytest.fixture
def served_options(mock_site_context: object) -> tuple[FormQuestion, SittingPath]:
    """A multiple-choice question whose sitting is served its options reversed."""
    page: FormPage = FormPageFactory(order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="multiple_choice", order=0
    )
    alpha: QuestionOption = QuestionOptionFactory(
        question=question, text="Alpha", order=0
    )
    beta: QuestionOption = QuestionOptionFactory(
        question=question, text="Beta", order=1
    )
    paper = served_paper_of([(page, [question])], {question: [beta, alpha]})
    return question, served_path(page.form, paper)


@pytest.mark.django_db
def test_question_options_follow_the_served_order_when_a_path_is_in_the_context(
    served_options,
):
    question, path = served_options

    options = question_options(Context({"question": question, "sitting_path": path}))

    assert [option.text for option in options] == ["Beta", "Alpha"]


@pytest.mark.django_db
def test_question_options_are_authored_order_when_no_path_is_in_the_context(
    served_options,
):
    question, _path = served_options

    options = question_options(Context({"question": question}))

    assert [option.text for option in options] == ["Alpha", "Beta"]


@pytest.mark.django_db
def test_question_options_prefer_revision_options_over_the_sitting_path(
    served_options,
) -> None:
    question, path = served_options
    authored = list(question.options.all())

    options = question_options(
        Context(
            {
                "question": question,
                "sitting_path": path,
                "revision_options": authored,
            }
        )
    )

    assert [option.text for option in options] == ["Alpha", "Beta"]


def test_quiz_time_limit_text_filter_renders_words() -> None:
    rendered = Template(
        "{% load form_engine_tags %}{{ m|quiz_time_limit_text }}"
    ).render(Context({"m": 90}))

    assert rendered == "1 hour 30 minutes"


@pytest.mark.django_db
def test_question_options_of_a_version_backed_question_with_a_path_are_the_versions(
    mock_site_context: object,
) -> None:
    quiz = versioned_quiz()
    revise_to_version_two(quiz)
    path = served_path(Form.objects.get(pk=quiz.form.pk), quiz.paper)
    (question,) = path.questions()

    options = question_options(Context({"question": question, "sitting_path": path}))

    assert [option.text for option in options] == ["Original right", "Original wrong"]


@pytest.mark.django_db
def test_question_options_of_a_version_backed_question_with_no_path_are_the_versions(
    mock_site_context: object,
) -> None:
    quiz = versioned_quiz()
    revise_to_version_two(quiz)
    path = served_path(Form.objects.get(pk=quiz.form.pk), quiz.paper)
    (question,) = path.questions()

    options = question_options(Context({"question": question}))

    assert [option.text for option in options] == ["Original right", "Original wrong"]
