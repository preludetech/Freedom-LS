from __future__ import annotations

import re
from collections.abc import Callable
from datetime import timedelta

import pytest
import time_machine

from django.contrib.sites.models import Site
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.template.loader import render_to_string
from django.test import Client, override_settings
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.form_engine.factories import (
    FormContentFactory,
    FormFactory,
    FormPageFactory,
    FormProgressFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionAnswerFileFactory,
    QuestionOptionFactory,
    served_paper_of,
)
from freedom_ls.form_engine.models import (
    FormPage,
    FormProgress,
    FormQuestion,
    FormStrategy,
    QuestionAnswerFile,
    save_question_version,
)
from freedom_ls.form_engine.served_paper import ensure_served_paper, served_child_ids
from freedom_ls.form_engine.session_access import ANONYMOUS_FORM_PROGRESS_SESSION_KEY
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.images import png_bytes
from freedom_ls.tests.retire import retire
from freedom_ls.tests.site_context import site_context

# The three file endpoints an applicant reaches: attach, remove, download.
#
# Every one of them is scoped to the owner of the sitting. A file answer is a scan
# of someone's ID, so "the URL is unguessable" is not the control -- ownership is.


@pytest.fixture
def sitting(mock_site_context) -> tuple[FormProgress, FormQuestion]:
    """An open sitting with one required file question on its only page."""
    form = FormFactory(strategy=FormStrategy.UNSCORED)
    page = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="file_upload", order=0, required=True
    )
    form_progress: FormProgress = FormProgressFactory(form=form, user=UserFactory())
    return form_progress, question


def _upload_url(form_progress: FormProgress, question: FormQuestion) -> str:
    return reverse(
        "form_engine:question_file_upload",
        kwargs={"progress_pk": form_progress.pk, "question_pk": question.pk},
    )


def _remove_url(form_progress: FormProgress, question: FormQuestion) -> str:
    return reverse(
        "form_engine:question_file_remove",
        kwargs={"progress_pk": form_progress.pk, "question_pk": question.pk},
    )


def _png_upload() -> SimpleUploadedFile:
    return SimpleUploadedFile("id-scan.png", png_bytes())


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_owner_can_attach_a_file(mock_site_context, client, sitting):
    form_progress, question = sitting
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200


@pytest.mark.django_db
def test_attaching_a_file_stores_it_against_the_answer(
    mock_site_context, client, sitting
):
    form_progress, question = sitting
    client.force_login(form_progress.user)

    client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    answer = form_progress.answers.get(question=question)
    assert answer.answer_file.original_filename == "id-scan.png"


@pytest.mark.django_db
def test_an_uploads_answer_records_the_questions_latest_version(
    mock_site_context, client, sitting
):
    form_progress, question = sitting
    save_question_version(question, [], "c1")
    question.question = "Changed"
    question.save()
    latest = save_question_version(question, [], "c2").version
    client.force_login(form_progress.user)

    client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert form_progress.answers.get(question=question).question_version == latest


@pytest.mark.django_db
def test_an_uploads_answer_records_the_version_the_page_was_rendered_on(
    mock_site_context, client, sitting
):
    form_progress, question = sitting
    rendered = save_question_version(question, [], "c1").version
    assert rendered is not None
    question.question = "Changed"
    question.save()
    save_question_version(question, [], "c2")
    client.force_login(form_progress.user)

    client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload(), f"rendered_version_{question.id}": str(rendered.id)},
        HTTP_HX_REQUEST="true",
    )

    assert form_progress.answers.get(question=question).question_version == rendered


@pytest.mark.django_db
def test_an_upload_in_a_served_sitting_records_the_served_version(
    mock_site_context, client
):
    form = FormFactory(strategy=FormStrategy.QUIZ)
    page = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="file_upload", order=0
    )
    served = save_question_version(question, [], "c1").version
    form_progress: FormProgress = FormProgressFactory(form=form, user=UserFactory())
    ensure_served_paper(form_progress)
    question.question = "Changed"
    question.save()
    save_question_version(question, [], "c2")
    client.force_login(form_progress.user)

    client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert form_progress.answers.get(question=question).question_version == served


