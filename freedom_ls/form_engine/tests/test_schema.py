"""The pydantic schema is what an author's content files are validated against,
so it has to accept the same strategy and question-type vocabulary the models
do. These are the members application forms add.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from freedom_ls.content_base.schema import ContentType
from freedom_ls.form_engine.schema import (
    Condition,
    Form,
    FormContent,
    FormPage,
    FormQuestion,
    FormStrategy,
    QuestionType,
)


def test_unscored_form_validates_without_the_quiz_fields():
    form = Form.model_validate(
        {
            "content_type": "FORM",
            "file_path": "forms/application/form.md",
            "title": "Application form",
            "strategy": "UNSCORED",
        }
    )

    assert form.strategy == FormStrategy.UNSCORED


def test_form_carries_due_days_after_registration():
    form = Form.model_validate(
        {
            "content_type": "FORM",
            "file_path": "forms/application/form.md",
            "title": "Application form",
            "strategy": "UNSCORED",
            "due_days_after_registration": 21,
        }
    )

    assert form.due_days_after_registration == 21


def test_file_upload_question_validates():
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/1. documents.yaml",
            "question": "Upload a scan of your ID",
            "type": "file_upload",
        }
    )

    assert question.type == QuestionType.FILE_UPLOAD


def test_number_question_validates():
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/1. about-you.yaml",
            "question": "How many years of experience do you have?",
            "type": "number",
        }
    )

    assert question.type == QuestionType.NUMBER


def test_date_question_validates():
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/1. about-you.yaml",
            "question": "What is your date of birth?",
            "type": "date",
        }
    )

    assert question.type == QuestionType.DATE


def test_time_question_validates():
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/3. availability.yaml",
            "question": "What time can you start?",
            "type": "time",
        }
    )

    assert question.type == QuestionType.TIME


def test_email_question_validates():
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/1. about-you.yaml",
            "question": "What is your email address?",
            "type": "email",
        }
    )

    assert question.type == QuestionType.EMAIL


def test_url_question_validates():
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/1. about-you.yaml",
            "question": "Link to your portfolio?",
            "type": "url",
        }
    )

    assert question.type == QuestionType.URL


def test_phone_question_validates():
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/1. about-you.yaml",
            "question": "What is your phone number?",
            "type": "phone",
        }
    )

    assert question.type == QuestionType.PHONE


def test_dropdown_question_validates():
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/3. availability.yaml",
            "question": "Which region are you based in?",
            "type": "dropdown",
            "options": [
                {"text": "North", "value": 1},
                {"text": "South", "value": 2},
            ],
        }
    )

    assert question.type == QuestionType.DROPDOWN


def _question_with(**extra: object) -> FormQuestion:
    return FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/quiz/1. page.yaml",
            "question": "Which region?",
            "type": "multiple_choice",
            "options": [
                {"text": "North", "value": 1, "correct": True},
                {"text": "South", "value": 2},
            ],
            **extra,
        }
    )


def test_question_accepts_an_explanation() -> None:
    question = _question_with(explanation="North is **correct**.")

    assert question.explanation == "North is **correct**."


def test_question_accepts_no_explanation() -> None:
    question = _question_with()

    assert question.explanation is None


# min / max


def test_date_question_with_valid_min_and_max_validates():
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/1. about-you.yaml",
            "question": "What is your date of birth?",
            "type": "date",
            "min": "1930-01-01",
            "max": "2010-12-31",
        }
    )

    assert question.min == "1930-01-01"
    assert question.max == "2010-12-31"


def test_min_of_zero_coerces_to_a_string():
    """An unquoted `min: 0` in YAML resolves to a Python int, not a str."""
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/1. about-you.yaml",
            "question": "How many years of experience do you have?",
            "type": "number",
            "min": 0,
        }
    )

    assert question.min == "0"


def test_unquoted_date_bound_coerces_to_a_string():
    """An unquoted date in YAML resolves to a `datetime.date`, not a str."""
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/1. about-you.yaml",
            "question": "What is your date of birth?",
            "type": "date",
            "min": date(1930, 1, 1),
        }
    )

    assert question.min == "1930-01-01"


def test_min_on_an_email_question_is_refused():
    with pytest.raises(ValidationError):
        FormQuestion.model_validate(
            {
                "content_type": "FORM_QUESTION",
                "file_path": "forms/application/1. about-you.yaml",
                "question": "What is your email address?",
                "type": "email",
                "min": "1",
            }
        )


def test_min_that_does_not_parse_as_a_date_is_refused():
    with pytest.raises(ValidationError):
        FormQuestion.model_validate(
            {
                "content_type": "FORM_QUESTION",
                "file_path": "forms/application/1. about-you.yaml",
                "question": "What is your date of birth?",
                "type": "date",
                "min": "banana",
            }
        )


def test_unquoted_time_bound_turned_integer_by_yaml_is_refused():
    """YAML 1.1 reads an unquoted `09:05` as the base-60 integer 545, which
    coerces to the string "545" — not a valid time."""
    with pytest.raises(ValidationError):
        FormQuestion.model_validate(
            {
                "content_type": "FORM_QUESTION",
                "file_path": "forms/application/3. availability.yaml",
                "question": "What time can you start?",
                "type": "time",
                "max": 545,
            }
        )


def test_a_quoted_time_bound_carrying_seconds_validates():
    """`parse_time` accepts seconds, so a bound written with them is a real
    time the author quoted correctly — not the unquoted-YAML hazard the shape
    check exists to catch."""
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/3. availability.yaml",
            "question": "What time can you start?",
            "type": "time",
            "min": "09:00:00",
        }
    )

    assert question.min == "09:00:00"


def test_unquoted_time_bound_that_still_parses_is_refused():
    """The dangerous half of the same mistake. An unquoted `17:00` becomes the
    integer 1020, and `parse_time` accepts "1020" as ten past ten — so a parse
    check alone lets it through as a different time than the author wrote. It
    has to be refused on its shape."""
    with pytest.raises(ValidationError):
        FormQuestion.model_validate(
            {
                "content_type": "FORM_QUESTION",
                "file_path": "forms/application/3. availability.yaml",
                "question": "What time can you finish?",
                "type": "time",
                "max": 1020,
            }
        )


# decimal_places


def test_number_question_with_decimal_places_validates():
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/1. about-you.yaml",
            "question": "What hourly rate are you looking for?",
            "type": "number",
            "decimal_places": 2,
        }
    )

    assert question.decimal_places == 2


def test_a_number_question_defaults_to_whole_numbers():
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/1. about-you.yaml",
            "question": "How many years of experience do you have?",
            "type": "number",
        }
    )

    assert question.decimal_places == 0


def test_decimal_places_on_a_short_text_question_is_refused():
    with pytest.raises(ValidationError):
        FormQuestion.model_validate(
            {
                "content_type": "FORM_QUESTION",
                "file_path": "forms/application/1. about-you.yaml",
                "question": "Tell us about yourself",
                "type": "short_text",
                "decimal_places": 2,
            }
        )


def test_a_number_bound_finer_than_the_allowed_decimal_places_is_refused():
    """A `max` of 70.5 on a whole-number question is a bound no answer could
    ever sit against, so it is an authoring mistake, not a runtime one."""
    with pytest.raises(ValidationError):
        FormQuestion.model_validate(
            {
                "content_type": "FORM_QUESTION",
                "file_path": "forms/application/1. about-you.yaml",
                "question": "How many years of experience do you have?",
                "type": "number",
                "max": "70.5",
            }
        )


def _condition(**fields: str) -> Condition:
    return Condition.model_validate(fields)


def test_a_condition_with_both_equals_and_includes_is_rejected():
    with pytest.raises(ValidationError, match="exactly one of equals or includes"):
        _condition(question="employed", equals="yes", includes="no")


def test_a_condition_with_neither_equals_nor_includes_is_rejected():
    with pytest.raises(ValidationError, match="exactly one of equals or includes"):
        _condition(question="employed")


def test_an_integer_condition_literal_is_compared_as_text():
    condition = Condition.model_validate({"question": "age_band", "equals": 1})

    assert condition.equals == "1"


def test_a_boolean_condition_literal_is_rejected_with_a_hint_to_quote_it():
    with pytest.raises(ValidationError, match="Quote the"):
        Condition.model_validate({"question": "employed", "equals": True})


def test_the_boolean_literal_hint_does_not_suggest_quoting_true_or_false():
    """The hint used to tell the author to write "true", not the word they wrote."""
    with pytest.raises(ValidationError) as excinfo:
        Condition.model_validate({"question": "employed", "equals": True})

    message = str(excinfo.value)
    assert '"true"' not in message
    assert "yes" in message
    assert "quote" in message.lower()


def test_a_condition_with_an_unknown_key_is_rejected():
    with pytest.raises(ValidationError):
        Condition.model_validate(
            {"question": "employed", "equals": "yes", "not_equals": "no"}
        )


def test_the_literal_is_whichever_key_carried_it():
    assert _condition(question="q", includes="a").literal == "a"
    assert _condition(question="q", equals="b").literal == "b"


def test_a_slug_with_spaces_and_capitals_is_rejected():
    with pytest.raises(ValidationError):
        FormQuestion.model_validate(
            {
                "content_type": "FORM_QUESTION",
                "file_path": "forms/application/1. about-you.yaml",
                "question": "Are you employed?",
                "type": "short_text",
                "slug": "Bad Slug",
            }
        )


_WHEN = {"question": "employed", "equals": "yes"}


def test_a_page_accepts_when():
    page = FormPage.model_validate(
        {
            "content_type": "FORM_PAGE",
            "file_path": "forms/application/2. work.yaml",
            "title": "Work",
            "when": _WHEN,
        }
    )

    assert page.when == _condition(question="employed", equals="yes")


def test_a_question_accepts_when():
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/application/2. work.yaml",
            "question": "Where do you work?",
            "type": "short_text",
            "when": _WHEN,
        }
    )

    assert question.when == _condition(question="employed", equals="yes")


def test_a_content_block_accepts_when():
    content = FormContent.model_validate(
        {
            "content_type": "FORM_CONTENT",
            "file_path": "forms/application/2. work.yaml",
            "content": "Thanks",
            "when": _WHEN,
        }
    )

    assert content.when == _condition(question="employed", equals="yes")


def test_a_page_section_with_question_and_sections_is_a_form_question():
    page = FormPage.model_validate(
        {
            "content_type": "FORM_PAGE",
            "file_path": "forms/quiz/1. page.yaml",
            "title": "Page",
        }
    )

    derived = page.derive_content_type(
        {
            "question": "What is a part?",
            "type": "short_text",
            "sections": ["../part.yaml"],
        }
    )

    assert derived == ContentType.FORM_QUESTION


def test_a_page_entry_with_a_content_key_is_form_content() -> None:
    page = FormPage.model_validate(
        {
            "content_type": "FORM_PAGE",
            "file_path": "forms/quiz/1. page.yaml",
            "title": "Page",
        }
    )

    derived = page.derive_content_type({"content": "Read this first"})

    assert derived == ContentType.FORM_CONTENT


def test_a_form_with_sections_parses_them_as_paths():
    form = Form.model_validate(
        {
            "content_type": "FORM",
            "file_path": "forms/quiz/form.md",
            "title": "Quiz",
            "strategy": "QUIZ",
            "quiz_show_incorrect": True,
            "quiz_pass_percentage": 70,
            "sections": ["../part.yaml"],
        }
    )

    assert form.sections == [Path("../part.yaml")]


def test_a_form_with_a_bare_sections_key_is_rejected() -> None:
    with pytest.raises(ValidationError, match="sections: has no entries"):
        Form.model_validate(
            {
                "content_type": "FORM",
                "file_path": "forms/quiz/form.md",
                "title": "Quiz",
                "strategy": "QUIZ",
                "quiz_show_incorrect": True,
                "quiz_pass_percentage": 70,
                "sections": None,
            }
        )


def test_a_bare_sections_key_error_says_how_to_fix_it() -> None:
    with pytest.raises(ValidationError) as error:
        FormQuestion.model_validate(
            {
                "content_type": "FORM_QUESTION",
                "file_path": "forms/quiz/1. page.yaml",
                "question": "What is a part?",
                "type": "short_text",
                "sections": None,
            }
        )

    assert error.value.errors()[0]["msg"] == (
        "Value error, sections: has no entries. Write `sections: []` for none; on a "
        "question, remove the key to use the form's list."
    )


def test_a_question_with_a_bare_sections_key_is_rejected() -> None:
    with pytest.raises(ValidationError, match="sections: has no entries"):
        FormQuestion.model_validate(
            {
                "content_type": "FORM_QUESTION",
                "file_path": "forms/quiz/1. page.yaml",
                "question": "What is a part?",
                "type": "short_text",
                "sections": None,
            }
        )


def test_a_question_without_the_sections_key_parses() -> None:
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/quiz/1. page.yaml",
            "question": "What is a part?",
            "type": "short_text",
        }
    )

    assert question.sections is None


_KNOBS = ["shuffle_pages", "shuffle_questions", "shuffle_options"]


@pytest.mark.parametrize("knob", _KNOBS)
@pytest.mark.parametrize("strategy", ["UNSCORED", "CATEGORY_VALUE_SUM"])
def test_a_shuffle_knob_on_a_non_quiz_form_is_rejected(
    knob: str, strategy: str
) -> None:
    with pytest.raises(
        ValidationError, match=f"{knob} should only be set when strategy is QUIZ"
    ):
        Form.model_validate(
            {
                "content_type": "FORM",
                "file_path": "forms/survey/form.md",
                "title": "Survey",
                "strategy": strategy,
                knob: True,
            }
        )


@pytest.mark.parametrize("knob", _KNOBS)
def test_a_shuffle_knob_on_a_quiz_form_parses(knob: str) -> None:
    form = Form.model_validate(
        {
            "content_type": "FORM",
            "file_path": "forms/quiz/form.md",
            "title": "Quiz",
            "strategy": "QUIZ",
            "quiz_show_incorrect": True,
            "quiz_pass_percentage": 70,
            knob: True,
        }
    )

    assert getattr(form, knob) is True


@pytest.mark.parametrize("knob", _KNOBS)
def test_a_shuffle_knob_in_a_page_header_is_rejected(knob: str) -> None:
    with pytest.raises(ValidationError):
        FormPage.model_validate(
            {
                "content_type": "FORM_PAGE",
                "file_path": "forms/quiz/1. page.yaml",
                "title": "Page",
                knob: True,
            }
        )


_GROUPABLE = [
    pytest.param(
        FormQuestion,
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/quiz/1. page.yaml",
            "question": "What is a part?",
            "type": "short_text",
        },
        id="question",
    ),
    pytest.param(
        FormContent,
        {
            "content_type": "FORM_CONTENT",
            "file_path": "forms/quiz/1. page.yaml",
            "content": "Read this first",
        },
        id="content",
    ),
]


@pytest.mark.parametrize("group", ["", "   ", " a", "a ", "a" * 101])
@pytest.mark.parametrize(("model", "payload"), _GROUPABLE)
def test_a_blank_padded_or_overlong_group_is_rejected(
    model: type[FormQuestion | FormContent], payload: dict[str, str], group: str
) -> None:
    with pytest.raises(ValidationError):
        model.model_validate({**payload, "group": group})


def test_a_blank_group_error_says_how_to_fix_it() -> None:
    with pytest.raises(ValidationError) as error:
        FormQuestion.model_validate(
            {
                "content_type": "FORM_QUESTION",
                "file_path": "forms/quiz/1. page.yaml",
                "question": "What is a part?",
                "type": "short_text",
                "group": "  ",
            }
        )

    assert error.value.errors()[0]["msg"] == (
        "Value error, group is empty. Give it a name, or remove the key."
    )


def test_a_padded_group_error_names_the_group() -> None:
    with pytest.raises(ValidationError) as error:
        FormQuestion.model_validate(
            {
                "content_type": "FORM_QUESTION",
                "file_path": "forms/quiz/1. page.yaml",
                "question": "What is a part?",
                "type": "short_text",
                "group": " a",
            }
        )

    assert error.value.errors()[0]["msg"] == (
        'Value error, group " a" has leading or trailing spaces. Remove them.'
    )


@pytest.mark.parametrize(("model", "payload"), _GROUPABLE)
def test_a_group_name_parses(
    model: type[FormQuestion | FormContent], payload: dict[str, str]
) -> None:
    item = model.model_validate({**payload, "group": "a"})

    assert item.group == "a"


def test_a_locked_option_parses() -> None:
    question = FormQuestion.model_validate(
        {
            "content_type": "FORM_QUESTION",
            "file_path": "forms/quiz/1. page.yaml",
            "question": "Pick one",
            "type": "multiple_choice",
            "options": [
                {"text": "A", "value": 1, "locked": True},
                {"text": "B", "value": 2},
            ],
        }
    )

    assert [o.locked for o in question.options or []] == [True, False]


def _page_with_draw(draw: int) -> FormPage:
    return FormPage.model_validate(
        {
            "content_type": "FORM_PAGE",
            "file_path": "forms/quiz/1. page.yaml",
            "title": "Page",
            "draw": draw,
        }
    )


def test_a_page_accepts_a_positive_draw() -> None:
    assert _page_with_draw(3).draw == 3


@pytest.mark.parametrize("draw", [0, -1])
def test_a_page_rejects_a_draw_below_one(draw: int) -> None:
    with pytest.raises(ValidationError):
        _page_with_draw(draw)


@pytest.mark.parametrize(
    ("draw", "message"),
    [
        (None, "draw: has no value"),
        (True, "draw must be a whole number"),
        (False, "draw must be a whole number"),
        (2.0, "draw must be a whole number"),
        (2.5, "draw must be a whole number"),
    ],
)
def test_a_page_rejects_a_bare_boolean_or_decimal_draw(
    draw: object, message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        FormPage.model_validate(
            {
                "content_type": "FORM_PAGE",
                "file_path": "forms/quiz/1. page.yaml",
                "title": "Page",
                "draw": draw,
            }
        )


def test_a_page_without_a_draw_key_has_no_draw() -> None:
    page = FormPage.model_validate(
        {
            "content_type": "FORM_PAGE",
            "file_path": "forms/quiz/1. page.yaml",
            "title": "Page",
        }
    )

    assert page.draw is None


def test_a_quiz_accepts_the_declaration_keys() -> None:
    form = Form.model_validate(
        {
            "content_type": "FORM",
            "file_path": "forms/quiz/form.md",
            "title": "Quiz",
            "strategy": "QUIZ",
            "quiz_show_incorrect": True,
            "quiz_pass_percentage": 70,
            "requires_declaration": True,
            "declaration_text": "I did this myself.",
        }
    )

    assert (form.requires_declaration, form.declaration_text) == (
        True,
        "I did this myself.",
    )


def test_a_form_without_the_declaration_keys_defaults_them_off_and_empty() -> None:
    form = Form.model_validate(
        {
            "content_type": "FORM",
            "file_path": "forms/quiz/form.md",
            "title": "Quiz",
            "strategy": "QUIZ",
            "quiz_show_incorrect": True,
            "quiz_pass_percentage": 70,
        }
    )

    assert (form.requires_declaration, form.declaration_text) == (False, "")


def _declaration_form(**fields: object) -> dict[str, object]:
    return {
        "content_type": "FORM",
        "file_path": "forms/declaration/form.md",
        "title": "Declaration",
        **fields,
    }


@pytest.mark.parametrize("strategy", ["UNSCORED", "CATEGORY_VALUE_SUM"])
def test_requires_declaration_on_a_non_quiz_form_is_rejected(strategy: str) -> None:
    with pytest.raises(
        ValidationError,
        match="requires_declaration should only be set when strategy is QUIZ",
    ):
        Form.model_validate(
            _declaration_form(strategy=strategy, requires_declaration=True)
        )


@pytest.mark.parametrize("strategy", ["UNSCORED", "CATEGORY_VALUE_SUM"])
def test_declaration_text_on_a_non_quiz_form_is_rejected(strategy: str) -> None:
    with pytest.raises(
        ValidationError,
        match="declaration_text should only be set when strategy is QUIZ",
    ):
        Form.model_validate(
            _declaration_form(strategy=strategy, declaration_text="I confirm.")
        )


def test_declaration_text_without_requires_declaration_on_a_quiz_is_rejected() -> None:
    with pytest.raises(
        ValidationError,
        match="declaration_text should only be set when requires_declaration is true",
    ):
        Form.model_validate(
            _declaration_form(
                strategy="QUIZ",
                quiz_show_incorrect=True,
                quiz_pass_percentage=70,
                declaration_text="I confirm.",
            )
        )


def test_a_quiz_with_requires_declaration_and_text_parses() -> None:
    form = Form.model_validate(
        _declaration_form(
            strategy="QUIZ",
            quiz_show_incorrect=True,
            quiz_pass_percentage=70,
            requires_declaration=True,
            declaration_text="I confirm.",
        )
    )

    assert form.requires_declaration is True
    assert form.declaration_text == "I confirm."


def _quiz_with_limit(**extra: object) -> dict[str, object]:
    return {
        "content_type": "FORM",
        "file_path": "forms/quiz/form.md",
        "title": "Quiz",
        "strategy": "QUIZ",
        "quiz_show_incorrect": True,
        "quiz_pass_percentage": 70,
        **extra,
    }


def test_a_quiz_form_accepts_a_time_limit() -> None:
    form = Form.model_validate(_quiz_with_limit(time_limit_minutes=45))

    assert form.time_limit_minutes == 45


@pytest.mark.parametrize("strategy", ["UNSCORED", "CATEGORY_VALUE_SUM"])
def test_a_time_limit_on_a_non_quiz_form_is_rejected(strategy: str) -> None:
    with pytest.raises(
        ValidationError,
        match="time_limit_minutes should only be set when strategy is QUIZ",
    ):
        Form.model_validate(
            {
                "content_type": "FORM",
                "file_path": "forms/survey/form.md",
                "title": "Survey",
                "strategy": strategy,
                "time_limit_minutes": 30,
            }
        )


@pytest.mark.parametrize("minutes", [0, -5])
def test_a_time_limit_of_zero_or_less_is_rejected(minutes: int) -> None:
    with pytest.raises(ValidationError):
        Form.model_validate(_quiz_with_limit(time_limit_minutes=minutes))


def test_a_quiz_form_accepts_a_course_learning_minimum() -> None:
    form = Form.model_validate(_quiz_with_limit(minimum_course_learning_minutes=90))

    assert form.minimum_course_learning_minutes == 90


@pytest.mark.parametrize("strategy", ["UNSCORED", "CATEGORY_VALUE_SUM"])
def test_a_course_learning_minimum_on_a_non_quiz_form_is_rejected(
    strategy: str,
) -> None:
    with pytest.raises(
        ValidationError,
        match="minimum_course_learning_minutes should only be set when strategy is QUIZ",
    ):
        Form.model_validate(
            {
                "content_type": "FORM",
                "file_path": "forms/survey/form.md",
                "title": "Survey",
                "strategy": strategy,
                "minimum_course_learning_minutes": 30,
            }
        )


def test_a_course_learning_minimum_of_zero_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Form.model_validate(_quiz_with_limit(minimum_course_learning_minutes=0))


def test_max_attempts_defaults_to_no_limit() -> None:
    form = Form.model_validate(_quiz_with_limit())

    assert form.max_attempts == 0


def test_a_quiz_form_accepts_max_attempts() -> None:
    form = Form.model_validate(_quiz_with_limit(max_attempts=3))

    assert form.max_attempts == 3


@pytest.mark.parametrize("strategy", ["UNSCORED", "CATEGORY_VALUE_SUM"])
def test_max_attempts_on_a_non_quiz_form_is_rejected(strategy: str) -> None:
    with pytest.raises(
        ValidationError,
        match="max_attempts should only be set when strategy is QUIZ",
    ):
        Form.model_validate(
            {
                "content_type": "FORM",
                "file_path": "forms/survey/form.md",
                "title": "Survey",
                "strategy": strategy,
                "max_attempts": 3,
            }
        )


def test_a_zero_max_attempts_on_a_non_quiz_form_is_accepted() -> None:
    form = Form.model_validate(
        {
            "content_type": "FORM",
            "file_path": "forms/survey/form.md",
            "title": "Survey",
            "strategy": "UNSCORED",
            "max_attempts": 0,
        }
    )

    assert form.max_attempts == 0


@pytest.mark.parametrize("value", [32768, -1, True, 2.0])
def test_an_invalid_max_attempts_is_rejected(value: object) -> None:
    with pytest.raises(ValidationError):
        Form.model_validate(_quiz_with_limit(max_attempts=value))


def test_retry_wait_minutes_defaults_to_no_wait() -> None:
    form = Form.model_validate(_quiz_with_limit())

    assert form.retry_wait_minutes == []


def test_retry_wait_minutes_on_a_non_quiz_form_is_rejected() -> None:
    with pytest.raises(
        ValidationError,
        match="retry_wait_minutes should only be set when strategy is QUIZ",
    ):
        Form.model_validate(
            {
                "content_type": "FORM",
                "file_path": "forms/survey/form.md",
                "title": "Survey",
                "strategy": "UNSCORED",
                "retry_wait_minutes": [5],
            }
        )


@pytest.mark.parametrize("value", [[0], [-1], [True], [1.5], []])
def test_an_invalid_retry_wait_minutes_is_rejected(value: list[object]) -> None:
    with pytest.raises(ValidationError):
        Form.model_validate(_quiz_with_limit(retry_wait_minutes=value))


def test_a_retry_wait_of_one_year_is_accepted() -> None:
    form = Form.model_validate(_quiz_with_limit(retry_wait_minutes=[525600]))

    assert form.retry_wait_minutes == [525600]


def test_a_retry_wait_longer_than_one_year_is_rejected() -> None:
    with pytest.raises(
        ValidationError,
        match="retry_wait_minutes entries must be at most 525600",
    ):
        Form.model_validate(_quiz_with_limit(retry_wait_minutes=[5, 525601]))


def test_a_wait_list_without_a_cap_is_accepted() -> None:
    form = Form.model_validate(_quiz_with_limit(retry_wait_minutes=[5], max_attempts=0))

    assert form.retry_wait_minutes == [5]


def test_disturbance_defaults_to_none() -> None:
    form = Form.model_validate(_quiz_with_limit())

    assert form.disturbance == "none"


@pytest.mark.parametrize("value", ["none", "auto_fail", "auto_mark"])
def test_a_quiz_accepts_each_disturbance_value(value: str) -> None:
    form = Form.model_validate(_quiz_with_limit(disturbance=value))

    assert form.disturbance == value


@pytest.mark.parametrize("strategy", ["UNSCORED", "CATEGORY_VALUE_SUM"])
@pytest.mark.parametrize("value", ["auto_fail", "auto_mark"])
def test_a_disturbance_rule_on_a_non_quiz_form_is_rejected(
    strategy: str, value: str
) -> None:
    with pytest.raises(
        ValidationError,
        match="disturbance should only be set when strategy is QUIZ",
    ):
        Form.model_validate(
            {
                "content_type": "FORM",
                "file_path": "forms/survey/form.md",
                "title": "Survey",
                "strategy": strategy,
                "disturbance": value,
            }
        )


def test_a_none_disturbance_on_a_non_quiz_form_is_accepted() -> None:
    form = Form.model_validate(
        {
            "content_type": "FORM",
            "file_path": "forms/survey/form.md",
            "title": "Survey",
            "strategy": "UNSCORED",
            "disturbance": "none",
        }
    )

    assert form.disturbance == "none"


def test_auto_fail_with_a_zero_pass_mark_is_rejected() -> None:
    with pytest.raises(
        ValidationError,
        match="disturbance is auto_fail, so set quiz_pass_percentage above 0",
    ):
        Form.model_validate(
            _quiz_with_limit(disturbance="auto_fail", quiz_pass_percentage=0)
        )


def test_auto_mark_with_a_zero_pass_mark_is_accepted() -> None:
    form = Form.model_validate(
        _quiz_with_limit(disturbance="auto_mark", quiz_pass_percentage=0)
    )

    assert form.disturbance == "auto_mark"


def _presence_form(strategy: str = "UNSCORED", **fields: object) -> dict[str, object]:
    return {
        "content_type": "FORM",
        "file_path": "forms/timed/form.md",
        "title": "Timed form",
        "strategy": strategy,
        **fields,
    }


@pytest.mark.parametrize("strategy", ["UNSCORED", "CATEGORY_VALUE_SUM"])
def test_a_non_quiz_form_accepts_a_presence_rule(strategy: str) -> None:
    form = Form.model_validate(
        _presence_form(
            strategy,
            presence_timeout_seconds=150,
            presence_warning_seconds=30,
            presence_exit="logout",
        )
    )

    assert (
        form.presence_timeout_seconds,
        form.presence_warning_seconds,
        form.presence_exit,
    ) == (150, 30, "logout")


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"presence_warning_seconds": 30}, "need presence_timeout_seconds"),
        ({"presence_exit": "dashboard"}, "need presence_timeout_seconds"),
        (
            {"presence_timeout_seconds": 0, "presence_exit": "logout"},
            "presence_timeout_seconds is 0",
        ),
        (
            {"presence_timeout_seconds": 120, "presence_warning_seconds": 19},
            "at least 20",
        ),
        (
            {"presence_timeout_seconds": 120, "presence_warning_seconds": 200},
            "below 120",
        ),
        ({"presence_timeout_seconds": 20}, "below 20"),
    ],
)
def test_a_form_refuses_an_inconsistent_presence_rule(
    fields: dict[str, object], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        Form.model_validate(_presence_form(**fields))


def test_a_form_with_the_rule_off_is_accepted() -> None:
    form = Form.model_validate(_presence_form(presence_timeout_seconds=0))

    assert form.presence_timeout_seconds == 0


@pytest.mark.parametrize("pass_percentage", [-1, 101, 150])
def test_a_quiz_pass_percentage_outside_0_to_100_is_refused(
    pass_percentage: int,
) -> None:
    with pytest.raises(ValidationError, match="quiz_pass_percentage"):
        Form.model_validate(
            {
                "content_type": "FORM",
                "file_path": "forms/quiz/form.md",
                "title": "Quiz",
                "strategy": "QUIZ",
                "quiz_show_incorrect": True,
                "quiz_pass_percentage": pass_percentage,
            }
        )
