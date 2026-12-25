"""The demo form the course player's own runner serves.

`test_application_form.py` covers the application shell's form;
this covers the in-course survey. Its shape is what the browser tests drive
directly, and each fact pinned here is a one-word authoring detail that would
otherwise be undone without anyone noticing.

Marked `fls_internal`: it reads `demo_content/`, which only this repo ships.
"""

from __future__ import annotations

import pytest

from freedom_ls.form_engine.models import Form, FormQuestion

pytestmark = pytest.mark.fls_internal

SURVEY_TITLE = "Course Feedback Survey"


@pytest.mark.django_db
def test_the_demo_survey_submits_on_exit_and_asks_typed_and_required_checkbox_questions(
    site, loaded_demo_content, mock_site_context
):
    survey = Form.objects.get(title=SURVEY_TITLE, site=site)

    questions = FormQuestion.objects.filter(form_page__form=survey)

    # `form_submit_and_exit` refuses any form that does not set this.
    assert survey.submit_on_exit is True
    # A checkbox group is the one question the browser cannot validate itself, so
    # only a required one exercises the runner's own message.
    assert questions.filter(type="checkboxes", required=True).exists()
    question_types = set(questions.values_list("type", flat=True))
    # The typed question types are otherwise shown only in the application shell.
    assert {"date", "email", "url"} - question_types == set()
    # `score_category_value_sum` reads option values from `dropdown` questions, so
    # one here would move every score this form has stored.
    assert "dropdown" not in question_types
