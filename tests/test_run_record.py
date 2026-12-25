"""Tests for the `run_record` pytest plugin.

Each test runs real pytest in a throwaway package with its own `pytest.ini`, with plugin
autoload off so the repository's `addopts` and plugins do not apply.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

from tests.plugin_directories import plugin_directory

pytestmark = pytest.mark.dev_tooling

PLUGIN_DIR = Path(__file__).resolve().parents[1] / "scripts"

SAMPLE_TESTS = """\
import pytest


@pytest.fixture
def bad_teardown():
    yield
    raise RuntimeError("teardown boom")


@pytest.fixture
def bad_setup():
    pytest.skip("skipped in setup")


def test_pass():
    pass


def test_fail():
    assert False


def test_skip_in_setup(bad_setup):
    pass


def test_teardown_error(bad_teardown):
    pass
"""

ALL_NODEIDS = [
    "test_sample.py::test_fail",
    "test_sample.py::test_pass",
    "test_sample.py::test_skip_in_setup",
    "test_sample.py::test_teardown_error",
]

XDIST = ["-p", "xdist", "-n", "2"]
# A distribution mode with no workers: xdist is loaded and does not distribute.
XDIST_WITHOUT_WORKERS = ["-p", "xdist", "--dist", "loadfile"]


def run_pytest(project: Path, *args: str) -> tuple[list[dict[str, object]], str]:
    """Run pytest with the plugin loaded; return the recorded events and pytest's stderr."""
    (project / "pytest.ini").write_text("[pytest]\n")
    (project / "test_sample.py").write_text(SAMPLE_TESTS)
    record = project / "record.jsonl"
    child_vars = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("DS_TEST_") and key != "PYTEST_ADDOPTS"
    }
    child_vars["PYTHONPATH"] = str(PLUGIN_DIR)
    child_vars["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    completed = subprocess.run(  # noqa: S603 - fixed argv, no untrusted input
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "run_record",
            f"--ds-record={record}",
            *args,
        ],
        cwd=project,
        env=child_vars,
        capture_output=True,
        text=True,
        check=False,
    )
    lines = record.read_text().splitlines() if record.exists() else []
    return [json.loads(line) for line in lines], completed.stderr


def outcome_lines(events: list[dict[str, object]]) -> list[dict[str, object]]:
    return [event for event in events if event["event"] == "outcome"]


def collected_nodeids(events: list[dict[str, object]]) -> list[list[str]]:
    """The sorted node IDs of each `collected` event."""
    return [
        sorted(str(nodeid) for nodeid in event["nodeids"])
        for event in events
        if event["event"] == "collected"
    ]


def outcome_for(events: list[dict[str, object]], nodeid: str) -> dict[str, object]:
    (line,) = [line for line in outcome_lines(events) if line["nodeid"] == nodeid]
    return line


def test_a_serial_run_records_the_collection_each_outcome_and_the_finish(
    tmp_path: Path,
) -> None:
    """Plugin autoload is off and xdist is not loaded, so this run is without it."""
    events, stderr = run_pytest(tmp_path)

    assert "unrecognized arguments" not in stderr
    assert collected_nodeids(events) == [ALL_NODEIDS]
    assert sorted(
        (str(line["nodeid"]), line["outcome"]) for line in outcome_lines(events)
    ) == [
        ("test_sample.py::test_fail", "failed"),
        ("test_sample.py::test_pass", "passed"),
        ("test_sample.py::test_skip_in_setup", "skipped"),
        ("test_sample.py::test_teardown_error", "failed"),
    ]
    assert "longrepr" not in outcome_for(events, "test_sample.py::test_pass")
    assert "longrepr" not in outcome_for(events, "test_sample.py::test_skip_in_setup")
    failed = outcome_for(events, "test_sample.py::test_fail")
    assert "assert False" in str(failed["longrepr"])
    torn_down = outcome_for(events, "test_sample.py::test_teardown_error")
    assert "teardown boom" in str(torn_down["longrepr"])
    assert [event["event"] for event in events].count("finished") == 1


