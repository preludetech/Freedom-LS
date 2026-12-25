"""The applicant's file endpoints: attach, remove, download.

Every lookup is scoped to the owner of the sitting: the signed-in user, or the
session that was allowed a user-less sitting. A file answer is a
scan of someone's identity document, so ownership is the control -- never the
unguessability of a URL.
"""

from __future__ import annotations

from pathlib import Path

from allauth.core import ratelimit

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import FileResponse, Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from freedom_ls.form_engine.conditions import sitting_path
from freedom_ls.form_engine.enums import QuestionType
from freedom_ls.form_engine.models import (
    FormProgress,
    FormQuestion,
    QuestionAnswer,
    QuestionAnswerFile,
    answer_versions,
)
from freedom_ls.form_engine.permissions import can_download_answer_files
from freedom_ls.form_engine.queries import without_quiz_answers
from freedom_ls.form_engine.session_access import owned_form_progress
from freedom_ls.form_engine.sitting_locks import sitting_is_locked
from freedom_ls.form_engine.uploads import validate_and_sanitise

FILE_WIDGET_TEMPLATE = "form_engine/inputs/file_upload.html"
TOO_MANY_UPLOADS = "Too many uploads in a row. Wait a minute and try again."
FILE_REMOVED = "File removed."
FILE_REMOVED_REQUIRED = (
    "File removed. This question needs a file before you can submit."
)


def _owned_file_question(
    request: HttpRequest, progress_pk: str, question_pk: str
) -> tuple[FormProgress, FormQuestion]:
    """The sitting and the file question, or 404.

    The question is taken from `sitting_path`, which holds only the sitting's
    own form, so a question id lifted from another form reaches nothing. A
    question the sitting is not asked is refused too, and a completed sitting
    is held to what it was asked rather than to what its answers would open
    now. A served paper's question comes back on the version the paper pins.
    """
    form_progress = get_object_or_404(
        owned_form_progress(request).select_related("form"),
        pk=progress_pk,
    )
    asked = {
        str(question.id): question
        for question in sitting_path(form_progress).questions()
        if question.type == QuestionType.FILE_UPLOAD
    }
    question = asked.get(str(question_pk))
    if question is None:
        raise Http404("This file question is not asked in this sitting.")
    return form_progress, question


def _render_file_widget(
    request: HttpRequest,
    form_progress: FormProgress,
    question: FormQuestion,
    answer_file: QuestionAnswerFile | None,
    *,
    error: str = "",
    notice: str = "",
    status: int = 200,
) -> HttpResponse:
    return render(
        request,
        FILE_WIDGET_TEMPLATE,
        {
            "question": question,
            "form_progress": form_progress,
            "answer_file": answer_file,
            "error": error,
            "notice": notice,
        },
        status=status,
    )


@require_POST
def partial_question_file_upload(
    request: HttpRequest, progress_pk: str, question_pk: str
) -> HttpResponse:
    """Attach a file to a file question, replacing whatever was there before.

    Rate-limited per sitting: an upload is the one write a session can repeat
    without limit otherwise, and each one costs storage and a decode. Keyed
    on the sitting rather than the address so that a room of learners behind
    one network address do not share a bucket. A refusal re-renders the widget
    with the reason at 422, the one error status the page swaps in.
    """
    form_progress, question = _owned_file_question(request, progress_pk, question_pk)
    if sitting_is_locked(form_progress):
        return HttpResponse(status=409)
    allowed: bool = ratelimit.consume(
        request, action="form_file_upload", key=str(form_progress.pk)
    )
    if not allowed:
        return _render_file_widget(
            request,
            form_progress,
            question,
            None,
            error=TOO_MANY_UPLOADS,
            status=422,
        )

    uploaded = request.FILES.get("file")
    # Read before validating, and truncated rather than rejected: the name is
    # only ever shown back to the applicant, and refusing an upload over a
    # display string would be absurd.
    original_filename = Path(uploaded.name or "").name[:255] if uploaded else ""
    try:
        content, extension = validate_and_sanitise(uploaded)
    except ValidationError as err:
        return _render_file_widget(
            request, form_progress, question, None, error=err.messages[0], status=422
        )

    with transaction.atomic():
        version = answer_versions([question], request.POST).get(question.id)
        answer, _created = QuestionAnswer.objects.get_or_create(
            form_progress=form_progress,
            question_id=question.id,
            site=form_progress.site,
            defaults={"question_version": version},
        )
        if answer.question_version != version:
            answer.question_version = version
            answer.save(update_fields=["question_version"])
        try:
            answer_file = answer.answer_file
        except QuestionAnswerFile.DoesNotExist:
            answer_file = QuestionAnswerFile(answer=answer, site=form_progress.site)
        answer_file.original_filename = original_filename
        answer_file.file.save(f"file{extension}", content, save=True)

    return _render_file_widget(request, form_progress, question, answer_file)