@pytest.mark.django_db
def test_an_upload_moves_an_existing_answer_to_the_latest_version(
    mock_site_context, client, sitting
):
    form_progress, question = sitting
    first = save_question_version(question, [], "c1").version
    QuestionAnswerFactory(
        form_progress=form_progress, question=question, question_version=first
    )
    client.force_login(form_progress.user)
    question.question = "Changed"
    question.save()
    latest = save_question_version(question, [], "c2").version

    client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert form_progress.answers.get(question=question).question_version == latest


@pytest.mark.django_db
def test_an_executable_named_png_is_refused_with_422(
    mock_site_context, client, sitting
):
    form_progress, question = sitting
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, question),
        {"file": SimpleUploadedFile("payload.png", b"\x7fELF" + b"\x00" * 64)},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 422


UPLOAD_RATE_LIMIT = {"form_file_upload": "2/m/key"}


def _spend_the_upload_limit(client, form_progress, question) -> None:
    for name in ("one.png", "two.png"):
        client.post(
            _upload_url(form_progress, question),
            {"file": SimpleUploadedFile(name, png_bytes())},
        )


@pytest.mark.django_db
def test_an_upload_past_the_sittings_limit_re_renders_the_widget_with_422(
    mock_site_context, client, sitting
):
    """422 is the one error status the page swaps in, so the applicant sees why."""
    form_progress, question = sitting
    client.force_login(form_progress.user)
    with override_settings(ACCOUNT_RATE_LIMITS=UPLOAD_RATE_LIMIT):
        cache.clear()
        _spend_the_upload_limit(client, form_progress, question)

        response = client.post(
            _upload_url(form_progress, question),
            {"file": SimpleUploadedFile("id.png", png_bytes())},
        )

    assert (response.status_code, "Too many uploads" in response.content.decode()) == (
        422,
        True,
    )


@pytest.mark.django_db
def test_another_sitting_behind_the_same_address_has_its_own_upload_limit(
    mock_site_context, client, sitting
):
    """A room of learners behind one network address are not one uploader."""
    form_progress, question = sitting
    other_progress = FormProgressFactory(form=form_progress.form)
    client.force_login(form_progress.user)
    with override_settings(ACCOUNT_RATE_LIMITS=UPLOAD_RATE_LIMIT):
        cache.clear()
        _spend_the_upload_limit(client, form_progress, question)
        client.force_login(other_progress.user)

        response = client.post(
            _upload_url(other_progress, question),
            {"file": SimpleUploadedFile("id.png", png_bytes())},
        )

    assert response.status_code == 200


@pytest.mark.django_db
def test_a_stranger_cannot_spend_a_sittings_upload_limit(
    mock_site_context, client, sitting
):
    """The limit is consumed after the ownership check, so a 404 costs nothing."""
    form_progress, question = sitting
    client.force_login(UserFactory())
    with override_settings(ACCOUNT_RATE_LIMITS=UPLOAD_RATE_LIMIT):
        cache.clear()
        _spend_the_upload_limit(client, form_progress, question)
        client.force_login(form_progress.user)

        response = client.post(
            _upload_url(form_progress, question),
            {"file": SimpleUploadedFile("id.png", png_bytes())},
        )

    assert response.status_code == 200


@pytest.mark.django_db
def test_an_upload_past_the_sittings_limit_stores_nothing_new(
    mock_site_context, client, sitting
):
    form_progress, question = sitting
    client.force_login(form_progress.user)
    with override_settings(ACCOUNT_RATE_LIMITS=UPLOAD_RATE_LIMIT):
        cache.clear()
        for name in ("one.png", "two.png"):
            client.post(
                _upload_url(form_progress, question),
                {"file": SimpleUploadedFile(name, png_bytes())},
            )

        client.post(
            _upload_url(form_progress, question),
            {"file": SimpleUploadedFile("three.png", png_bytes())},
        )

    answer_file = QuestionAnswerFile.objects.get(answer__form_progress=form_progress)
    assert answer_file.original_filename == "two.png"


@pytest.mark.django_db
def test_a_refused_upload_stores_nothing(mock_site_context, client, sitting):
    form_progress, question = sitting
    client.force_login(form_progress.user)

    client.post(
        _upload_url(form_progress, question),
        {"file": SimpleUploadedFile("payload.png", b"\x7fELF" + b"\x00" * 64)},
        HTTP_HX_REQUEST="true",
    )

    assert form_progress.answers.count() == 0


