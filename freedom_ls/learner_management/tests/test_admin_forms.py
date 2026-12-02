from __future__ import annotations

import pytest

from django.contrib.sites.models import Site
from django.db import models
from django.utils import timezone

from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.learner_management.admin_forms import LearnerRegistrationPickerForm
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Learner

pytestmark = pytest.mark.django_db


class RegistrationConfigForm(LearnerRegistrationPickerForm):
    """A picker with no config model of its own: it records what it picked."""

    picked: models.Model | None = None

    class Meta:
        model = Learner
        fields: list[str] = []

    def _set_target(self, target: models.Model) -> None:
        self.picked = target


def _picked(email: str, course_pk: object) -> RegistrationConfigForm:
    form = RegistrationConfigForm(data={"learner_email": email, "course": course_pk})
    form.is_valid()
    return form


def test_the_picker_finds_the_restart_registration_not_the_superseded_one(
    mock_site_context: Site,
) -> None:
    learner = LearnerFactory()
    course = CourseFactory()
    LearnerCourseRegistrationFactory(
        learner=learner, course=course, superseded_at=timezone.now()
    )
    restart = LearnerCourseRegistrationFactory(learner=learner, course=course)

    form = _picked(learner.user.email, course.pk)

    assert form.is_valid()
    assert form.picked == restart


def test_the_picker_reports_a_course_with_only_a_superseded_registration_as_not_registered(
    mock_site_context: Site,
) -> None:
    learner = LearnerFactory()
    course = CourseFactory()
    LearnerCourseRegistrationFactory(
        learner=learner, course=course, superseded_at=timezone.now()
    )

    form = _picked(learner.user.email, course.pk)

    assert "course" in form.errors
