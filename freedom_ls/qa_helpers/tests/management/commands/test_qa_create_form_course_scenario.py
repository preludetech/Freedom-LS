"""The form course seed deletes data: only one learner's attempts at one form.

qa_helpers is otherwise untested developer tooling. This seed is the exception
because each re-run deletes its learner's FormProgress rows; a wrong lookup
would delete someone else's.
"""

from __future__ import annotations

from typing import cast

import pytest

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.form_engine.factories import FormFactory, FormProgressFactory
from freedom_ls.form_engine.models import Form, FormProgress
from freedom_ls.learner_progress.factories import CourseFormAttemptFactory
from freedom_ls.learner_progress.models import CourseFormAttempt
from freedom_ls.qa_helpers.management.commands.qa_create_form_course_scenario import (
    reset_form_attempts,
)

pytestmark = [pytest.mark.fls_internal, pytest.mark.dev_tooling]


@pytest.mark.django_db
def test_reset_form_attempts_removes_only_that_users_attempts_at_that_form(
    mock_site_context,
) -> None:
    form = cast(Form, FormFactory(site=mock_site_context))
    other_form = cast(Form, FormFactory(site=mock_site_context))
    attempt = cast(
        CourseFormAttempt, CourseFormAttemptFactory(site=mock_site_context, form=form)
    )
    user = cast(User, attempt.form_progress.user)
    other_form_row = FormProgressFactory(
        site=mock_site_context, user=user, form=other_form
    )
    other_user_row = FormProgressFactory(
        site=mock_site_context, user=UserFactory(site=mock_site_context), form=form
    )

    reset_form_attempts(user, form)

    assert not FormProgress._base_manager.filter(user=user, form=form).exists()
    assert not CourseFormAttempt._base_manager.filter(pk=attempt.pk).exists()
    assert FormProgress._base_manager.filter(pk=other_form_row.pk).exists()
    assert FormProgress._base_manager.filter(pk=other_user_row.pk).exists()
