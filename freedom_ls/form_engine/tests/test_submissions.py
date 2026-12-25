from __future__ import annotations

from datetime import UTC, datetime

import pytest
import time_machine

from django.http import QueryDict

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormProgressFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import FormQuestion
from freedom_ls.form_engine.paging import unanswered_required_on_page
from freedom_ls.form_engine.phone_numbers import INVALID_FOR_COUNTRY, LIKE_EXAMPLE
from freedom_ls.form_engine.submissions import submitted_phone_country
from freedom_ls.form_engine.typed_answers import DATE_FORMAT, RejectedAnswer

# ``FormProgress.save_answers`` stores a row only for questions the learner
# actually answered. A blank row would count toward the answered tally shown in
# the runner, so an unanswered question must leave no row behind — and removing a
# previously given answer must take its row with it.


def _post_data(pairs: dict[str, list[str]]) -> QueryDict:
    """Build a QueryDict the way a browser form submission would arrive."""
    data = QueryDict(mutable=True)
    for name, values in pairs.items():
        data.setlist(name, values)
    return data


@pytest.fixture
def choice_question(mock_site_context) -> FormQuestion:
    form = FormFactory()
    page = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="multiple_choice", order=0
    )
    QuestionOptionFactory(question=question, text="Alpha", order=0)
    QuestionOptionFactory(question=question, text="Beta", order=1)
    return question


@pytest.fixture
def text_question(mock_site_context) -> FormQuestion:
    form = FormFactory()
    page = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="short_text", order=0
    )
    return question


@pytest.mark.django_db
def test_unanswered_choice_question_stores_no_answer_row(
    mock_site_context, choice_question
):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=choice_question.form_page.form
    )

    form_progress.save_answers([choice_question], _post_data({}))

    assert form_progress.answers.count() == 0


@pytest.mark.django_db
def test_blank_text_question_stores_no_answer_row(mock_site_context, text_question):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=text_question.form_page.form
    )

    form_progress.save_answers(
        [text_question], _post_data({f"question_{text_question.id}": ["   "]})
    )

    assert form_progress.answers.count() == 0


@pytest.mark.django_db
def test_answered_choice_question_stores_the_selected_option(
    mock_site_context, choice_question
):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=choice_question.form_page.form
    )
    option = choice_question.options.first()

    form_progress.save_answers(
        [choice_question],
        _post_data({f"question_{choice_question.id}": [str(option.id)]}),
    )

    answer = form_progress.answers.get(question=choice_question)
    assert list(answer.selected_options.all()) == [option]


@pytest.mark.django_db
def test_removing_a_choice_answer_clears_the_stored_row(
    mock_site_context, choice_question
):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=choice_question.form_page.form
    )
    option = choice_question.options.first()
    form_progress.save_answers(
        [choice_question],
        _post_data({f"question_{choice_question.id}": [str(option.id)]}),
    )

    form_progress.save_answers([choice_question], _post_data({}))

    assert form_progress.answers.count() == 0


@pytest.mark.django_db
def test_removing_a_text_answer_clears_the_stored_row(mock_site_context, text_question):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=text_question.form_page.form
    )
    form_progress.save_answers(
        [text_question], _post_data({f"question_{text_question.id}": ["Ohm's law"]})
    )

    form_progress.save_answers(
        [text_question], _post_data({f"question_{text_question.id}": [""]})
    )

    assert form_progress.answers.count() == 0


@pytest.mark.django_db
def test_changing_a_choice_answer_replaces_the_previous_selection(
    mock_site_context, choice_question
):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=choice_question.form_page.form
    )
    first, second = list(choice_question.options.all())
    form_progress.save_answers(
        [choice_question],
        _post_data({f"question_{choice_question.id}": [str(first.id)]}),
    )

    form_progress.save_answers(
        [choice_question],
        _post_data({f"question_{choice_question.id}": [str(second.id)]}),
    )

    answer = form_progress.answers.get(question=choice_question)
    assert list(answer.selected_options.all()) == [second]


@pytest.mark.django_db
def test_answer_created_at_survives_a_revisit_that_changes_it(
    mock_site_context, text_question
):
    """A revisit rewrites the answer in place -- it must not reset created_at."""
    form_progress = FormProgressFactory(
        user=UserFactory(), form=text_question.form_page.form
    )
    field_name = f"question_{text_question.id}"

    with time_machine.travel(datetime(2026, 1, 1, tzinfo=UTC), tick=False):
        form_progress.save_answers([text_question], _post_data({field_name: ["first"]}))
    original_created_at = form_progress.answers.get(question=text_question).created_at

    with time_machine.travel(datetime(2026, 1, 2, tzinfo=UTC), tick=False):
        form_progress.save_answers(
            [text_question], _post_data({field_name: ["second"]})
        )

    answer = form_progress.answers.get(question=text_question)
    assert answer.text_answer == "second"
    assert answer.created_at == original_created_at
    assert answer.updated_at == datetime(2026, 1, 2, tzinfo=UTC)


@pytest.fixture
def number_question(mock_site_context) -> FormQuestion:
    form = FormFactory()
    page = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, type="number", order=0)
    return question


@pytest.fixture
def file_question(mock_site_context) -> FormQuestion:
    form = FormFactory()
    page = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="file_upload", order=0
    )
    return question


@pytest.mark.django_db
def test_number_answer_is_stored_as_text(mock_site_context, number_question):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=number_question.form_page.form
    )

    form_progress.save_answers(
        [number_question], _post_data({f"question_{number_question.id}": ["7"]})
    )

    answer = form_progress.answers.get(question=number_question)
    assert answer.text_answer == "7"