def test_an_xdist_run_records_each_nodeid_once(tmp_path: Path) -> None:
    """A worker writes nothing, so nothing is recorded twice."""
    events, _ = run_pytest(tmp_path, *XDIST)

    assert collected_nodeids(events) == [ALL_NODEIDS]
    assert sorted(str(line["nodeid"]) for line in outcome_lines(events)) == ALL_NODEIDS


def test_collected_line_lists_every_nodeid_once_with_xdist_and_no_workers(
    tmp_path: Path,
) -> None:
    events, _ = run_pytest(tmp_path, *XDIST_WITHOUT_WORKERS)

    assert collected_nodeids(events) == [ALL_NODEIDS]


@pytest.mark.parametrize("extra", [[], XDIST], ids=["no_xdist", "xdist"])
def test_only_nodeids_runs_only_listed_tests(tmp_path: Path, extra: list[str]) -> None:
    (tmp_path / "only.txt").write_text("test_sample.py::test_pass\n")

    events, _ = run_pytest(
        tmp_path, f"--ds-only-nodeids={tmp_path / 'only.txt'}", *extra
    )

    assert [line["nodeid"] for line in outcome_lines(events)] == [
        "test_sample.py::test_pass"
    ]


# Stands in for pytest-split: a last-running hook that keeps every other collected item.
SPLITTING_CONFTEST = """\
import pytest


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config, items):
    items[:] = items[::2]
"""


@pytest.mark.parametrize("extra", [[], XDIST], ids=["no_xdist", "xdist"])
def test_only_nodeids_filters_after_a_plugin_that_splits_the_collection(
    tmp_path: Path, extra: list[str]
) -> None:
    (tmp_path / "conftest.py").write_text(SPLITTING_CONFTEST)
    (tmp_path / "only.txt").write_text(
        "test_sample.py::test_pass\ntest_sample.py::test_skip_in_setup\n"
    )

    events, _ = run_pytest(
        tmp_path, f"--ds-only-nodeids={tmp_path / 'only.txt'}", *extra
    )

    assert sorted(str(line["nodeid"]) for line in outcome_lines(events)) == [
        "test_sample.py::test_pass",
        "test_sample.py::test_skip_in_setup",
    ]


def test_finished_line_written_when_exitfirst_stops_the_session(tmp_path: Path) -> None:
    events, _ = run_pytest(tmp_path, "-x")

    assert [event["event"] for event in events].count("finished") == 1


def test_a_project_run_tests_module_does_not_shadow_the_plugin(tmp_path: Path) -> None:
    # `python -m pytest` puts the project directory first on `sys.path`, ahead of the
    # plugin's own directory.
    (tmp_path / "run_tests.py").write_text(
        "raise SystemExit('project run_tests imported')\n"
    )

    events, stderr = run_pytest(tmp_path)

    assert (len(outcome_lines(events)), "project run_tests imported" in stderr) == (
        len(ALL_NODEIDS),
        False,
    )


def ds_scripts() -> Path:
    return plugin_directory("ds directory") / "scripts"


def load_by_path(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_the_recorder_matches_the_ds_recorder_apart_from_its_name() -> None:
    ds_recorder = (ds_scripts() / "ds_run_record.py").read_text()
    renamed = ds_recorder.replace(
        "`-p ds_run_record` and `PYTHONPATH` set to this directory",
        "`-p run_record` and `PYTHONPATH=scripts`",
    ).replace('"ds_run_record', '"run_record')

    assert (PLUGIN_DIR / "run_record.py").read_text() == renamed


def test_the_recorder_ranks_outcomes_as_the_ds_runner_does() -> None:
    recorder = load_by_path("run_record_under_test", PLUGIN_DIR / "run_record.py")
    runner = load_by_path("ds_run_tests_under_test", ds_scripts() / "run_tests.py")

    assert recorder.OUTCOME_SEVERITY == runner.OUTCOME_SEVERITY