@pytest.mark.django_db
def test_another_user_cannot_attach_to_someone_elses_sitting(
    mock_site_context, client, sitting
):
    form_progress, question = sitting
    client.force_login(UserFactory())

    response = client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_a_submitted_application_refuses_a_new_file(mock_site_context, client, sitting):
    form_progress, question = sitting
    form_progress.complete()
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 409


@pytest.mark.django_db
@pytest.mark.parametrize("url_of", [_upload_url, _remove_url], ids=["upload", "remove"])
def test_a_sitting_whose_time_has_run_out_refuses_file_changes(
    mock_site_context: Site,
    client: Client,
    sitting: tuple[FormProgress, FormQuestion],
    url_of: Callable[[FormProgress, FormQuestion], str],
) -> None:
    form_progress, question = sitting
    type(form_progress.form)._base_manager.filter(pk=form_progress.form_id).update(
        time_limit_minutes=30
    )
    client.force_login(form_progress.user)

    with time_machine.travel(
        form_progress.start_time + timedelta(minutes=31), tick=False
    ):
        response = client.post(
            url_of(form_progress, question),
            {"file": _png_upload()},
            HTTP_HX_REQUEST="true",
        )

    assert response.status_code == 409
    assert not form_progress.answers.exists()


@pytest.mark.django_db
def test_a_question_from_another_form_is_not_found(mock_site_context, client, sitting):
    form_progress, _question = sitting
    other_page = FormPageFactory(order=0)
    stranger: FormQuestion = FormQuestionFactory(
        form_page=other_page, type="file_upload", order=0
    )
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, stranger),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_a_non_file_question_is_not_found(mock_site_context, client, sitting):
    form_progress, question = sitting
    text_question: FormQuestion = FormQuestionFactory(
        form_page=question.form_page, type="short_text", order=1
    )
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, text_question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


def _gated_file_question(
    form_progress: FormProgress,
) -> tuple[FormQuestion, FormQuestion]:
    """The sitting's choice question, and a file question that opens only on
    that choice's `yes` option."""
    form = form_progress.form
    choice_page = FormPageFactory(form=form, order=1)
    choice: FormQuestion = FormQuestionFactory(
        form_page=choice_page, type="multiple_choice", order=0
    )
    yes = QuestionOptionFactory(question=choice, value="yes", order=0)
    gated_page = FormPageFactory(form=form, order=2)
    gated: FormQuestion = FormQuestionFactory(
        form_page=gated_page, type="file_upload", order=0, condition_option=yes
    )
    return choice, gated


@pytest.mark.django_db
def test_attaching_to_a_question_the_sitting_is_not_asked_is_not_found(
    mock_site_context, client, sitting
):
    form_progress, _question = sitting
    _choice, gated = _gated_file_question(form_progress)
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, gated),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404
    assert QuestionAnswerFile.objects.count() == 0


@pytest.mark.django_db
def test_removing_from_a_question_the_sitting_is_not_asked_is_not_found(
    mock_site_context, client, sitting
):
    form_progress, _question = sitting
    _choice, gated = _gated_file_question(form_progress)
    stored: QuestionAnswerFile = QuestionAnswerFileFactory(
        answer__form_progress=form_progress, answer__question=gated
    )
    client.force_login(form_progress.user)

    response = client.post(_remove_url(form_progress, gated), HTTP_HX_REQUEST="true")

    assert response.status_code == 404
    assert QuestionAnswerFile.objects.filter(pk=stored.pk).exists()


@pytest.mark.django_db
def test_attaching_to_a_question_the_sitting_is_asked_still_works(
    mock_site_context, client, sitting
):
    form_progress, _question = sitting
    choice, gated = _gated_file_question(form_progress)
    yes = choice.options.get(value="yes")
    answer = QuestionAnswerFactory(form_progress=form_progress, question=choice)
    answer.selected_options.set([yes])
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, gated),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    assert QuestionAnswerFile.objects.filter(answer__question=gated).exists()


@pytest.mark.django_db
def test_a_completed_sitting_is_not_found_for_a_question_it_was_not_asked(
    mock_site_context, client, sitting
):
    form_progress, _question = sitting
    _choice, gated = _gated_file_question(form_progress)
    form_progress.complete()
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, gated),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Remove
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_removing_a_file_clears_the_answer_row(mock_site_context, client, sitting):
    form_progress, question = sitting
    client.force_login(form_progress.user)
    client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    client.post(_remove_url(form_progress, question), HTTP_HX_REQUEST="true")

    assert form_progress.answers.filter(question=question).count() == 0


