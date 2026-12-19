"""Tests for `config/settings_dev.py`'s database configuration.

No database access: these tests only read the settings dict Django already loaded.

`django.conf.settings` wraps a `Settings` object whose dict/list attributes are the very
same objects `config/settings_dev.py` built, not copies. Under `pytest -n`, pytest-django
appends an xdist worker suffix to `settings.DATABASES["default"]["TEST"]["NAME"]` in
place, so that mutation is visible on `config.settings_dev`'s own module too, not just on
`django.conf.settings`. Anything built from the worker-specific database name -- the test
database name itself, and `application_name` -- is read from a freshly executed copy of
the settings file instead, so a worker's mutation of the live settings object never
reaches these assertions.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import cast

import pytest

from django.conf import settings

from config import settings_dev
from config.settings_dev import (
    build_application_name,
    build_test_db_name,
    is_mutmut_run,
)
from freedom_ls.base.git_utils import branch_to_db_name

pytestmark = pytest.mark.dev_tooling


def _load_pristine_settings_dev() -> ModuleType:
    """Execute `config/settings_dev.py` fresh, into its own module object."""
    spec = importlib.util.spec_from_file_location(
        "config._settings_dev_pristine", settings_dev.__file__
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_test_database_name_is_test_prefixed_db_name() -> None:
    pristine = _load_pristine_settings_dev()
    test_config = cast("dict[str, str]", pristine.DATABASES["default"]["TEST"])
    assert test_config["NAME"] == f"test_{pristine._db_name}"


def test_db_name_carries_the_project_prefix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEV_DB_NAME", raising=False)

    pristine = _load_pristine_settings_dev()

    assert pristine._db_name.startswith("db_fls")


def test_test_database_clones_from_template0() -> None:
    test_config = cast("dict[str, str]", settings.DATABASES["default"]["TEST"])
    assert test_config["TEMPLATE"] == "template0"


def test_app_connects_as_the_non_superuser_role() -> None:
    assert settings.DATABASES["default"]["USER"] == "fls_dev"


def test_application_name_starts_with_pytest() -> None:
    pristine = _load_pristine_settings_dev()
    options = cast("dict[str, str]", pristine.DATABASES["default"]["OPTIONS"])
    assert options["application_name"].startswith("pytest:")


def test_build_application_name_for_test_worker_truncates_to_63_chars() -> None:
    db_name = branch_to_db_name("a" * 50)

    name = build_application_name(
        testing=True, argv=["pytest"], worker="gw3", db_name=db_name
    )

    assert name.startswith("pytest:gw3:db_")
    assert len(name) == 63


def test_build_application_name_for_manage_py_uses_subcommand() -> None:
    name = build_application_name(
        testing=False, argv=["manage.py", "runserver"], worker=None, db_name="db_x"
    )

    assert name == "runserver:-:db_x"


def test_build_application_name_for_non_manage_py_entrypoint_is_django() -> None:
    name = build_application_name(
        testing=False, argv=["gunicorn"], worker=None, db_name="db_x"
    )

    assert name == "django:-:db_x"


def test_build_test_db_name_prefixes_test() -> None:
    assert build_test_db_name(db_name="db_x", under_mutmut=False) == "test_db_x"


def test_build_test_db_name_under_mutmut_is_its_own_database() -> None:
    assert build_test_db_name(db_name="db_x", under_mutmut=True) == "test_db_x_mutmut"


def test_build_test_db_name_under_mutmut_fits_postgres_limit_for_a_long_branch() -> (
    None
):
    db_name = branch_to_db_name("fls_" + "a" * 50)

    name = build_test_db_name(db_name=db_name, under_mutmut=True)

    assert len(name) == 63
    assert name.startswith("test_db_fls_")
    assert name.endswith("_mutmut")


def test_a_run_from_the_mutants_copy_with_a_mutant_set_is_a_mutmut_run() -> None:
    assert is_mutmut_run(
        environ={"MUTANT_UNDER_TEST": "x"}, base_dir=Path("/repo/mutants")
    )


def test_a_mutant_set_in_the_checkout_itself_is_not_a_mutmut_run() -> None:
    assert not is_mutmut_run(environ={"MUTANT_UNDER_TEST": "x"}, base_dir=Path("/repo"))


def test_the_mutants_copy_without_a_mutant_set_is_not_a_mutmut_run() -> None:
    assert not is_mutmut_run(environ={}, base_dir=Path("/repo/mutants"))


def test_build_test_db_name_leaves_an_overlong_name_for_django_to_reject() -> None:
    db_name = "db_" + "a" * 60

    name = build_test_db_name(db_name=db_name, under_mutmut=False)

    assert name == f"test_{db_name}"


def test_build_test_db_name_under_mutmut_keeps_two_cut_names_apart() -> None:
    first = branch_to_db_name("fls_" + "a" * 44 + "a1")
    second = branch_to_db_name("fls_" + "a" * 44 + "a2")

    first_name = build_test_db_name(db_name=first, under_mutmut=True)
    second_name = build_test_db_name(db_name=second, under_mutmut=True)

    assert first_name != second_name
    assert len(first_name) <= 63


def test_dev_server_keeps_the_base_password_validators(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PYTEST_VERSION", raising=False)
    monkeypatch.setattr(sys, "argv", ["manage.py", "runserver"])

    pristine = _load_pristine_settings_dev()

    validator_names = [v["NAME"] for v in pristine.AUTH_PASSWORD_VALIDATORS]
    assert (
        "django.contrib.auth.password_validation.MinimumLengthValidator"
        in validator_names
    )


def test_test_runs_have_no_password_validators(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PYTEST_VERSION", "1")

    pristine = _load_pristine_settings_dev()

    assert pristine.AUTH_PASSWORD_VALIDATORS == []
