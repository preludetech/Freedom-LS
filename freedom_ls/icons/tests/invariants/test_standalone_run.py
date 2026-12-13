import sys
from pathlib import Path

import pytest

from django.apps import apps

from freedom_ls.icons import registry
from freedom_ls.icons.render import render_icon


@pytest.fixture
def standalone_run(request: pytest.FixtureRequest) -> None:
    """Skip unless pytest was started with the icons app's standalone ini file."""
    if request.config.inipath is None or (
        Path(request.config.inipath).name != "standalone_pytest.ini"
    ):
        pytest.skip("only meaningful under standalone_pytest.ini")


def test_the_standalone_run_uses_the_standalone_settings(
    standalone_run: None, request: pytest.FixtureRequest
) -> None:
    # Not settings.SETTINGS_MODULE: the autouse settings fixture wraps the settings.
    assert (
        request.config.getoption("ds") == "freedom_ls.icons.tests.standalone_settings"
    )


def test_the_standalone_run_loads_no_other_freedom_ls_module(
    standalone_run: None,
) -> None:
    foreign = [
        name
        for name in sys.modules
        if name.startswith("freedom_ls.")
        and name != "freedom_ls.icons"
        and not name.startswith("freedom_ls.icons.")
    ]

    assert foreign == []


def test_an_installed_apps_ready_registers_its_names(standalone_run: None) -> None:
    config = apps.get_app_config("icontest")

    with registry.isolated_registrations():
        config.ready()

        assert registry.entries()["icontest_badge"].source == "app:icontest"
        assert 'data-icon="icontest_badge"' in render_icon(
            "icontest_badge", default_semantic="course"
        )
