"""The form answers page: one non-quiz sitting of one learner, read only.

A sitting is reached from a row of the Form answers panel on the learner
course page, so the section has no list and stays out of the menu.
"""

from __future__ import annotations

from typing import cast
from uuid import UUID

from panel_framework.lazy_panels import LazyBodyPanel
from panel_framework.panels import PanelStack
from panel_framework.scoping import ScopeDenied
from panel_framework.views import InstanceView, ListViewConfig

from django.db.models import Model
from django.http import HttpRequest
from django.urls import reverse

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.types import JSONValue
from freedom_ls.educator_interface.panels.common.question_detail import (
    question_detail_withheld_note,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
    OrganisationSectionConfig,
)
from freedom_ls.educator_interface.panels.learner.quiz_attempt import (
    openable_form_answer_ids,
)
from freedom_ls.educator_interface.paths import interface_path
from freedom_ls.form_engine.conditions import sitting_path
from freedom_ls.form_engine.models import FormProgress, QuestionAnswerFile
from freedom_ls.form_engine.queries import answer_groups
from freedom_ls.learner_management.capabilities import record_question_view
from freedom_ls.learner_progress.models import CourseFormAttempt
from freedom_ls.organisations.models import Organisation

__all__ = [
    "FormAnswersConfig",
    "FormAnswersInstanceView",
    "FormAnswersPaperPanel",
    "FormAnswersStack",
    "form_answers_context",
    "form_answers_details",
]


def _course_attempt(sitting: FormProgress) -> CourseFormAttempt:
    """The sitting's course form attempt, with the learner and course it counts toward."""
    attempt: CourseFormAttempt = CourseFormAttempt.objects.select_related(
        "course_progress__learner__user",
        "course_progress__learner__organisation",
        "course_progress__course",
    ).get(form_progress=sitting)
    return attempt


def form_answers_details(
    sitting: FormProgress, **extra: JSONValue
) -> dict[str, JSONValue]:
    """The audit details of a read of the sitting's answers, or of an action
    on them, which share one action and one describer."""
    return {
        "surface": "form_answers",
        "forms": [{"id": str(sitting.form.pk), "title": sitting.form.title}],
        **extra,
    }


def form_answers_context(
    sitting: FormProgress, organisation: Organisation
) -> dict[str, object]:
    """The sitting's answers grouped as the form lays out its pages, with the
    lookups `form_engine/answers/question.html` reads, and `download_urls`
    mapping each file question's id to the educator route that streams its file.

    Questions are numbered in the order the groups list them, so a skipped
    question has a number too.
    """
    groups = answer_groups(sitting)
    answers = {answer.question_id: answer for answer in sitting.answers.all()}
    answers_by_id = {answer.pk: answer for answer in answers.values()}
    positions: dict[UUID, int] = {}
    for group in groups:
        for row in group.rows:
            positions[row.question.id] = len(positions) + 1
    download_urls = {
        answers_by_id[file.answer_id].question_id: reverse(
            "educator_interface:form_answer_file_download",
            kwargs={
                "organisation_slug": organisation.slug,
                "sitting_pk": sitting.pk,
                "file_pk": file.pk,
            },
        )
        for file in QuestionAnswerFile.objects.filter(answer__form_progress=sitting)
    }
    return {
        "download_urls": download_urls,
        "answer_groups": groups,
        "existing_answers": answers,
        "question_positions": positions,
        "sitting_path": sitting_path(sitting, answers),
    }


class FormAnswersPaperPanel(LazyBodyPanel):
    """What the learner answered, question by question.

    The answers load only on the page's own htmx request, and each load is
    recorded against the sitting and the learner, so they are never computed
    for anyone who may not see them.
    """

    model = FormProgress
    title = "Answers"
    load_label = "Load the answers"
    region_template_name = "educator_interface/panels/form_answers_region.html"
    skeleton_lines = 8

    def get_loaded_context(self) -> dict[str, object]:
        sitting = cast(FormProgress, self.instance)
        learner = _course_attempt(sitting).course_progress.learner
        note = question_detail_withheld_note(self.request, learner.organisation)
        if note:
            return {"question_detail_note": note}
        record_question_view(
            actor=cast(User, self.request.user),
            target=sitting,
            target_label=FormAnswersConfig.get_instance_label(sitting),
            organisation=learner.organisation,
            subjects=[learner],
            details=form_answers_details(sitting),
        )
        return form_answers_context(sitting, learner.organisation)


class FormAnswersStack(PanelStack):
    title = "Form answers"
    children = {"answers": FormAnswersPaperPanel}


class FormAnswersInstanceView(InstanceView):
    panel = FormAnswersStack

    def get_subtitle(self) -> str:
        record = _course_attempt(cast(FormProgress, self.instance)).course_progress
        subtitle = f"{record.learner.user.display_name} · {record.course.title}"
        shared_by = record.course.shared_by(record.learner.organisation)
        return f"{subtitle} · Shared by {shared_by}" if shared_by else subtitle


class FormAnswersConfig(OrganisationSectionConfig, ListViewConfig):
    url_name = "form-answers"
    menu_label = "Form answers"
    model = FormProgress
    list_view = None
    in_menu = False
    instance_view = FormAnswersInstanceView

    @classmethod
    def authorise_instance(cls, request: HttpRequest, instance: Model) -> None:
        scoped = cast(OrganisationScopedRequest, request)
        if instance.pk not in openable_form_answer_ids(scoped, [instance.pk]):
            raise ScopeDenied

    @classmethod
    def get_instance_label(cls, instance: Model) -> str:
        return cast(FormProgress, instance).form.title

    @classmethod
    def get_back_link(cls, request: HttpRequest, instance: Model) -> tuple[str, str]:
        record = _course_attempt(cast(FormProgress, instance)).course_progress
        organisation = cast(OrganisationScopedRequest, request).organisation
        return (
            f"Back to {record.course.title}",
            interface_path(organisation, f"learner-courses/{record.pk}"),
        )
