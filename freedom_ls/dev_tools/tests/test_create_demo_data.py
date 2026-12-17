"""Demo data seeding: idempotent, and gated behind a confirmation prompt."""

from __future__ import annotations

import importlib
import sys
from unittest import mock

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.learner_management.models import Learner

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


def test_yes_flag_creates_demo_sites_without_prompting():
    call_command("create_demo_data", "--yes")

    assert Site.objects.filter(domain="127.0.0.1").exists()


def test_declining_the_prompt_creates_no_sites():
    with mock.patch("djclick.confirm", return_value=False):
        call_command("create_demo_data")

    assert not Site.objects.filter(domain="127.0.0.1").exists()


def test_confirming_the_prompt_creates_demo_sites():
    with mock.patch("djclick.confirm", return_value=True):
        call_command("create_demo_data")

    assert Site.objects.filter(domain="127.0.0.1").exists()


def test_a_rerun_reactivates_a_deactivated_demo_learner():
    call_command("create_demo_data", "--yes")
    Learner._base_manager.update(is_active=False)

    call_command("create_demo_data", "--yes")

    assert Learner._base_manager.exists()
    assert not Learner._base_manager.filter(is_active=False).exists()


def test_the_command_imports_without_factory_boy():
    module_name = "freedom_ls.dev_tools.management.commands.create_demo_data"
    with mock.patch.dict(
        sys.modules,
        {"factory": None, "freedom_ls.learner_management.factories": None},
    ):
        sys.modules.pop(module_name, None)
        importlib.import_module(module_name)