@pytest.mark.django_db
def test_removing_a_file_deletes_the_stored_object(
    mock_site_context, client, sitting, django_capture_on_commit_callbacks
):
    form_progress, question = sitting
    client.force_login(form_progress.user)
    client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )
    stored = QuestionAnswerFile.objects.get(answer__question=question)
    storage, name = stored.file.storage, stored.file.name

    with django_capture_on_commit_callbacks(execute=True):
        client.post(_remove_url(form_progress, question), HTTP_HX_REQUEST="true")

    assert storage.exists(name) is False


@pytest.mark.django_db
def test_removing_a_required_file_says_one_is_still_needed(
    mock_site_context, client, sitting
):
    form_progress, question = sitting
    client.force_login(form_progress.user)
    client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    response = client.post(_remove_url(form_progress, question), HTTP_HX_REQUEST="true")

    assert "needs a file before you can submit" in response.content.decode()


@pytest.mark.django_db
def test_another_user_cannot_remove_someone_elses_file(
    mock_site_context, client, sitting
):
    form_progress, question = sitting
    client.force_login(UserFactory())

    response = client.post(_remove_url(form_progress, question), HTTP_HX_REQUEST="true")

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------


def _download_url(answer_file: QuestionAnswerFile) -> str:
    return reverse(
        "form_engine:own_question_answer_file", kwargs={"file_pk": answer_file.pk}
    )


@pytest.mark.django_db
def test_the_owner_can_download_their_own_pending_file(mock_site_context, client):
    answer_file: QuestionAnswerFile = QuestionAnswerFileFactory()
    client.force_login(answer_file.answer.form_progress.user)

    response = client.get(_download_url(answer_file))

    assert response.status_code == 200


@pytest.mark.django_db
def test_the_download_is_served_as_an_attachment(mock_site_context, client):
    answer_file: QuestionAnswerFile = QuestionAnswerFileFactory(
        original_filename="My Passport Page.png"
    )
    client.force_login(answer_file.answer.form_progress.user)

    response = client.get(_download_url(answer_file))

    assert (
        response["Content-Disposition"] == 'attachment; filename="my-passport-page.jpg"'
    )


@pytest.mark.django_db
def test_the_download_is_never_cached(mock_site_context, client):
    answer_file: QuestionAnswerFile = QuestionAnswerFileFactory()
    client.force_login(answer_file.answer.form_progress.user)

    response = client.get(_download_url(answer_file))

    assert response["Cache-Control"] == "private, no-store, must-revalidate"


@pytest.mark.django_db
def test_another_user_cannot_download_someone_elses_file(mock_site_context, client):
    answer_file: QuestionAnswerFile = QuestionAnswerFileFactory()
    client.force_login(UserFactory())

    response = client.get(_download_url(answer_file))

    assert response.status_code == 404


@pytest.mark.django_db
def test_a_file_missing_from_storage_is_not_found(mock_site_context, client):
    answer_file: QuestionAnswerFile = QuestionAnswerFileFactory()
    answer_file.file.storage.delete(answer_file.file.name)
    client.force_login(answer_file.answer.form_progress.user)

    response = client.get(_download_url(answer_file))

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# The widget the two fragment views return
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_attached_widget_names_the_file_the_applicant_chose(
    mock_site_context, client, sitting
):
    form_progress, question = sitting
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert "id-scan.png" in response.content.decode()


@pytest.mark.django_db
def test_the_attached_widget_links_to_the_download(mock_site_context, client, sitting):
    form_progress, question = sitting
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    stored = QuestionAnswerFile.objects.get(answer__question=question)
    assert _download_url(stored) in response.content.decode()


@pytest.mark.django_db
def test_the_attached_widgets_download_link_is_a_tap_sized_button(
    mock_site_context, client, sitting
):
    """The Download control sits beside the Replace/Remove buttons, both of
    which are padded btn-sm buttons. An underlined text link there falls
    below the 24px minimum tap target, so Download has to be styled as a
    button too, matching the fix already applied on the check-your-answers
    page.
    """
    form_progress, question = sitting
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    stored = QuestionAnswerFile.objects.get(answer__question=question)
    download_url = _download_url(stored)
    content = response.content.decode()
    anchor_match = re.search(rf'<a[^>]*href="{re.escape(download_url)}"[^>]*>', content)

    assert anchor_match is not None
    anchor_tag = anchor_match.group(0)
    assert "btn" in anchor_tag
    assert "btn-sm" in anchor_tag


