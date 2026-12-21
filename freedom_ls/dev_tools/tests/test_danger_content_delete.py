"""Content deletion against PROTECTed progress rows."""

from __future__ import annotations

import pytest

from django.apps import apps
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.db import transaction
from django.db.models import ProtectedError
from django.utils import timezone

from freedom_ls.content_engine.factories import (
    ArticleFactory,
    ContentOwnershipFactory,
    CourseFactory,
    CoursePartFactory,
    CourseReferencePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.management.commands.content_save import (
    save_content_to_db,
)
from freedom_ls.content_engine.models import (
    Article,
    ContentOwnership,
    ContentRepo,
    Course,
    CoursePart,
    CourseReferencePart,
    Topic,
)
from freedom_ls.form_engine.factories import (
    FormPageFactory,
    FormProgressFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormQuestion,
    FormQuestionVersion,
    QuestionAnswer,
    QuestionOption,
)
from freedom_ls.learner_progress.factories import TopicProgressFactory
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


def test_danger_content_delete_succeeds_with_progress_rows_present(mock_site_context):
    TopicProgressFactory()

    call_command("danger_content_delete", "--yes")

    assert Topic.objects.count() == 0
    assert Course.objects.count() == 0
    assert TopicProgress.objects.count() == 0
    assert CourseProgress.objects.count() == 0


def test_deleting_a_topic_with_progress_is_blocked(mock_site_context):
    """PROTECT, so a content delete by any other route loses no completion."""
    progress = TopicProgressFactory()

    with pytest.raises(ProtectedError), transaction.atomic():
        progress.topic.delete()


def test_danger_content_delete_succeeds_with_question_answers_present(
    mock_site_context,
):
    """QuestionAnswer.question is PROTECTed; the command clears answers first."""
    QuestionAnswerFactory()

    call_command("danger_content_delete", "--yes")

    assert FormQuestion.objects.count() == 0
    assert QuestionAnswer.objects.count() == 0


def test_danger_content_delete_removes_a_course_that_has_comments(mock_site_context):
    # Reached through the registry: dev_tools depends on no comments app.
    comment_model = apps.get_model("freedom_ls_content_comments", "ContentComment")
    course = CourseFactory()
    comment_model.objects.create(
        site=course.site,
        course=course,
        kind="problem",
        reason="error",
        text="A typo.",
        content_hash="0" * 64,
    )

    call_command("danger_content_delete", "--yes")

    assert Course.objects.count() == 0
    assert comment_model.objects.count() == 0


def test_danger_content_delete_removes_articles(mock_site_context):
    ArticleFactory()

    call_command("danger_content_delete", "--yes")

    assert Article.objects.count() == 0


def test_danger_content_delete_succeeds_with_registration_rules_present(
    mock_site_context,
):
    """RegistrationRule.course is PROTECTed; the command clears rules first."""
    if not apps.is_installed("freedom_ls.registration_rules"):
        pytest.skip("registration_rules not installed")
    from freedom_ls.registration_rules.factories import RegistrationRuleFactory
    from freedom_ls.registration_rules.models import RegistrationRule

    RegistrationRuleFactory()

    call_command("danger_content_delete", "--yes")

    assert Course.objects.count() == 0
    assert RegistrationRule.objects.count() == 0


def test_danger_content_delete_removes_a_form_whose_page_is_gated_by_its_own_option(
    mock_site_context,
):
    """condition_option is RESTRICT, which the form delete satisfies by
    collecting the gated row together with the option."""
    option = QuestionOptionFactory()
    form = option.question.form_page.form
    FormPageFactory(form=form, condition_option=option)
    FormProgressFactory(form=form, completed_time=timezone.now())

    call_command("danger_content_delete", "--yes")

    assert Form.objects.count() == 0
    assert FormPage.objects.count() == 0
    assert QuestionOption.objects.count() == 0


def test_danger_content_delete_removes_course_parts(mock_site_context):
    """Course parts used to survive the reset and collide with the next content load."""
    CoursePartFactory()

    call_command("danger_content_delete", "--yes")

    assert CoursePart.objects.count() == 0


def test_danger_content_delete_succeeds_with_a_question_naming_a_topic_and_a_part(
    mock_site_context,
):
    """A section row PROTECTs the topic or part it names, so the questions go first."""
    question = FormQuestionFactory()
    question.topics.add(TopicFactory())
    question.course_parts.add(CoursePartFactory())

    call_command("danger_content_delete", "--yes")

    assert Topic.objects.count() == 0
    assert CoursePart.objects.count() == 0
    assert FormQuestion.objects.count() == 0


def test_danger_content_delete_counts_and_removes_course_reference_parts(
    mock_site_context: Site, capsys: pytest.CaptureFixture[str]
) -> None:
    CourseReferencePartFactory()

    call_command("danger_content_delete", "--yes")

    assert "Course Reference Parts: 1" in capsys.readouterr().out
    assert CourseReferencePart.objects.count() == 0


def test_danger_content_delete_empties_versions_pinned_by_a_sitting_answer(
    mock_site_context, tmp_path
):
    """Content loaded by a save, with an answer pinned to a version, is emptied
    versions included."""
    form_dir = tmp_path / "form"
    form_dir.mkdir()
    (form_dir / "form.md").write_text(
        "---\ncontent_type: FORM\nstrategy: QUIZ\ntitle: F\nquiz_show_incorrect: true\nquiz_pass_percentage: 70\n"
        "uuid: 60000000-0000-0000-0000-000000000001\n---\n"
    )
    (form_dir / "1. page.yaml").write_text(
        "---\ncontent_type: FORM_PAGE\ntitle: P\n"
        "uuid: 60000000-0000-0000-0000-000000000002\n---\n"
        "question: Q?\ntype: short_text\nrequired: true\n"
        "uuid: 60000000-0000-0000-0000-000000000003\n"
    )
    save_content_to_db(tmp_path, Site.objects.get_current().name)
    version = FormQuestionVersion.unfiltered.get()
    QuestionAnswerFactory(question=version.question, question_version=version)

    call_command("danger_content_delete", "--yes")

    assert FormQuestionVersion.unfiltered.count() == 0
    assert FormQuestion.objects.count() == 0


def test_danger_content_delete_removes_the_ownership_of_a_topic_and_keeps_the_repo(
    mock_site_context: Site,
) -> None:
    ownership = ContentOwnershipFactory(content_object=TopicFactory())

    call_command("danger_content_delete", "--yes")

    assert Topic.objects.count() == 0
    assert ContentOwnership._base_manager.count() == 0
    assert ContentRepo.objects.filter(pk=ownership.content_repo_id).exists()


def test_danger_content_delete_removes_an_ownership_whose_row_is_gone(
    mock_site_context: Site,
) -> None:
    topic = TopicFactory()
    ContentOwnershipFactory(content_object=topic)
    Topic._base_manager.filter(pk=topic.pk).delete()

    call_command("danger_content_delete", "--yes")

    assert ContentOwnership._base_manager.count() == 0
    assert ContentRepo.objects.count() == 1
