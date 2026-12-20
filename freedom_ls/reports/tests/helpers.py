"""Helpers shared by the report tests: progress rows placed in a course and the
compiled-Tailwind skip mark."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from types import ModuleType
from unittest.mock import patch

import pytest

from django.contrib.staticfiles import finders
from django.test import override_settings

from freedom_ls.content_engine.models import Topic
from freedom_ls.content_engine.tests.helpers import collection_item_for
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import Form, FormProgress, FormStrategy
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.role_based_permissions.loader import clear_caches
from freedom_ls.role_based_permissions.types import SCOPE_OBJECT, Role, SiteRolesConfig

# `static/vendor/tailwind.output.css` is a build artefact, not a checked-in file:
# extract_theme_tokens() reads it and build_report_html() calls that, so every
# test that renders a whole report needs `npm run tailwind_build` to have run.
# CI builds it before running pytest; a fresh clone has not.
requires_tailwind_bundle = pytest.mark.skipif(
    finders.find("vendor/tailwind.output.css") is None,
    reason="compiled Tailwind bundle missing -- run `npm run tailwind_build`",
)


def topic_progress(
    record: CourseProgress, topic: Topic, **fields: object
) -> TopicProgress:
    """A topic progress row at `topic`'s existing placement in `record`'s course.

    The placement is looked up rather than built: letting the factory mint a
    second collection item would place the topic in the course twice and
    double it in the report's completion denominator.
    """
    row: TopicProgress = TopicProgressFactory(
        course_progress=record,
        topic=topic,
        collection_item=collection_item_for(record.course, topic),
        **fields,
    )
    return row


def form_progress(record: CourseProgress, form: Form, **fields: object) -> FormProgress:
    """One sitting of `form` at its existing placement in `record`'s course.

    Attempt fields are forwarded to the form_engine row the sitting is made of,
    so callers still name `completed_time` and `scores` directly.
    """
    sitting: FormProgress = CourseFormAttemptFactory(
        course_progress=record,
        form=form,
        collection_item=collection_item_for(record.course, form),
        **{f"form_progress__{name}": value for name, value in fields.items()},
    ).form_progress
    return sitting


def quiz_form(title: str, pass_percentage: int | None) -> Form:
    """A quiz with the given pass mark, for tests outside form_engine's dependants."""
    quiz: Form = FormFactory(
        title=title, strategy=FormStrategy.QUIZ, quiz_pass_percentage=pass_percentage
    )
    return quiz


@contextmanager
def role_config_granting_view_cohort_only(site_name: str) -> Iterator[None]:
    """A role config whose cohort_viewer can see a cohort but not report on it.

    Every built-in role that can see a cohort also holds
    download_cohort_report, so proving the report check is enforced needs a
    role config that deliberately withholds it. Built the way
    role_based_permissions/tests/test_loader.py builds a fake config module.
    """
    module_path = "fake_permissions_module_for_test_download_cohort_report"
    fake_module = ModuleType(module_path)
    fake_module.ROLES = SiteRolesConfig(
        {
            "cohort_viewer": Role(
                display_name="Cohort viewer",
                permissions=frozenset({"freedom_ls_learner_management.view_cohort"}),
                assignment_scope=SCOPE_OBJECT,
            ),
        }
    )
    with (
        override_settings(FREEDOMLS_PERMISSIONS_MODULES={site_name: module_path}),
        patch(
            "freedom_ls.role_based_permissions.loader.import_module",
            return_value=fake_module,
        ),
    ):
        clear_caches()
        try:
            yield
        finally:
            clear_caches()