@pytest.mark.django_db
def test_the_empty_widget_offers_a_picker_for_the_allowed_extensions(
    mock_site_context, client, sitting
):
    form_progress, question = sitting
    client.force_login(form_progress.user)

    response = client.post(_remove_url(form_progress, question), HTTP_HX_REQUEST="true")

    assert 'accept=".jpeg,.jpg,.pdf,.png"' in response.content.decode()


@pytest.mark.django_db
def test_the_widget_announces_its_own_changes(mock_site_context, client, sitting):
    """Attaching and removing both happen without a page load, so the outcome
    has to be announced where it happened.
    """
    form_progress, question = sitting
    client.force_login(form_progress.user)

    response = client.post(_remove_url(form_progress, question), HTTP_HX_REQUEST="true")

    assert 'aria-live="polite"' in response.content.decode()


@pytest.mark.django_db
def test_a_refused_upload_renders_its_reason_in_the_widget(
    mock_site_context, client, sitting
):
    form_progress, question = sitting
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, question),
        {"file": SimpleUploadedFile("notes.docx", png_bytes())},
        HTTP_HX_REQUEST="true",
    )

    assert "Upload a JPEG, PNG or PDF." in response.content.decode()


# ---------------------------------------------------------------------------
# The picker's face
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_empty_picker_is_a_button_wrapping_the_input(mock_site_context, sitting):
    """A bare file input gives no hint of where to click. The label carries
    the button styling, and the real input rides inside it."""
    form_progress, question = sitting

    markup = render_to_string(
        "form_engine/inputs/file_upload.html",
        {"question": question, "form_progress": form_progress, "answer_file": None},
    )

    label_start = markup.index("<label")
    label_end = markup.index("</label>")
    label = markup[label_start:label_end]
    assert "btn btn-secondary" in label
    assert "cursor-pointer" in label
    assert "Choose a file" in label
    assert 'type="file"' in label


@pytest.mark.django_db
def test_a_read_only_sitting_without_a_file_says_none_is_attached(
    mock_site_context, sitting
):
    """A submitted application reopened read-only, with an optional upload
    left blank."""
    form_progress, question = sitting

    markup = render_to_string(
        "form_engine/inputs/file_upload.html",
        {
            "question": question,
            "form_progress": form_progress,
            "answer_file": None,
            "read_only": True,
        },
    )

    assert "No file attached." in markup
    assert "File upload question" not in markup
    assert 'type="file"' not in markup


@pytest.mark.django_db
def test_a_read_only_question_with_no_sitting_names_its_type(
    mock_site_context, sitting
):
    """A form shown with nobody sitting it, as an educator's preview shows
    one, has no answer to report."""
    _form_progress, question = sitting

    markup = render_to_string(
        "form_engine/inputs/file_upload.html",
        {"question": question, "answer_file": None, "read_only": True},
    )

    assert "File upload question" in markup
    assert "No file attached." not in markup


@pytest.mark.django_db
def test_the_replace_picker_sits_level_with_the_remove_button(
    mock_site_context, client, sitting
):
    """The base layer gives every label a bottom margin, which is what used to
    push Replace a few pixels above Remove."""
    form_progress, question = sitting
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    markup = response.content.decode()
    label = markup[markup.index("<label") : markup.index("</label>")]
    assert "Replace" in label
    assert "mb-0" in label


# The two fragments a form page is built from, shared by the exam runner and
# the application shell: the page's own children, and why a submission was
# refused. They live here so the two shells cannot drift apart on either.


def _render_errors(required: str = "", rejected: str = "") -> str:
    return render_to_string(
        "form_engine/partials/answer_errors.html",
        {"required_answers_error": required, "rejected_answers_error": rejected},
    )


