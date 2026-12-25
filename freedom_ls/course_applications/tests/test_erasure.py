"""Erasing an anonymous applicant takes the application, sitting and files too."""

from __future__ import annotations

import re
from typing import cast

import pytest

from django.contrib.sites.models import Site
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.course_applications.erasure import (
    erase_anonymous_applicant,
    unclaimed_applicants_with_address,
)
from freedom_ls.course_applications.factories import CourseApplicationFactory
from freedom_ls.course_applications.models import AnonymousApplicant, CourseApplication
from freedom_ls.course_applications.tests.helpers import (
    unverified_application_with_file,
)
from freedom_ls.form_engine.models import FormProgress, QuestionAnswerFile

pytestmark = pytest.mark.django_db


def test_erasing_an_applicant_whose_application_has_no_sitting(mock_site_context):
    application = cast(CourseApplication, CourseApplicationFactory(anonymous=True))
    applicant = AnonymousApplicant.objects.get(pk=application.anonymous_applicant_id)

    erase_anonymous_applicant(applicant)

    assert not AnonymousApplicant.objects.filter(pk=applicant.pk).exists()
    assert not CourseApplication.objects.filter(pk=application.pk).exists()


def test_erasing_an_applicant_removes_the_sitting(mock_site_context):
    unverified = unverified_application_with_file()

    erase_anonymous_applicant(unverified.applicant)

    assert not FormProgress.objects.filter(pk=unverified.sitting.pk).exists()


def test_erasing_an_applicant_removes_the_answer_file_row_and_stored_object(
    mock_site_context, django_capture_on_commit_callbacks
):
    unverified = unverified_application_with_file()
    answer_file = QuestionAnswerFile.objects.get(
        answer__form_progress=unverified.sitting
    )
    storage, name = answer_file.file.storage, answer_file.file.name

    with django_capture_on_commit_callbacks(execute=True):
        erase_anonymous_applicant(unverified.applicant)

    assert not QuestionAnswerFile.objects.filter(pk=answer_file.pk).exists()
    assert not storage.exists(name)


def test_erasing_a_claimed_applicant_is_refused(mock_site_context):
    unverified = unverified_application_with_file()
    unverified.applicant.user = UserFactory()
    unverified.applicant.claimed_at = timezone.now()
    unverified.applicant.save()

    with pytest.raises(ValueError, match=re.escape(str(unverified.applicant))):
        erase_anonymous_applicant(unverified.applicant)

    assert CourseApplication.objects.filter(pk=unverified.application.pk).exists()


def test_unclaimed_applicants_with_address_matches_regardless_of_case(
    mock_site_context: Site,
) -> None:
    user = UserFactory(email="Ada@Example.com")
    unverified = unverified_application_with_file()
    unverified.applicant.email = "ada@example.com"
    unverified.applicant.save()

    found = unclaimed_applicants_with_address(user)

    assert list(found) == [unverified.applicant]


def test_unclaimed_applicants_with_address_leaves_out_a_claimed_applicant(
    mock_site_context: Site,
) -> None:
    user = UserFactory(email="ada@example.com")
    unverified = unverified_application_with_file()
    unverified.applicant.email = "ada@example.com"
    unverified.applicant.user = user
    unverified.applicant.claimed_at = timezone.now()
    unverified.applicant.save()

    assert not unclaimed_applicants_with_address(user).exists()