@pytest.mark.django_db
def test_blank_post_leaves_a_stored_file_answer_alone(mock_site_context, file_question):
    """A file never rides the page POST, so a page submission carries nothing for
    a file question -- deleting the row on that basis would throw the file away.
    """
    form_progress = FormProgressFactory(
        user=UserFactory(), form=file_question.form_page.form
    )
    QuestionAnswerFactory(form_progress=form_progress, question=file_question)

    form_progress.save_answers([file_question], _post_data({}))

    assert form_progress.answers.filter(question=file_question).count() == 1


@pytest.fixture
def date_question(mock_site_context) -> FormQuestion:
    form = FormFactory()
    page = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, type="date", order=0)
    return question


@pytest.mark.django_db
def test_rejected_answer_is_not_stored(mock_site_context, date_question):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=date_question.form_page.form
    )

    form_progress.save_answers(
        [date_question], _post_data({f"question_{date_question.id}": ["banana"]})
    )

    assert form_progress.answers.count() == 0


@pytest.mark.django_db
def test_rejected_resubmission_leaves_a_prior_valid_answer_in_place(
    mock_site_context, date_question
):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=date_question.form_page.form
    )
    field_name = f"question_{date_question.id}"
    form_progress.save_answers(
        [date_question], _post_data({field_name: ["2025-06-01"]})
    )

    form_progress.save_answers([date_question], _post_data({field_name: ["banana"]}))

    answer = form_progress.answers.get(question=date_question)
    assert answer.text_answer == "2025-06-01"


@pytest.mark.django_db
def test_rejected_answer_is_returned_with_the_submitted_text(
    mock_site_context, date_question
):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=date_question.form_page.form
    )

    rejected = form_progress.save_answers(
        [date_question], _post_data({f"question_{date_question.id}": ["banana"]})
    )

    assert rejected[date_question.id] == RejectedAnswer(
        text="banana",
        message=DATE_FORMAT.format(text="banana"),
    )


@pytest.mark.django_db
def test_valid_date_answer_round_trips(mock_site_context, date_question):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=date_question.form_page.form
    )

    rejected = form_progress.save_answers(
        [date_question], _post_data({f"question_{date_question.id}": ["2025-06-01"]})
    )

    answer = form_progress.answers.get(question=date_question)
    assert answer.text_answer == "2025-06-01"
    assert rejected == {}


@pytest.fixture
def phone_question(mock_site_context) -> FormQuestion:
    form = FormFactory()
    page = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, type="phone", order=0)
    return question


@pytest.mark.django_db
def test_submitted_phone_country_is_the_posted_country(phone_question):
    post = _post_data({f"phone_country_{phone_question.id}": ["ZA"]})

    assert submitted_phone_country(phone_question, post) == "ZA"


@pytest.mark.django_db
def test_submitted_phone_country_is_empty_when_the_key_is_missing(phone_question):
    assert submitted_phone_country(phone_question, _post_data({})) == ""


@pytest.mark.django_db
def test_submitted_phone_country_is_empty_for_a_value_that_is_no_country(
    phone_question,
):
    post = _post_data({f"phone_country_{phone_question.id}": ["<b>"]})

    assert submitted_phone_country(phone_question, post) == ""


@pytest.mark.django_db
def test_valid_phone_answer_is_stored_as_e164(mock_site_context, phone_question):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=phone_question.form_page.form
    )

    rejected = form_progress.save_answers(
        [phone_question],
        _post_data(
            {
                f"question_{phone_question.id}": ["82 123 4567"],
                f"phone_country_{phone_question.id}": ["ZA"],
            }
        ),
    )

    answer = form_progress.answers.get(question=phone_question)
    assert answer.text_answer == "+27821234567"
    assert rejected == {}


@pytest.mark.django_db
def test_rejected_phone_answer_comes_back_with_its_country_and_keeps_the_old_row(
    mock_site_context, phone_question
):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=phone_question.form_page.form
    )
    field_name = f"question_{phone_question.id}"
    country_name = f"phone_country_{phone_question.id}"
    form_progress.save_answers(
        [phone_question],
        _post_data({field_name: ["+27821234567"], country_name: ["ZA"]}),
    )

    rejected = form_progress.save_answers(
        [phone_question], _post_data({field_name: ["hello"], country_name: ["ZA"]})
    )

    assert rejected[phone_question.id] == RejectedAnswer(
        text="hello",
        message=INVALID_FOR_COUNTRY.format(
            text="hello",
            country="South Africa",
            like=LIKE_EXAMPLE.format(example="71 123 4567"),
        ),
        country="ZA",
    )
    answer = form_progress.answers.get(question=phone_question)
    assert answer.text_answer == "+27821234567"


@pytest.mark.django_db
def test_country_without_a_number_stores_no_row(mock_site_context, phone_question):
    form_progress = FormProgressFactory(
        user=UserFactory(), form=phone_question.form_page.form
    )

    form_progress.save_answers(
        [phone_question], _post_data({f"phone_country_{phone_question.id}": ["ZA"]})
    )

    assert form_progress.answers.count() == 0


@pytest.mark.django_db
def test_required_phone_question_posted_with_only_a_country_is_unanswered(
    mock_site_context,
):
    form = FormFactory()
    page = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="phone", order=0, required=True
    )
    form_progress = FormProgressFactory(user=UserFactory(), form=form)
    post = _post_data({f"phone_country_{question.id}": ["ZA"]})

    assert unanswered_required_on_page([question], post, form_progress) == [question]