@require_POST
def partial_question_file_remove(
    request: HttpRequest, progress_pk: str, question_pk: str
) -> HttpResponse:
    """Detach the file from a file question, taking the stored object with it."""
    form_progress, question = _owned_file_question(request, progress_pk, question_pk)
    if sitting_is_locked(form_progress):
        return HttpResponse(status=409)

    # Deleting the answer cascades to the file row, whose post_delete receiver
    # removes the stored object.
    form_progress.answers.filter(question_id=question.id).delete()

    notice = FILE_REMOVED_REQUIRED if question.required else FILE_REMOVED
    return _render_file_widget(request, form_progress, question, None, notice=notice)


def stream_question_answer_file(answer_file: QuestionAnswerFile) -> FileResponse:
    """Stream a stored file as a private, never-cached attachment.

    The filename is rebuilt from a slugified `original_filename` plus the
    extension FLS chose, so nothing the applicant typed reaches the header.
    `as_attachment` with the site-wide SECURE_CONTENT_TYPE_NOSNIFF is what stops
    a file being rendered in the reader's origin.
    """
    extension = Path(answer_file.file.name or "").suffix
    # allow_unicode=True so a wholly non-Latin filename is not slugified away
    # to nothing for exactly the applicants whose name matters most.
    stem = slugify(Path(answer_file.original_filename).stem, allow_unicode=True)
    try:
        handle = answer_file.file.open("rb")
    # S3Storage raises this too: its _open loads the object eagerly and maps a
    # 404 to FileNotFoundError, so a key missing from the bucket lands here as well.
    except FileNotFoundError as exc:
        raise Http404 from exc
    response = FileResponse(
        handle, as_attachment=True, filename=f"{stem or 'file'}{extension}"
    )
    response["Cache-Control"] = "private, no-store, must-revalidate"
    return response


def own_question_answer_file(request: HttpRequest, file_pk: str) -> FileResponse:
    """Serve an applicant back the file they attached.

    Ownership is the whole control: the lookup is scoped to the owner of the
    sitting (the signed-in user, or the session allowed it), never to the unguessability of the URL.
    """
    answer_file = get_object_or_404(
        QuestionAnswerFile.objects.select_related("answer__form_progress"),
        pk=file_pk,
        answer__form_progress__in=owned_form_progress(request),
    )
    return stream_question_answer_file(answer_file)


def question_answer_file_download_view(
    request: HttpRequest, object_id: str
) -> FileResponse:
    """The admin route that streams an applicant's attached file.

    The permission check is explicit because `admin_view` only guarantees
    staff, and not every staff user may read an applicant's papers.
    """
    if not can_download_answer_files(request.user):
        raise PermissionDenied
    answer_file = get_object_or_404(
        without_quiz_answers(QuestionAnswerFile.objects.all(), "answer__form_progress"),
        pk=object_id,
    )
    return stream_question_answer_file(answer_file)
