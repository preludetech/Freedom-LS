"""Saved question versions for seeded forms."""

from freedom_ls.form_engine.models import (
    Form,
    FormQuestion,
    FormQuestionVersion,
    save_question_version,
)


def save_missing_question_versions(form: Form, source_commit: str = "") -> None:
    """Save a first version of each of the form's questions that has none, so an
    attempt's Paper can show the question as it was answered. Each version records
    `source_commit`, the commit of the content it was saved from."""
    questions = FormQuestion.objects.filter(form_page__form=form).prefetch_related(
        "options"
    )
    for question in questions:
        if not FormQuestionVersion.unfiltered.filter(question=question).exists():
            save_question_version(question, list(question.options.all()), source_commit)
