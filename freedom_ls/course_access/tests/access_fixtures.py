"""Fixtures that choose the course access backend."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
from pytest_django.fixtures import SettingsWrapper

from freedom_ls.course_access.tests.stand_in_backends import STAND_IN_GATED_BACKEND

_TEMPLATE_DIR = Path(__file__).parent / "templates"


@pytest.fixture
def stand_in_gated_backend(settings: SettingsWrapper) -> None:
    """Make `StandInGatedBackend` the course access backend.

    A course's access config is checked when the course is created, so take this
    before creating a gated one.
    """
    templates = copy.deepcopy(settings.TEMPLATES)
    templates[0]["DIRS"] = [*templates[0].get("DIRS", []), _TEMPLATE_DIR]
    settings.TEMPLATES = templates
    settings.COURSE_ACCESS_BACKEND = STAND_IN_GATED_BACKEND