def _render_children(form_page: FormPage) -> str:
    return render_to_string(
        "form_engine/partials/page_children.html",
        {
            "form_page": form_page,
            "page_children": form_page.children(),
            "question_positions": {
                question.id: position
                for position, question in enumerate(form_page.questions.all(), 1)
            },
            "existing_answers": {},
            "rejected_answers": {},
            "read_only": False,
        },
    )


@pytest.mark.django_db
def test_no_errors_renders_nothing(mock_site_context):
    assert _render_errors().strip() == ""


@pytest.mark.django_db
def test_a_missing_required_answer_is_announced(mock_site_context):
    markup = _render_errors(required="Question 1 needs an answer.")

    assert 'data-testid="required-answers-error"' in markup
    assert 'role="alert"' in markup
    assert "Missing answers" in markup
    assert "Question 1 needs an answer." in markup


@pytest.mark.django_db
def test_an_invalid_answer_is_announced(mock_site_context):
    markup = _render_errors(rejected="Question 2 needs a valid answer.")

    assert 'data-testid="rejected-answers-error"' in markup
    assert "Invalid answers" in markup
    assert "Question 2 needs a valid answer." in markup


@pytest.mark.django_db
def test_one_error_does_not_draw_the_other(mock_site_context):
    markup = _render_errors(required="Question 1 needs an answer.")

    assert 'data-testid="rejected-answers-error"' not in markup


@pytest.mark.django_db
def test_both_errors_are_reported_together(mock_site_context):
    markup = _render_errors(required="Needs an answer.", rejected="Needs a valid one.")

    assert 'data-testid="required-answers-error"' in markup
    assert 'data-testid="rejected-answers-error"' in markup


@pytest.mark.django_db
def test_children_render_in_the_order_the_page_lays_them_out(mock_site_context):
    page: FormPage = FormPageFactory(order=0)
    FormContentFactory(form_page=page, content="Read this first.", order=0)
    question = FormQuestionFactory(
        form_page=page, type="short_text", order=1, question="Then answer this."
    )

    markup = _render_children(page)

    assert markup.index("Read this first.") < markup.index("Then answer this.")
    assert f'name="question_{question.id}"' in markup


@pytest.mark.django_db
def test_a_question_renders_as_a_fieldset(mock_site_context):
    page: FormPage = FormPageFactory(order=0)
    FormQuestionFactory(form_page=page, type="short_text", order=0)

    assert "<fieldset" in _render_children(page)


@pytest.mark.django_db
def test_a_page_with_no_children_renders_nothing(mock_site_context):
    page: FormPage = FormPageFactory(order=0)

    assert _render_children(page).strip() == ""


# ---------------------------------------------------------------------------
# Anonymous sittings
# ---------------------------------------------------------------------------


@pytest.fixture
def anonymous_sitting(mock_site_context) -> tuple[FormProgress, FormQuestion]:
    """An open user-less sitting with one file question on its only page."""
    form = FormFactory(strategy=FormStrategy.UNSCORED)
    page = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="file_upload", order=0, required=True
    )
    form_progress: FormProgress = FormProgressFactory(form=form, user=None)
    return form_progress, question


def _allow_session(client, form_progress: FormProgress) -> None:
    session = client.session
    session[ANONYMOUS_FORM_PROGRESS_SESSION_KEY] = [str(form_progress.pk)]
    session.save()


def _anonymous_file(form_progress: FormProgress) -> QuestionAnswerFile:
    answer_file: QuestionAnswerFile = QuestionAnswerFileFactory(
        answer__form_progress=form_progress
    )
    return answer_file


@pytest.mark.django_db
def test_an_allowed_anonymous_session_can_attach_a_file(
    mock_site_context, client, anonymous_sitting
):
    form_progress, question = anonymous_sitting
    _allow_session(client, form_progress)

    response = client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200


@pytest.mark.django_db
def test_an_allowed_anonymous_session_can_download_its_file(
    mock_site_context, client, anonymous_sitting
):
    form_progress, _question = anonymous_sitting
    answer_file = _anonymous_file(form_progress)
    _allow_session(client, form_progress)

    response = client.get(_download_url(answer_file))

    assert response.status_code == 200


@pytest.mark.django_db
def test_an_allowed_anonymous_session_can_remove_its_file(
    mock_site_context, client, anonymous_sitting
):
    form_progress, question = anonymous_sitting
    _anonymous_file(form_progress)
    _allow_session(client, form_progress)

    response = client.post(_remove_url(form_progress, question), HTTP_HX_REQUEST="true")

    assert response.status_code == 200


