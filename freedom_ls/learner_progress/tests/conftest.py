"""Shared fixtures for the learner_progress tests."""

from freedom_ls.content_engine.tests.fixtures import course_with_topic
from freedom_ls.learner_progress.tests.quiz_fixtures import (
    course_with_scored_quiz,
    sit_quiz,
)
from freedom_ls.site_aware_models.tests.site_context import mock_site_context
