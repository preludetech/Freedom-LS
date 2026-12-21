"""The download of an uploaded form answer file, for an educator."""

from __future__ import annotations

from typing import cast

from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, HttpRequest
from django.shortcuts import get_object_or_404

from freedom_ls.accounts.models import User
from freedom_ls.educator_interface.panels.learner.form_answers import (
    FormAnswersConfig,
    form_answers_details,
)
from freedom_ls.educator_interface.scoping import resolve_organisation
from freedom_ls.form_engine.models import FormProgress, QuestionAnswerFile
from freedom_ls.form_engine.views import stream_question_answer_file
from freedom_ls.learner_management.capabilities import (
    can,
    can_view_course_questions,
    record_question_view,
)
from freedom_ls.learner_management.queries import VIEW_LEARNER

__all__ = ["form_answer_file_download"]


@login_required
def form_answer_file_download(
    request: HttpRequest, organisation_slug: str, sitting_pk: str, file_pk: str
) -> FileResponse:
    resolve_organisation(request, organisation_slug)
    sitting = cast(
        FormProgress, FormAnswersConfig.get_instance_view(request, sitting_pk).instance
    )
    answer_file = get_object_or_404(
        QuestionAnswerFile, pk=file_pk, answer__form_progress=sitting
    )
    learner = sitting.course_attempt.course_progress.learner
    # The file is one of the answers, so it needs the permission the page needs.
    if not can(request.user, VIEW_LEARNER, learner) or not can_view_course_questions(
        request.user, learner.organisation
    ):
        raise Http404
    response = stream_question_answer_file(answer_file)
    # Recorded once the file has opened, so a missing file leaves no entry.
    record_question_view(
        actor=cast(User, request.user),
        target=sitting,
        target_label=FormAnswersConfig.get_instance_label(sitting),
        organisation=learner.organisation,
        subjects=[learner],
        details=form_answers_details(
            sitting,
            file={"id": str(answer_file.pk), "name": answer_file.original_filename},
        ),
    )
    return response