@pytest.mark.django_db
def test_a_fresh_client_cannot_attach_to_an_anonymous_sitting(
    mock_site_context, client, anonymous_sitting
):
    form_progress, question = anonymous_sitting

    response = client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_a_fresh_client_cannot_download_an_anonymous_sittings_file(
    mock_site_context, client, anonymous_sitting
):
    form_progress, _question = anonymous_sitting
    answer_file = _anonymous_file(form_progress)

    response = client.get(_download_url(answer_file))

    assert response.status_code == 404


@pytest.mark.django_db
def test_an_allowed_anonymous_session_cannot_download_its_file_from_another_sites_host(
    mock_site_context, client, anonymous_sitting
):
    form_progress, _question = anonymous_sitting
    answer_file = _anonymous_file(form_progress)
    _allow_session(client, form_progress)
    other_site = SiteFactory()

    with site_context(other_site):
        response = client.get(_download_url(answer_file))

    assert response.status_code == 404


@pytest.mark.django_db
def test_a_fresh_client_cannot_remove_an_anonymous_sittings_file(
    mock_site_context, client, anonymous_sitting
):
    form_progress, question = anonymous_sitting
    _anonymous_file(form_progress)

    response = client.post(_remove_url(form_progress, question), HTTP_HX_REQUEST="true")

    assert response.status_code == 404


@pytest.mark.django_db
def test_a_signed_in_user_cannot_reach_an_anonymous_sitting(
    mock_site_context, client, anonymous_sitting
):
    form_progress, question = anonymous_sitting
    client.force_login(UserFactory())

    response = client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_the_anonymous_session_loses_the_sitting_once_it_has_a_user(
    mock_site_context, client, anonymous_sitting
):
    form_progress, question = anonymous_sitting
    _allow_session(client, form_progress)
    form_progress.user = UserFactory()
    form_progress.save()

    response = client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_attaching_to_a_file_question_the_draw_left_out_is_not_found(
    mock_site_context, client
):
    form = FormFactory(strategy=FormStrategy.QUIZ)
    page = FormPageFactory(form=form, order=0, draw=1)
    pool: list[FormQuestion] = [
        FormQuestionFactory(form_page=page, type="file_upload", order=order)
        for order in range(4)
    ]
    form_progress: FormProgress = FormProgressFactory(form=form, user=UserFactory())
    ensure_served_paper(form_progress)
    form_progress.refresh_from_db()
    served = served_child_ids(form_progress.served_paper)
    undrawn = next(question for question in pool if question.id not in served)
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, undrawn),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404
    assert QuestionAnswerFile.objects.count() == 0


@pytest.mark.django_db
def test_a_retired_question_on_a_pinned_paper_still_accepts_a_file(
    mock_site_context: object,
    client: Client,
    sitting: tuple[FormProgress, FormQuestion],
) -> None:
    form_progress, question = sitting
    form_progress.served_paper = served_paper_of([(question.form_page, [question])], {})
    form_progress.save()
    retire(question)
    client.force_login(form_progress.user)

    response = client.post(
        _upload_url(form_progress, question),
        {"file": _png_upload()},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200


def _admin_download_url(answer_file: QuestionAnswerFile) -> str:
    return reverse(
        "admin:freedom_ls_form_engine_questionanswerfile_download",
        args=[answer_file.pk],
    )


@pytest.mark.django_db
def test_the_admin_download_is_a_404_for_a_quiz_answers_file(
    mock_site_context, staff_client
) -> None:
    form = FormFactory(strategy=FormStrategy.QUIZ)
    answer_file = QuestionAnswerFileFactory(
        answer=QuestionAnswerFactory(form_progress=FormProgressFactory(form=form))
    )

    response = staff_client.get(_admin_download_url(answer_file))

    assert response.status_code == 404


@pytest.mark.django_db
def test_the_admin_download_still_serves_a_survey_answers_file(
    mock_site_context, staff_client
) -> None:
    form = FormFactory(strategy=FormStrategy.UNSCORED)
    answer_file = QuestionAnswerFileFactory(
        answer=QuestionAnswerFactory(form_progress=FormProgressFactory(form=form))
    )

    response = staff_client.get(_admin_download_url(answer_file))

    assert response.status_code == 200
